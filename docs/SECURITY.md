# RentMate - Security Documentation

## Overview

Security is a critical concern for a platform handling financial data, tenant PII, and authentication credentials. This document outlines security measures and threat mitigations.

## Authentication Security

### Password Storage
- **Algorithm:** Argon2id (preferred) or bcrypt
- **Config:** Memory cost 64MB, iterations 3, parallelism 4
- **Never:** Store plaintext passwords
- **Never:** Log passwords or password hashes

### Session Management
- HTTP-only cookies (prevent XSS access)
- Secure flag (HTTPS only in production)
- SameSite=Strict (CSRF protection)
- Session stored in Redis with TTL
- Session invalidated on logout

### Password Policy
- Minimum 8 characters
- Require uppercase, lowercase, number
- Special characters optional but encouraged
- Check against common password lists

## Authorization Security

### RBAC Enforcement
```python
# Every protected endpoint
def get_current_user(token: str = Depends(oauth2_scheme)):
    user = verify_token(token)
    if not user:
        raise HTTPException(status_code=401)
    return user

# Ownership verification
def verify_ownership(resource_id: UUID, user: User):
    resource = get_resource(resource_id)
    if resource.owner_id != user.id:
        raise HTTPException(status_code=403)
```

### Multi-Tenancy
- All queries include ownership filter
- Never trust client-provided owner_id
- Use UUIDs to prevent enumeration
- Verify role permissions per endpoint

## Input Validation

### Pydantic Models
```python
class PropertyCreate(BaseModel):
    name: str = Field(..., min_length=1, max_length=200)
    property_type: PropertyType
    description: str | None = Field(None, max_length=2000)
    
    @field_validator('name')
    @classmethod
    def sanitize_name(cls, v):
        return v.strip()
```

### Validation Rules
- All inputs validated server-side
- String length limits enforced
- Numeric ranges validated
- Email format validated
- Date formats validated
- Enum values restricted
- HTML stripped from user inputs

## SQL Injection Prevention

- SQLAlchemy ORM used for all queries
- Parameterized queries enforced
- Raw SQL avoided where possible
- Input sanitization applied

## XSS Prevention

### Frontend
- Content Security Policy headers
- HTML entity encoding for user content
- No innerHTML with user data
- Sanitize markdown/rich text

### Backend
- Response headers include CSP
- Content-Type set correctly
- JSON responses (not HTML)

## CSRF Protection

- SameSite=Strict cookies
- Custom headers for state-changing requests
- Origin/Referer header validation

## Rate Limiting

### Implementation
```python
# Redis-backed rate limiter
@router.post("/login")
@rate_limit("5/minute")
async def login(...):
    ...
```

### Limits
| Endpoint | Limit | Window |
|----------|-------|--------|
| Login | 5 | 1 minute |
| Register | 3 | 1 minute |
| Password Reset | 3 | 1 minute |
| Invitation | 10 | 1 hour |
| API General | 60 | 1 minute |

### Brute Force Protection
- Account lockout after 10 failed attempts
- Temporary lockout (15 minutes)
- Progressive delays
- Notify user of failed attempts

## File Upload Security (Phase 9)

### Validation & Content Inspection
- **Allowlist:** Only non-executable types permitted: `.pdf`, `.png`, `.jpg`, `.jpeg`, `.txt`.
- **Active Content Rejection:** Explicitly rejects active/executable formats: `.exe`, `.sh`, `.bat`, `.cmd`, `.html`, `.htm`, `.js`, `.svg`, `.py`, `.php`, `.msi`, `.jar`, `.vbs`, `.ps1`.
- **Magic Bytes Signature Verification:** Inspects the first 16 bytes of the stream against known byte signatures (e.g. `%PDF-` for PDFs, `\x89PNG\r\n\x1a\n` for PNGs, `\xff\xd8\xff` for JPEGs) to thwart MIME/extension spoofing.
- **Size Limits:** Enforces a configurable 10 MiB limit (`MAX_DOCUMENT_SIZE_BYTES`) checked in 64 KiB chunks during streaming; uploads exceeding the threshold are aborted immediately with HTTP 400.
- **Empty File Rejection:** Uploads with 0 bytes are rejected.

### Filesystem Storage & Path Traversal Prevention
- **Isolated Storage:** Files are stored in a dedicated local directory (`storage/documents/`) strictly outside the frontend web directory and not served via `StaticFiles`.
- **Random Keys:** Storage files are named `<uuid>.bin`. Client-supplied filenames are sanitized (`^[a-zA-Z0-9._ -]+$`) and used exclusively for metadata display.
- **Traversal Defense:** Path resolution verifies `resolved_path.relative_to(base_dir)` to guarantee no path escape through `../` or encoded traversal tokens.
- **Transaction Safety & Compensating Actions:** Files are written to storage first; if database insertion fails, an exception handler immediately deletes the orphaned file.

### Anti-IDOR and Access Control
- **Stealth Protection:** All unauthorized resource requests raise `AccessError`, which maps to HTTP 404 (Not Found) rather than 403 (Forbidden), ensuring attackers cannot determine whether a document UUID exists.
- **Tenant Isolation:** Tenants cannot access another tenant's contracts, identification, or private files.
- **Safe Download Streaming:** Downloads are delivered as attachments via `StreamingResponse` with:
  ```http
  Content-Disposition: attachment; filename="<sanitized_filename>"
  X-Content-Type-Options: nosniff
  ```
- **Backup Considerations:** Backups must include both the PostgreSQL database dump and the filesystem document storage directory (`storage/documents/`) to guarantee metadata-to-file synchronization.

