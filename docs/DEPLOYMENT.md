# RentMate 2.0 — Deployment & Infrastructure Guide

This guide details both the **Local Development Setup** and the **Production Deployment Architecture** for RentMate 2.0.

---

## 1. Local Development Setup (macOS / Linux)

### 1.1 Prerequisites
- **Operating System:**
  - *macOS (Darwin ARM64 / Apple Silicon):* Tested and verified locally.
  - *macOS (Intel x86_64):* Architecturally compatible; runtime unverified locally.
  - *Linux (Ubuntu 22.04+ / Debian 12+):* Architecturally compatible via POSIX toolchains; direct runtime unverified locally.
  - *Windows (Native):* Unverified; WSL2 recommended.
- **Python:** Version 3.12 or higher (Python 3.12–3.14 compatible).
- **PostgreSQL:** Version 14 or higher (PostgreSQL 16 recommended).
- **Node.js:** Version 18 or higher (used for frontend test execution via the native Node.js test runner).
- **Git:** Version 2.28 or higher.

### 1.2 Step-by-Step Installation

1. **Clone the Repository:**
   ```bash
   git clone https://github.com/haadizargarr/rentmate-2.0.git
   cd rentmate-2.0
   ```

2. **Create and Activate Python Virtual Environment:**
   ```bash
   python3 -m venv venv
   source venv/bin/activate
   ```

