"""Central RBAC Permission Catalogue & Predefined System Role Definitions.

Single source of truth for all 29 RentMate modules and predefined system roles.
Never hardcode permission rules independently across screens — all backend
authorization and frontend rendering derive from this central catalogue.
"""

from __future__ import annotations

from dataclasses import dataclass

from app.models.enums import RoleCategory, RoleName


@dataclass(frozen=True)
class PermissionDef:
    code: str
    module: str
    action: str
    label: str
    description: str
    is_tenant_applicable: bool = False
    is_delegatable_by_default: bool = False
    is_protected: bool = False


MODULE_LABELS: dict[str, str] = {
    "dashboard": "Dashboard",
    "properties": "Properties",
    "buildings": "Buildings",
    "units": "Units",
    "rooms": "Rooms",
    "beds": "Beds",
    "users": "Users",
    "roles": "Roles",
    "permissions": "Permissions",
    "tenants": "Tenants",
    "tenancies": "Tenancies",
    "households": "Households",
    "roommate_preferences": "Roommate Preferences",
    "rent_charges": "Rent Charges",
    "payments": "Payments",
    "deposits": "Deposits",
    "shared_expenses": "Shared Expenses",
    "settlements": "Settlements",
    "maintenance": "Maintenance",
    "documents": "Documents",
    "analytics": "Analytics",
    "reports": "Reports & Exports",
    "ai_listing": "AI Listing Assistant",
    "ai_roommates": "AI Roommate Compatibility",
    "ai_finance": "AI Finance Assistant",
    "ai_support": "AI Rental Support Assistant",
    "notifications": "Notifications",
    "system_settings": "System Settings",
    "audit_logs": "Audit Logs",
}