## Secrets Management

### Environment Variables
```env
SECRET_KEY=<generated-64-chars>
DATABASE_URL=postgresql://...
REDIS_URL=redis://...
```

### Rules
- Never commit .env files
- Use .env.example with placeholders
- Rotate secrets periodically
- Use vault in production (AWS Secrets Manager, etc.)

## Security Headers

```python
@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["X-XSS-Protection"] = "1; mode=block"
    response.headers["Strict-Transport-Security"] = "max-age=31536000"
    response.headers["Content-Security-Policy"] = "default-src 'self'"
    return response
```

## Audit Logging

### What to Log
- Authentication events (login, logout, failed attempts)
- Authorization failures
- Financial transactions
- Data modifications
- User management actions
- System errors

### What NOT to Log
- Passwords
- Authentication tokens
- Credit card numbers
- ID document numbers
- Personal health information

### Log Format
```json
{
  "timestamp": "2026-09-01T12:00:00Z",
  "user_id": "uuid",
  "action": "TENANT_CREATED",
  "entity_type": "tenant",
  "entity_id": "uuid",
  "ip_address": "192.168.1.100",
  "metadata": {
    "property_id": "uuid"
  }
}
```

## IDOR Prevention

### Problem
User A accesses User B's resource by changing ID.

### Solution
```python
@router.get("/properties/{property_id}")
async def get_property(
    property_id: UUID,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    # Ownership check
    property = db.query(Property).filter(
        Property.id == property_id,
        Property.owner_id == current_user.id  # CRITICAL
    ).first()
    
    if not property:
        raise HTTPException(404, "Property not found")
    
    return property
```

### Testing
```python
def test_cannot_access_other_users_property():
    # User A creates property
    property_a = create_property(user_a)
    
    # User B tries to access it
    response = client.get(f"/api/v1/properties/{property_a.id}")
    assert response.status_code == 404  # Not 403 (don't reveal existence)
```

## Notification Security & Recipient Scoping (Phase 10)

### Anti-IDOR Notification Access Policy
- **Authenticated Session Scoping:** All notification queries (`GET /notifications`, `GET /notifications/unread-count`, `PATCH /notifications/{id}/read`, `PATCH /notifications/{id}/unread`, `POST /notifications/mark-all-read`, `DELETE /notifications/{id}`) derive the recipient strictly from `current_user.id`.
- **404 Existence Concealment:** Any attempt to read, modify, or delete a notification belonging to another user raises `AccessError` returning HTTP 404 (Not Found) rather than HTTP 403. This prevents malicious enumeration or existence probing.

### Trusted Server-Side Recipient Resolution
- **Never Trust Client Recipients:** Notification recipients are determined solely by backend services via database relationships. Clients cannot specify recipient lists or broadcast notifications.
- **Property Staff Scoping:** Alerts for property events (maintenance requests, uploaded documents) query only the property's verified `owner_id` and assigned managers (`property_managers`). Unassigned managers and owners of other properties are strictly excluded.
- **Tenant Privacy:** Financial, lease, and household notifications are directed exclusively to the affected tenant or household members. Co-tenants in other units/rooms never receive private payment or document notifications.

### Navigation Safety & Content Sanitization
- **Strict Route Whitelisting:** The optional `target_route` parameter accepts only predefined internal application identifiers (`properties`, `tenants`, `maintenance`, `finance`, `documents`, `households`, `settlements`, `notifications`).
- **No External URL Navigation:** The frontend dispatches custom internal routing events (`rentmate:navigate`) and rejects external URLs, open redirects, or javascript scheme links.
- **Privacy-Preserving Payloads:** Notification titles and messages provide concise operational alerts without embedding sensitive credentials, payment tokens, document file paths, or private personal data.

## Concurrency Safety

### Race Conditions
```python
# BAD: Race condition
if room.current_occupancy < room.capacity:
    create_tenancy(...)

# GOOD: Database constraint + transaction
with db.begin():
    room = db.query(Room).with_for_update().get(room_id)
    if room.current_occupancy >= room.capacity:
        raise HTTPException(400, "Room is full")
    create_tenancy(...)
    room.current_occupancy += 1
```

### Database Constraints
- Unique constraint on (room_id, tenant_id) for active tenancies
- Check constraints for non-negative amounts
- Foreign key constraints

## Error Handling

### Never Expose
- Database connection strings
- Stack traces in production
- Internal IP addresses
- Software versions
- SQL queries

### Safe Error Response
```json
{
  "error": {
    "code": "INTERNAL_ERROR",
    "message": "An unexpected error occurred. Please try again."
  }
}
```

### Logging
```python
logger.error(
    "Payment processing failed",
    extra={
        "user_id": user.id,
        "payment_id": payment_id,
        "error": str(e)
    }
)
```

## Dependency Security

### Regular Updates
```bash
# Check for vulnerabilities
pip-audit
safety check
```

### Rules
- Pin dependency versions
- Review security advisories
- Update promptly for critical CVEs
- Use lock files

## Production Checklist

- [ ] HTTPS enforced
- [ ] Secrets in environment variables
- [ ] Debug mode disabled
- [ ] CORS properly configured
- [ ] Rate limiting enabled
- [ ] Security headers configured
- [ ] Logging to external service
- [ ] Database backups enabled
- [ ] File upload validation
- [ ] Input validation on all endpoints
- [ ] Authorization on all protected endpoints
- [ ] No hardcoded credentials
- [ ] Audit logging enabled
- [ ] Error pages don't leak info