3. **Install Dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -e ".[dev]"
   ```

4. **Configure Environment:**
   Copy the environment template:
   ```bash
   cp .env.example .env
   cp .env.example backend/.env
   ```
   Edit `.env` to configure your local PostgreSQL connection string:
   ```env
   APP_NAME=RentMate
   APP_ENV=development
   DEBUG=true
   DATABASE_URL=postgresql+psycopg://<DB_USER>:<DB_PASSWORD>@localhost:5432/rentmate_dev
   SECRET_KEY=dev-only-insecure-secret-change-me-to-a-long-random-string
   ACCESS_TOKEN_EXPIRE_MINUTES=60
   AI_ENABLED=true
   AI_PROVIDER=openai
   AI_MODEL=gpt-4o-mini
   OPENAI_API_KEY=
   AI_FALLBACK_ENABLED=true
   ```
   *(Note: If `OPENAI_API_KEY` is left blank, the platform automatically utilizes the deterministic `MockAIProvider` for offline development).*

5. **Initialize Database & Apply Alembic Migrations:**
   Ensure PostgreSQL is running and your database exists:
   ```bash
   createdb rentmate_dev
   ```
   Run migrations from the `backend/` directory:
   ```bash
   cd backend
   alembic upgrade head
   cd ..
   ```
   *(Current migration head: `o3p4q5r6s7t8`)*.

6. **Start the Application Server:**
   ```bash
   cd backend
   uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
   ```
   The application UI and API will be available at:
   - **Frontend Web Application:** [http://127.0.0.1:8000/](http://127.0.0.1:8000/)
   - **Interactive API Documentation (Swagger UI):** [http://127.0.0.1:8000/api/docs](http://127.0.0.1:8000/api/docs)
   - **API Schema (ReDoc):** [http://127.0.0.1:8000/api/redoc](http://127.0.0.1:8000/api/redoc)
   - **Health Check:** [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health)

7. **Execute Automated Test Suites:**
   ```bash
   # Run full backend pytest suite (357 tests)
   pytest backend/tests/

   # Run frontend unit test suite (65 tests)
   node --test frontend/tests/*.test.js

   # Run static code quality checks
   ruff check backend
   mypy backend/app
   ```

---

## 2. Production Deployment Architecture

To support commercial scale, multi-region reliability, and strict compliance, RentMate 2.0 requires modern cloud infrastructure.

```mermaid
flowchart TD
    subgraph Edge["Edge Layer (CloudFront / Cloudflare)"]
        DNS["DNS & DDoS Shield (Route 53 / Cloudflare)"]
        CDN["Static Asset CDN (Frontend SPA)"]
        WAF["Web Application Firewall (WAF)"]
    end

    subgraph LoadBalancer["Ingress & TLS Termination"]
        ALB["Application Load Balancer (AWS ALB / NGINX)"]
        TLS["TLS 1.3 / Automated ACME Certs"]
    end

    subgraph AppCluster["Application Tier (ECS / EKS / Container Cluster)"]
        Worker1["Gunicorn/Uvicorn Worker 1"]
        Worker2["Gunicorn/Uvicorn Worker 2"]
        WorkerN["Gunicorn/Uvicorn Worker N"]
        CeleryWorker["Background Workers (Celery / APScheduler)"]
    end

    subgraph DataTier["Data & Persistence Tier"]
        PgBouncer["PgBouncer (Connection Pooling)"]
        RDSPrimary["PostgreSQL 16 (AWS RDS Multi-AZ Primary)"]
        RDSReplica["PostgreSQL 16 (Read Replica)"]
        Redis["Redis Cluster (ElastiCache - Sessions & Rate Limiting)"]
        S3["AWS S3 Bucket (Encrypted Document Vault)"]
    end

    DNS --> WAF
    WAF --> ALB
    WAF --> CDN
    ALB --> TLS
    TLS --> Worker1
    TLS --> Worker2
    TLS --> WorkerN
    Worker1 --> PgBouncer
    Worker2 --> PgBouncer
    WorkerN --> PgBouncer
    Worker1 --> Redis
    Worker1 --> S3
    PgBouncer --> RDSPrimary
    RDSPrimary -.->|Replication| RDSReplica
    CeleryWorker --> Redis
    CeleryWorker --> PgBouncer
```

---

## 3. Production Infrastructure Checklist

The following infrastructure components must be provisioned before deploying RentMate to a public commercial production environment:

### 3.1 Network, SSL & Edge Ingress
- [ ] **TLS 1.3 Termination:** Managed SSL certificates via AWS Certificate Manager (ACM) or Let's Encrypt.
- [ ] **Web Application Firewall (WAF):** Protection against SQL injection, cross-site scripting (XSS), and automated bot floods.
- [ ] **Content Delivery Network (CDN):** Global edge caching (AWS CloudFront or Cloudflare) for `frontend/` static assets (`index.html`, `js/`, `css/`).

### 3.2 Compute & Container Orchestration
- [ ] **Containerization:** Containerize backend with Docker using a lightweight Python multi-stage build.
- [ ] **Process Management:** Multi-worker deployment using **Gunicorn** managing **Uvicorn** worker processes:
  ```bash
  gunicorn -w 4 -k uvicorn.workers.UvicornWorker app.main:app --bind 0.0.0.0:8000
  ```
- [ ] **Auto-Scaling:** Kubernetes (EKS) or AWS ECS with horizontal pod auto-scaling based on CPU/memory utilization.

### 3.3 Database & Connection Pooling
- [ ] **Managed PostgreSQL Database:** AWS RDS or GCP Cloud SQL running PostgreSQL 16+ with Multi-AZ high-availability failover.
- [ ] **SSL Connection Mode:** Enforce encrypted database traffic (`sslmode=require`).
- [ ] **Connection Pooling (PgBouncer):** Deploy PgBouncer in transaction-pooling mode to prevent database connection starvation during high concurrent request spikes.
- [ ] **Read Replicas:** Route heavy analytical and reporting queries (`GET /analytics/*`) to read replicas.

### 3.4 Object Storage & Document Vault
- [ ] **S3 Object Storage:** Transition `STORAGE_TYPE=local` to `STORAGE_TYPE=s3` using AWS S3 or Cloudflare R2.
- [ ] **Server-Side Encryption:** Enable AES-256 or KMS customer-managed key encryption for tenant document uploads.
- [ ] **Signed URLs:** Generate pre-signed download URLs with short expiration periods (e.g. 15 minutes) for sensitive lease agreements and tenant ID documents.

### 3.5 Distributed Caching & Session Management
- [ ] **Redis Cluster:** Deploy AWS ElastiCache for Redis in cluster mode.
- [ ] **Distributed Rate Limiting:** Enforce per-IP and per-workspace rate limits across all application instances using Redis token buckets.
- [ ] **Session Invalidation:** Implement a Redis token denylist for instantaneous global session revocation on logout or password rotation.

### 3.6 Automated Backups & Disaster Recovery
- [ ] **Automated Daily Snapshots:** Automated point-in-time recovery (PITR) with 30-day retention on RDS.
- [ ] **Encrypted Offsite Backups:** Encrypted daily database dumps replicated to an isolated cold-storage S3 bucket in a secondary cloud region.
- [ ] **Disaster Recovery Playbook:** Tested automated restore procedures achieving an RPO < 1 hour and RTO < 4 hours.

### 3.7 Monitoring, Telemetry & Alerting
- [ ] **Application Performance Monitoring (APM):** Datadog, New Relic, or AWS X-Ray for distributed request tracing.
- [ ] **Error Tracking:** Sentry integration for real-time frontend and backend exception alerts.
- [ ] **Structured Log Aggregation:** Ingestion of structured JSON logs into OpenSearch, CloudWatch, or Grafana Loki.
- [ ] **Uptime & Health Checks:** Continuous external synthetic polling of `/health` with automated PagerDuty escalation.
