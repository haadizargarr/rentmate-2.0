"""Model registry.

Importing this package registers every model on the declarative metadata so
Alembic autogenerate and the application can resolve them.
"""

from app.models.base import Base, BaseModel, TimestampMixin, UUIDPrimaryKeyMixin
from app.models.document import Document, DocumentHistory
from app.models.enums import (
    BedStatus,
    DepositStatus,
    DepositTransactionType,
    DocumentAction,
    DocumentCategory,
    DocumentVerificationStatus,
    DocumentVisibility,
    ExpenseCategory,
    ExpenseSplitType,
    ExpenseStatus,
    HouseholdMemberRole,
    HouseholdMembershipStatus,
    HouseholdStatus,
    MaintenanceCategory,
    MaintenancePriority,
    MaintenanceStatus,
    NotificationPriority,
    NotificationType,
    PaymentMethod,
    PaymentStatus,
    PermissionOverrideEffect,
    PropertyStatus,
    PropertyType,
    RentChargeStatus,
    RentCycle,
    RoleCategory,
    RoleName,
    RoomStatus,
    RoomType,
    SettlementStatus,
    TenancyStatus,
    TenantStatus,
    UserStatus,
)
from app.models.expense import ExpenseParticipant, Settlement, SharedExpense
from app.models.finance import DepositTransaction, Payment, RentCharge
from app.models.household import Household, HouseholdMembership
from app.models.invitation import UserInvitation
from app.models.maintenance import MaintenanceNote, MaintenanceRequest
from app.models.notification import Notification
from app.models.password_reset import PasswordResetToken
from app.models.property import (
    Bed,
    Building,
    Property,
    PropertyManager,
    Room,
    Unit,
)
from app.models.rbac import (
    ManagerDelegationPolicy,
    Permission,
    RbacAuditLog,
    RolePermission,
    UserPermissionOverride,
)
from app.models.roommate_preference import RoommatePreference
from app.models.scheduler import ScheduledJobExecution, ScheduledReminderLog
from app.models.tenant import Tenancy, Tenant
from app.models.user import Role, User, UserRole
from app.models.workspace import SupportSession, Workspace, WorkspaceMembership

__all__ = [
    "Base",
    "BaseModel",
    "TimestampMixin",
    "UUIDPrimaryKeyMixin",
    "PasswordResetToken",
    "UserInvitation",
    "RoleName",
    "RoleCategory",
    "PermissionOverrideEffect",
    "UserStatus",
    "PropertyType",
    "PropertyStatus",
    "RentCycle",
    "RoomType",
    "RoomStatus",
    "BedStatus",
    "TenantStatus",
    "TenancyStatus",
    "RentChargeStatus",
    "PaymentMethod",
    "PaymentStatus",
    "DepositStatus",
    "DepositTransactionType",
    "HouseholdStatus",
    "HouseholdMemberRole",
    "HouseholdMembershipStatus",
    "ExpenseCategory",
    "ExpenseStatus",
    "ExpenseSplitType",
    "SettlementStatus",
    "MaintenanceCategory",
    "MaintenancePriority",
    "MaintenanceStatus",
    "DocumentCategory",
    "DocumentVisibility",
    "DocumentVerificationStatus",
    "DocumentAction",
    "NotificationType",
    "NotificationPriority",
    "User",
    "Role",
    "UserRole",
    "Permission",
    "RolePermission",
    "UserPermissionOverride",
    "ManagerDelegationPolicy",
    "RbacAuditLog",
    "Property",
    "PropertyManager",
    "Building",
    "Unit",
    "Room",
    "Bed",
    "Tenant",
    "Tenancy",
    "RentCharge",
    "Payment",
    "DepositTransaction",
    "Household",
    "HouseholdMembership",
    "SharedExpense",
    "ExpenseParticipant",
    "Settlement",
    "MaintenanceRequest",
    "MaintenanceNote",
    "Document",
    "DocumentHistory",
    "Notification",
    "ScheduledJobExecution",
    "ScheduledReminderLog",
    "RoommatePreference",
    "Workspace",
    "WorkspaceMembership",
    "SupportSession",
]




