"""Enumerations and state machines aligned with Decisions 1–65."""
from __future__ import annotations

from enum import Enum


class UserRole(str, Enum):
    FARMER = "farmer"
    TRADER = "trader"
    BUYER = "buyer"
    BROKER = "broker"
    ADMIN = "admin"
    AGRICULTURAL_ORGANIZATION = "agricultural_organization"
    TRANSPORT_PROVIDER = "transport_provider"


class VerificationStatus(str, Enum):
    """Decision 7."""
    UNVERIFIED = "Unverified"
    PHONE_VERIFIED = "Phone Verified"
    PENDING_REVIEW = "Pending Review"
    VERIFIED = "Verified"
    REJECTED = "Rejected"


class ListingStatus(str, Enum):
    DRAFT = "Draft"
    ACTIVE = "Active"
    PAUSED = "Paused"
    SOLD = "Sold"
    CLOSED = "Closed"


class RequestStatus(str, Enum):
    DRAFT = "Draft"
    OPEN = "Open"
    PAUSED = "Paused"
    FULFILLED = "Fulfilled"
    CLOSED = "Closed"


class OfferStatus(str, Enum):
    PENDING = "Pending"
    COUNTERED = "Countered"
    ACCEPTED = "Accepted"
    REJECTED = "Rejected"
    WITHDRAWN = "Withdrawn"


class TransactionStatus(str, Enum):
    """Decision 3 & Decision 46."""
    AGREED = "Agreed"
    IN_LOGISTICS = "In Logistics"
    DELIVERED = "Delivered"
    PENDING_CONFIRMATION = "Pending Confirmation"
    COMPLETED = "Completed"
    DISPUTED = "Disputed"
    CANCELLED = "Cancelled"


class PaymentStatus(str, Enum):
    """Decision 5."""
    PENDING = "Pending"
    SUBMITTED = "Submitted"
    UNDER_REVIEW = "Under Review"
    PAID = "Paid"
    REJECTED = "Rejected"
    FAILED = "Failed"
    REFUNDED = "Refunded"


class PaymentMethod(str, Enum):
    MANUAL_PROOF = "manual_proof"
    ELECTRONIC_GATEWAY = "electronic_gateway"


class TransportApprovalStatus(str, Enum):
    """Decision 39."""
    PENDING_REVIEW = "Pending Review"
    UNDER_REVIEW = "Under Review"
    APPROVED = "Approved"
    REJECTED = "Rejected"
    SUSPENDED = "Suspended"
    REVOKED = "Revoked"


class TransportRequestStatus(str, Enum):
    REQUESTED = "Requested"
    QUOTED = "Quoted"
    APPROVED = "Approved"
    IN_TRANSIT = "In Transit"
    ARRIVED = "Arrived"
    DELIVERED = "Delivered"
    CANCELLED = "Cancelled"


class InspectionOutcome(str, Enum):
    """Decisions 42 & 43."""
    ACCEPTED = "Accepted"
    PARTIALLY_ACCEPTED = "Partially Accepted"
    REJECTED = "Rejected"


class DisputeStatus(str, Enum):
    """Decision 4."""
    OPEN = "Open"
    EVIDENCE_REQUESTED = "Evidence Requested"
    UNDER_REVIEW = "Under Review"
    RESOLVED = "Resolved"
    REOPENED = "Reopened"
    CLOSED = "Closed"


class DataClassification(str, Enum):
    """Decision 50."""
    PUBLIC = "Public"
    INTERNAL = "Internal"
    CONFIDENTIAL = "Confidential"
    RESTRICTED = "Restricted"


class UnitCode(str, Enum):
    """Decision 17: supported units without silent conversion."""
    KG = "kg"
    TON = "ton"
    SACK = "sack"  # جوال
    BAG = "bag"    # كيس


class NotificationChannel(str, Enum):
    """Decision 15."""
    IN_APP = "in_app"
    PUSH = "push"
    EMAIL = "email"
    SMS = "sms"


class SyncActionStatus(str, Enum):
    """Decisions 20 & 47."""
    APPLIED = "applied"
    DUPLICATE = "duplicate"
    CONFLICT = "conflict"
    REJECTED = "rejected"