PERMISSION_CATALOGUE: tuple[PermissionDef, ...] = (
    # 1. Dashboard
    PermissionDef(
        "dashboard.view", "dashboard", "view", "View Dashboard",
        "Access the main RentMate overview dashboard.",
        is_tenant_applicable=True,
    ),
    # 2. Properties
    PermissionDef(
        "properties.view", "properties", "view", "View Properties",
        "View rental properties within authorized scope.",
    ),
    PermissionDef(
        "properties.create", "properties", "create", "Create Properties",
        "Create new rental properties.",
    ),
    PermissionDef(
        "properties.edit", "properties", "edit", "Edit Properties",
        "Modify property details and status.",
    ),
    PermissionDef(
        "properties.delete", "properties", "delete", "Archive / Delete Properties",
        "Archive or remove rental properties.", is_protected=True,
    ),
    PermissionDef(
        "properties.assign", "properties", "assign", "Assign Managers to Properties",
        "Assign or unassign Property Managers to properties.", is_protected=True,
    ),
    # 3. Buildings
    PermissionDef(
        "buildings.view", "buildings", "view", "View Buildings",
        "View buildings inside properties.",
    ),
    PermissionDef(
        "buildings.create", "buildings", "create", "Create Buildings",
        "Add buildings to properties.",
    ),
    PermissionDef(
        "buildings.edit", "buildings", "edit", "Edit Buildings",
        "Edit building details.",
    ),
    PermissionDef(
        "buildings.delete", "buildings", "delete", "Delete Buildings",
        "Delete buildings from properties.",
    ),
    # 4. Units
    PermissionDef(
        "units.view", "units", "view", "View Units",
        "View units and flats within properties.",
    ),
    PermissionDef(
        "units.create", "units", "create", "Create Units",
        "Create new apartment units.",
    ),
    PermissionDef(
        "units.edit", "units", "edit", "Edit Units",
        "Edit unit numbers, names, and floors.",
    ),
    PermissionDef(
        "units.delete", "units", "delete", "Delete Units",
        "Delete apartment units.",
    ),
    # 5. Rooms
    PermissionDef(
        "rooms.view", "rooms", "view", "View Rooms",
        "View rooms and pricing details.",
    ),
    PermissionDef(
        "rooms.create", "rooms", "create", "Create Rooms",
        "Add rooms to properties, buildings, or units.",
    ),
    PermissionDef(
        "rooms.edit", "rooms", "edit", "Edit Rooms",
        "Modify room specifications, rent, and capacity.",
    ),
    PermissionDef(
        "rooms.delete", "rooms", "delete", "Delete Rooms",
        "Remove rooms from the property hierarchy.",
    ),
    # 6. Beds
    PermissionDef(
        "beds.view", "beds", "view", "View Beds",
        "View bed spaces within rooms.",
    ),
    PermissionDef(
        "beds.create", "beds", "create", "Create Beds",
        "Add bed spaces to rooms.",
    ),
    PermissionDef(
        "beds.edit", "beds", "edit", "Edit Beds",
        "Edit bed details and status.",
    ),
    PermissionDef(
        "beds.delete", "beds", "delete", "Delete Beds",
        "Remove bed spaces.",
    ),
    # 7. Users
    PermissionDef(
        "users.view", "users", "view", "View Users",
        "View user directory within authorized scope.",
    ),
    PermissionDef(
        "users.create", "users", "create", "Create Users",
        "Directly create new user accounts.",
    ),
    PermissionDef(
        "users.edit", "users", "edit", "Edit Users",
        "Edit user profiles and activate/deactivate accounts.", is_protected=True,
    ),
    PermissionDef(
        "users.delete", "users", "delete", "Deactivate / Delete Users",
        "Deactivate user accounts.", is_protected=True,
    ),
    PermissionDef(
        "users.invite", "users", "invite", "Invite Users",
        "Send single-use account onboarding invitations.",
    ),
    PermissionDef(
        "users.manage", "users", "manage", "Manage All Users",
        "Full global user management authority.", is_protected=True,
    ),
    # 8. Roles
    PermissionDef(
        "roles.view", "roles", "view", "View Roles",
        "Inspect system and custom roles.", is_protected=True,
    ),
    PermissionDef(
        "roles.create", "roles", "create", "Create Custom Roles",
        "Create new custom roles.", is_protected=True,
    ),
    PermissionDef(
        "roles.edit", "roles", "edit", "Edit Roles",
        "Modify role details and status.", is_protected=True,
    ),
    PermissionDef(
        "roles.delete", "roles", "delete", "Delete Custom Roles",
        "Delete unused custom roles.", is_protected=True,
    ),
    PermissionDef(
        "roles.assign", "roles", "assign", "Assign Roles to Users",
        "Connect users to roles.", is_protected=True,
    ),
    PermissionDef(
        "roles.manage", "roles", "manage", "Manage Role System",
        "Full role administration authority.", is_protected=True,
    ),
    # 9. Permissions
    PermissionDef(
        "permissions.view", "permissions", "view", "View Permission Matrix",
        "View role-permission mappings and effective access.", is_protected=True,
    ),
    PermissionDef(
        "permissions.edit", "permissions", "edit", "Edit Role & User Permissions",
        "Modify permissions assigned to roles and user overrides.", is_protected=True,
    ),
    PermissionDef(
        "permissions.configure", "permissions", "configure", "Configure Delegation Policy",
        "Define which tenant permissions Property Managers may manage.", is_protected=True,
    ),
    PermissionDef(
        "permissions.delegate", "permissions", "delegate", "Delegate Tenant Permissions",
        "Manage delegated tenant permissions within assigned properties.",
    ),
    # 10. Tenants
    PermissionDef(
        "tenants.view", "tenants", "view", "View Tenants",
        "View tenant directory or own tenant profile.",
        is_tenant_applicable=True,
    ),
    PermissionDef(
        "tenants.create", "tenants", "create", "Create Tenants",
        "Register new tenant profiles.",
    ),
    PermissionDef(
        "tenants.edit", "tenants", "edit", "Edit Tenant Details",
        "Edit tenant contact details or own profile details.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "tenants.delete", "tenants", "delete", "Archive Tenants",
        "Archive tenant profiles.",
    ),
    PermissionDef(
        "tenants.invite", "tenants", "invite", "Invite Tenants",
        "Invite tenants to onboard via single-use links.",
    ),
    PermissionDef(
        "tenants.manage_permissions", "tenants", "manage", "Manage Delegated Tenant Permissions",
        "Edit Owner-approved tenant permissions within assigned properties.",
    ),
    # 11. Tenancies
    PermissionDef(
        "tenancies.view", "tenancies", "view", "View Tenancies",
        "View lease assignments and occupancy history.",
        is_tenant_applicable=True,
    ),
    PermissionDef(
        "tenancies.create", "tenancies", "create", "Create Tenancies",
        "Assign tenants to units, rooms, or beds.",
    ),
    PermissionDef(
        "tenancies.edit", "tenancies", "edit", "Edit / Transfer Tenancies",
        "Update lease terms or transfer rooms.",
    ),
    PermissionDef(
        "tenancies.delete", "tenancies", "delete", "End Tenancies",
        "Terminate or end active tenancy leases.",
    ),
    PermissionDef(
        "tenancies.assign", "tenancies", "assign", "Assign Space to Tenants",
        "Allocate rooms and beds to tenants.",
    ),
    # 12. Households
    PermissionDef(
        "households.view", "households", "view", "View Households",
        "View shared-living household groups and members.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "households.create", "households", "create", "Create Households",
        "Create new shared-living households.",
    ),
    PermissionDef(
        "households.edit", "households", "edit", "Edit Households",
        "Edit household details and member roles.",
    ),
    PermissionDef(
        "households.delete", "households", "delete", "Archive Households",
        "Archive households or remove memberships.",
    ),
    PermissionDef(
        "households.manage", "households", "manage", "Manage Household Participation",
        "Join or manage household participation.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    # 13. Roommate Preferences
    PermissionDef(
        "roommate_preferences.view", "roommate_preferences", "view", "View Roommate Preferences",
        "View own living preferences and consent status.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "roommate_preferences.edit", "roommate_preferences", "edit", "Edit Roommate Preferences",
        "Update living preferences and matching consent.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "roommate_preferences.manage", "roommate_preferences", "manage",
        "Manage Roommate Matching",
        "Administer roommate matching preferences.",
    ),
    # 14. Rent Charges
    PermissionDef(
        "rent_charges.view", "rent_charges", "view", "View Rent Charges",
        "View rent invoices and due schedules.",
        is_tenant_applicable=True,
    ),
    PermissionDef(
        "rent_charges.create", "rent_charges", "create", "Create Rent Charges",
        "Generate new rent charges for tenancies.",
    ),
    PermissionDef(
        "rent_charges.edit", "rent_charges", "edit", "Edit Rent Charges",
        "Modify rent charge details.",
    ),
    PermissionDef(
        "rent_charges.delete", "rent_charges", "delete", "Cancel Rent Charges",
        "Cancel pending rent charges.",
    ),
    # 15. Payments
    PermissionDef(
        "payments.view", "payments", "view", "View Payments & Receipts",
        "View payment history and download receipts.",
        is_tenant_applicable=True,
    ),
    PermissionDef(
        "payments.create", "payments", "create", "Record Payments",
        "Record tenant rent payments and partial payments.",
    ),
    PermissionDef(
        "payments.edit", "payments", "edit", "Edit / Reverse Payments",
        "Adjust or reverse recorded payments.", is_protected=True,
    ),
    PermissionDef(
        "payments.approve", "payments", "approve", "Approve Payments",
        "Approve reconciled payment entries.",
    ),
    PermissionDef(
        "payments.export", "payments", "export", "Export Payment Records",
        "Export payment ledgers.",
    ),
    # 16. Deposits
    PermissionDef(
        "deposits.view", "deposits", "view", "View Security Deposits",
        "View security deposit status and transactions.",
        is_tenant_applicable=True,
    ),
    PermissionDef(
        "deposits.create", "deposits", "create", "Record Deposit Transactions",
        "Record deposit receipts, refunds, or retentions.",
    ),
    PermissionDef(
        "deposits.edit", "deposits", "edit", "Edit Deposit Records",
        "Modify deposit transaction details.",
    ),
    PermissionDef(
        "deposits.approve", "deposits", "approve", "Approve Deposit Refunds",
        "Approve security deposit refunds or retentions.",
    ),
    # 17. Shared Expenses
    PermissionDef(
        "shared_expenses.view", "shared_expenses", "view", "View Shared Expenses",
        "View shared household expenses and net balances.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "shared_expenses.create", "shared_expenses", "create", "Create Shared Expenses",
        "Record shared household expenses and splits.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "shared_expenses.edit", "shared_expenses", "edit", "Edit Shared Expenses",
        "Edit shared expense records.",
    ),
    PermissionDef(
        "shared_expenses.delete", "shared_expenses", "delete", "Delete Shared Expenses",
        "Delete shared expense entries.",
    ),
    # 18. Settlements
    PermissionDef(
        "settlements.view", "settlements", "view", "View Settlements",
        "View roommate debt settlement records.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "settlements.create", "settlements", "create", "Create Settlements",
        "Record debt settlements between household members.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "settlements.approve", "settlements", "approve", "Confirm / Approve Settlements",
        "Confirm or finalize roommate settlements.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    # 19. Maintenance
    PermissionDef(
        "maintenance.view", "maintenance", "view", "View Maintenance Requests",
        "View maintenance tickets and status history.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "maintenance.create", "maintenance", "create", "Submit Maintenance Requests",
        "Report new property maintenance issues.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "maintenance.edit", "maintenance", "edit", "Update Maintenance Requests",
        "Update ticket status, notes, and repair costs.",
    ),
    PermissionDef(
        "maintenance.assign", "maintenance", "assign", "Assign Maintenance Work",
        "Assign tickets to maintenance personnel.",
    ),
    PermissionDef(
        "maintenance.approve", "maintenance", "approve", "Approve / Close Maintenance",
        "Approve repair completion and close tickets.",
    ),
    # 20. Documents
    PermissionDef(
        "documents.view", "documents", "view", "View Documents",
        "View authorized documents and rental agreements.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "documents.upload", "documents", "upload", "Upload Documents",
        "Upload identity proofs, receipts, or agreements.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "documents.download", "documents", "download", "Download Documents",
        "Download authorized files securely.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "documents.approve", "documents", "approve", "Verify / Reject Documents",
        "Approve or reject uploaded tenant documents.",
    ),
    PermissionDef(
        "documents.delete", "documents", "delete", "Archive / Delete Documents",
        "Archive or remove documents.",
    ),
    # 21. Analytics
    PermissionDef(
        "analytics.view", "analytics", "view", "View Portfolio Analytics",
        "Access financial, occupancy, and maintenance analytics dashboards.",
    ),
    # 22. Reports & Exports
    PermissionDef(
        "reports.view", "reports", "view", "View Reports",
        "View property benchmark and trend reports.",
    ),
    PermissionDef(
        "reports.export", "reports", "export", "Export Reports (CSV)",
        "Export portfolio and financial reports as CSV.",
    ),
    # 23. AI Listing Assistant
    PermissionDef(
        "ai_listing.view", "ai_listing", "view", "Access AI Listing Assistant",
        "View the AI Listing Copywriter workspace.",
    ),
    PermissionDef(
        "ai_listing.create", "ai_listing", "create", "Generate AI Listing Copy",
        "Generate and improve rental listing copy using AI.",
    ),
    # 24. AI Roommate Compatibility
    PermissionDef(
        "ai_roommates.view", "ai_roommates", "view", "Access AI Roommate Matcher",
        "View AI Roommate Compatibility workspace.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "ai_roommates.create", "ai_roommates", "create", "Run AI Compatibility Comparisons",
        "Run consent-gated AI roommate compatibility analyses.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    # 25. AI Finance Assistant
    PermissionDef(
        "ai_finance.view", "ai_finance", "view", "Access AI Finance Assistant",
        "View the AI Rental & Expense Assistant.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "ai_finance.create", "ai_finance", "create", "Ask AI Finance Questions",
        "Submit financial Q&A queries grounded in authoritative records.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    # 26. AI Rental Support Assistant
    PermissionDef(
        "ai_support.view", "ai_support", "view", "Access AI Rental Support Guide",
        "View the in-app AI Support workspace.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    PermissionDef(
        "ai_support.create", "ai_support", "create", "Ask AI Support Questions",
        "Request step-by-step RentMate operational guidance.",
        is_tenant_applicable=True, is_delegatable_by_default=True,
    ),
    # 27. Notifications
    PermissionDef(
        "notifications.view", "notifications", "view", "View Notifications",
        "Read personal in-app notifications.",
        is_tenant_applicable=True,
    ),
    PermissionDef(
        "notifications.manage", "notifications", "manage", "Manage Notifications",
        "Mark notifications read or configure notification preferences.",
        is_tenant_applicable=True,
    ),
    # 28. System Settings
    PermissionDef(
        "system_settings.view", "system_settings", "view", "View System Settings",
        "Inspect global platform configuration.", is_protected=True,
    ),
    PermissionDef(
        "system_settings.configure", "system_settings", "configure", "Configure System Settings",
        "Modify system-wide settings.", is_protected=True,
    ),
    # 29. Audit Logs
    PermissionDef(
        "audit_logs.view", "audit_logs", "view", "View Audit Logs",
        "Inspect immutable RBAC and permission change audit history.", is_protected=True,
    ),
    PermissionDef(
        "audit_logs.export", "audit_logs", "export", "Export Audit Logs",
        "Export RBAC audit logs.", is_protected=True,
    ),
)

ALL_PERMISSION_CODES: frozenset[str] = frozenset(p.code for p in PERMISSION_CATALOGUE)
PERMISSION_MAP: dict[str, PermissionDef] = {p.code: p for p in PERMISSION_CATALOGUE}

# Default permission bundles for predefined system roles
_TENANT_DEFAULT_PERMS: frozenset[str] = frozenset(
    {
        "dashboard.view",
        "tenants.view",
        "tenants.edit",
        "tenancies.view",
        "households.view",
        "households.manage",
        "roommate_preferences.view",
        "roommate_preferences.edit",
        "rent_charges.view",
        "payments.view",
        "deposits.view",
        "shared_expenses.view",
        "shared_expenses.create",
        "settlements.view",
        "settlements.create",
        "settlements.approve",
        "maintenance.view",
        "maintenance.create",
        "documents.view",
        "documents.upload",
        "documents.download",
        "ai_roommates.view",
        "ai_roommates.create",
        "ai_finance.view",
        "ai_finance.create",
        "ai_support.view",
        "ai_support.create",
        "notifications.view",
        "notifications.manage",
    }
)

_LIMITED_TENANT_DEFAULT_PERMS: frozenset[str] = frozenset(
    {
        "dashboard.view",
        "tenants.view",
        "tenancies.view",
        "rent_charges.view",
        "payments.view",
        "deposits.view",
        "maintenance.view",
        "documents.view",
        "ai_support.view",
        "ai_support.create",
        "notifications.view",
    }
)

_MANAGER_DEFAULT_PERMS: frozenset[str] = frozenset(
    {
        "dashboard.view",
        "properties.view",
        "properties.edit",
        "buildings.view",
        "buildings.create",
        "buildings.edit",
        "units.view",
        "units.create",
        "units.edit",
        "rooms.view",
        "rooms.create",
        "rooms.edit",
        "beds.view",
        "beds.create",
        "beds.edit",
        "users.view",
        "users.create",
        "users.invite",
        "permissions.delegate",
        "tenants.view",
        "tenants.create",
        "tenants.edit",
        "tenants.invite",
        "tenants.manage_permissions",
        "tenancies.view",
        "tenancies.create",
        "tenancies.edit",
        "tenancies.assign",
        "households.view",
        "households.create",
        "households.edit",
        "roommate_preferences.view",
        "rent_charges.view",
        "rent_charges.create",
        "rent_charges.edit",
        "payments.view",
        "payments.create",
        "deposits.view",
        "deposits.create",
        "shared_expenses.view",
        "shared_expenses.create",
        "settlements.view",
        "settlements.create",
        "maintenance.view",
        "maintenance.create",
        "maintenance.edit",
        "maintenance.assign",
        "documents.view",
        "documents.upload",
        "documents.download",
        "documents.approve",
        "analytics.view",
        "reports.view",
        "ai_listing.view",
        "ai_listing.create",
        "ai_roommates.view",
        "ai_finance.view",
        "ai_finance.create",
        "ai_support.view",
        "ai_support.create",
        "notifications.view",
        "notifications.manage",
    }
)

_SENIOR_MANAGER_DEFAULT_PERMS: frozenset[str] = _MANAGER_DEFAULT_PERMS | frozenset(
    {
        "buildings.delete",
        "units.delete",
        "rooms.delete",
        "beds.delete",
        "tenants.delete",
        "tenancies.delete",
        "households.delete",
        "rent_charges.delete",
        "payments.approve",
        "payments.export",
        "deposits.edit",
        "deposits.approve",
        "maintenance.approve",
        "documents.delete",
        "reports.export",
    }
)

# Property Owner has full portfolio, user, role, permission, delegation & audit authority
_OWNER_DEFAULT_PERMS: frozenset[str] = ALL_PERMISSION_CODES


@dataclass(frozen=True)
class PredefinedRoleDef:
    name: str
    display_name: str
    description: str
    category: str
    is_system: bool
    is_protected: bool
    can_be_delegated: bool
    permissions: frozenset[str]


PREDEFINED_ROLES: tuple[PredefinedRoleDef, ...] = (
    PredefinedRoleDef(
        name=RoleName.ADMIN.value,
        display_name="Superadmin",
        description=(
            "Unrestricted platform-wide superadmin authority. "
            "Protected from removal or override."
        ),
        category=RoleCategory.SYSTEM.value,
        is_system=True,
        is_protected=True,
        can_be_delegated=False,
        permissions=ALL_PERMISSION_CODES,
    ),
    PredefinedRoleDef(
        name=RoleName.PROPERTY_OWNER.value,
        display_name="Property Owner",
        description=(
            "Full administrative authority over portfolio properties, roles, "
            "permissions, delegation policies, and audit logs."
        ),
        category=RoleCategory.SYSTEM.value,
        is_system=True,
        is_protected=True,
        can_be_delegated=False,
        permissions=_OWNER_DEFAULT_PERMS,
    ),
    PredefinedRoleDef(
        name=RoleName.SENIOR_PROPERTY_MANAGER.value,
        display_name="Senior Property Manager",
        description=(
            "Configurable elevated property operations role with reporting "
            "and approval powers below Owner authority."
        ),
        category=RoleCategory.MANAGEMENT.value,
        is_system=True,
        is_protected=False,
        can_be_delegated=False,
        permissions=_SENIOR_MANAGER_DEFAULT_PERMS,
    ),
    PredefinedRoleDef(
        name=RoleName.PROPERTY_MANAGER.value,
        display_name="Property Manager",
        description=(
            "Delegated day-to-day property, tenancy, maintenance, and "
            "Owner-approved tenant permission management."
        ),
        category=RoleCategory.MANAGEMENT.value,
        is_system=True,
        is_protected=False,
        can_be_delegated=False,
        permissions=_MANAGER_DEFAULT_PERMS,
    ),
    PredefinedRoleDef(
        name=RoleName.TENANT.value,
        display_name="Tenant",
        description=(
            "Standard tenant access to personal lease, rent statements, "
            "maintenance requests, documents, households, and AI assistants."
        ),
        category=RoleCategory.TENANT.value,
        is_system=True,
        is_protected=False,
        can_be_delegated=True,
        permissions=_TENANT_DEFAULT_PERMS,
    ),
    PredefinedRoleDef(
        name=RoleName.LIMITED_TENANT.value,
        display_name="Limited Tenant",
        description=(
            "Restricted read-only tenant profile without document upload, "
            "maintenance submission, or shared expense creation."
        ),
        category=RoleCategory.TENANT.value,
        is_system=True,
        is_protected=False,
        can_be_delegated=True,
        permissions=_LIMITED_TENANT_DEFAULT_PERMS,
    ),
    PredefinedRoleDef(
        name=RoleName.ROOMMATE.value,
        display_name="Roommate",
        description=(
            "Co-living roommate access with household participation, "
            "shared expenses, and roommate compatibility matching."
        ),
        category=RoleCategory.TENANT.value,
        is_system=True,
        is_protected=False,
        can_be_delegated=True,
        permissions=_TENANT_DEFAULT_PERMS,
    ),
)
