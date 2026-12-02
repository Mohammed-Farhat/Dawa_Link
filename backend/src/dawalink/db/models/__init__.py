"""Every table model, in the seven areas of docs/database.md §3.

Importing this package registers all 37 tables on `Base.metadata`, which Alembic and the
tests read.
"""

from dawalink.db.models.admin import AbuseFlag, Escalation
from dawalink.db.models.agent import (
    AgentRun,
    AgentToolCall,
    AnswerReport,
    ChatMessage,
    Conversation,
    Proposal,
)
from dawalink.db.models.catalog import CatalogImport, PricingTier, Product, ProductIngredient
from dawalink.db.models.identity import (
    Area,
    ClientProfile,
    District,
    EmailVerificationToken,
    PasswordResetToken,
    Pharmacy,
    PharmacyHours,
    SearchHistory,
    Session,
    User,
)
from dawalink.db.models.inventory import InventoryItem, InventoryUpload, InventoryUploadRow
from dawalink.db.models.operations import (
    AppState,
    AuditEvent,
    EmailOutbox,
    Notification,
    TravelTimeCache,
)
from dawalink.db.models.orders import Order
from dawalink.db.models.sourcing import (
    Claim,
    ClaimSkip,
    EarlyReleaseAsk,
    EarlyReleaseRequest,
    RequestItem,
    SourcingRequest,
)

__all__ = [
    "AbuseFlag",
    "AgentRun",
    "AgentToolCall",
    "AnswerReport",
    "AppState",
    "Area",
    "AuditEvent",
    "CatalogImport",
    "ChatMessage",
    "Claim",
    "ClaimSkip",
    "ClientProfile",
    "Conversation",
    "District",
    "EarlyReleaseAsk",
    "EarlyReleaseRequest",
    "EmailOutbox",
    "EmailVerificationToken",
    "Escalation",
    "InventoryItem",
    "InventoryUpload",
    "InventoryUploadRow",
    "Notification",
    "Order",
    "PasswordResetToken",
    "Pharmacy",
    "PharmacyHours",
    "PricingTier",
    "Product",
    "ProductIngredient",
    "Proposal",
    "RequestItem",
    "SearchHistory",
    "Session",
    "SourcingRequest",
    "TravelTimeCache",
    "User",
]
