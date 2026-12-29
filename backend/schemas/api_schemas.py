"""Pydantic v2 schemas for the REST API (/api/v1/)."""
from __future__ import annotations

from typing import Any, Optional

from pydantic import BaseModel, Field


# --- Auth & Identity ---
class RegisterIn(BaseModel):
    full_name: str = Field(min_length=2, max_length=160)
    phone: str = Field(min_length=6, max_length=32)
    email: Optional[str] = None
    password: str = Field(min_length=6, max_length=128)
    role: str = "farmer"
    state_name: Optional[str] = "القضارف"
    locality_name: Optional[str] = None
    preferred_lang: str = "ar"
    organization_id: Optional[int] = None


class LoginIn(BaseModel):
    phone: str
    password: str


class OTPVerifyIn(BaseModel):
    otp_code: str


class VerificationReviewIn(BaseModel):
    status: str  # Pending Review / Verified / Rejected
    notes: Optional[str] = None


class ConsentIn(BaseModel):
    purpose: str
    granted: bool
    policy_version: str = "1.0"
    notes: Optional[str] = None


class DataRequestIn(BaseModel):
    request_type: str  # access, export, correction, deletion, objection
    details: Optional[str] = None


# --- Agriculture ---
class OrganizationIn(BaseModel):
    name_ar: str
    name_en: Optional[str] = None
    org_type: str = "cooperative"
    state_name: Optional[str] = "القضارف"
    registration_number: Optional[str] = None


class FarmIn(BaseModel):
    name: str
    state_name: str
    locality_name: Optional[str] = None
    area_feddan: Optional[float] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    location_consent: bool = False
    season: str = "خريف 2026"
    notes: Optional[str] = None


# --- Marketplace ---
class ListingIn(BaseModel):
    client_mutation_id: Optional[str] = None
    crop_id: int
    farm_id: Optional[int] = None
    variety: Optional[str] = None
    grade: Optional[str] = "A"
    purity_pct: Optional[float] = None
    moisture_pct: Optional[float] = None
    moisture_source: Optional[str] = "manual"
    color: Optional[str] = None
    quantity: float = Field(gt=0)
    unit: str = "ton"
    weight_per_unit_kg: Optional[float] = None
    asking_price: float = Field(gt=0)
    currency: str = "SDG"
    state_name: str
    locality_name: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None
    available_from: str
    image_url: Optional[str] = None
    description: Optional[str] = None


class ListingUpdateIn(BaseModel):
    quantity: Optional[float] = Field(default=None, gt=0)
    asking_price: Optional[float] = Field(default=None, gt=0)
    grade: Optional[str] = None
    status: Optional[str] = None
    description: Optional[str] = None


class PurchaseRequestIn(BaseModel):
    client_mutation_id: Optional[str] = None
    crop_id: int
    preferred_variety: Optional[str] = None
    min_grade: Optional[str] = None
    max_moisture_pct: Optional[float] = None
    quantity: float = Field(gt=0)
    unit: str = "ton"
    weight_per_unit_kg: Optional[float] = None
    target_price: float = Field(gt=0)
    currency: str = "SDG"
    state_name: str
    locality_name: Optional[str] = None
    needed_by: str
    notes: Optional[str] = None


class PriceObservationIn(BaseModel):
    crop_id: int
    state_name: str
    market_name: str
    grade: Optional[str] = "A"
    price_per_ton_sdg: float = Field(gt=0)
    observed_date: str
    source_name: str
    source_type: str = "manual"


# --- Negotiation ---
class ConversationIn(BaseModel):
    listing_id: Optional[int] = None
    request_id: Optional[int] = None
    seller_user_id: Optional[int] = None
    buyer_user_id: Optional[int] = None
    broker_user_id: Optional[int] = None
    subject: str = "تفاوض صفقة زراعية"


class MessageIn(BaseModel):
    client_mutation_id: Optional[str] = None
    body: str = Field(min_length=1)


class OfferIn(BaseModel):
    quantity: float = Field(gt=0)
    unit: str = "ton"
    unit_price: float = Field(gt=0)
    currency: str = "SDG"
    delivery_date: Optional[str] = None
    delivery_location: Optional[str] = None
    terms_notes: Optional[str] = None
    parent_offer_id: Optional[int] = None


# --- Transactions & Payments ---
class PaymentManualIn(BaseModel):
    idempotency_key: str
    amount: float = Field(gt=0)
    currency: str = "SDG"
    provider_name: str = "bankak_manual"
    proof_reference: str = Field(min_length=3)


class PaymentReviewIn(BaseModel):
    status: str  # Paid, Rejected, Under Review, Refunded
    review_notes: Optional[str] = None


class GatewayCallbackIn(BaseModel):
    idempotency_key: str
    provider_reference: str
    status: str  # Paid / Failed / Refunded
    signature_token: str = "verified-demo-sig"


# --- Logistics ---
class TransportProviderIn(BaseModel):
    company_name: str
    phone: str
    license_ref: Optional[str] = None
    coverage_states: str = "القضارف، سنار، النيل الأبيض"
    base_rate_per_km_ton: float = 450.0


class VehicleIn(BaseModel):
    plate_number: str
    vehicle_type: str = "شاحنة 20 طن"
    capacity_tons: float = 20.0


class TransportRequestIn(BaseModel):
    transaction_id: int
    provider_id: Optional[int] = None
    vehicle_id: Optional[int] = None
    origin_location: str
    destination_location: str
    distance_km: float = Field(gt=0)
    quantity_tons: float = Field(gt=0)


class DeliveryEventIn(BaseModel):
    event_type: str
    location_note: Optional[str] = None
    latitude: Optional[float] = None
    longitude: Optional[float] = None


class DeliveryVerifyIn(BaseModel):
    otp_code: Optional[str] = None
    pod_photo_ref: Optional[str] = None


class InspectionIn(BaseModel):
    agreed_quantity: float = Field(gt=0)
    received_quantity: float = Field(ge=0)
    outcome: str  # Accepted / Partially Accepted / Rejected
    quality_notes: Optional[str] = None
    photo_refs: list[str] = []
    proposed_adjusted_value: Optional[float] = None
    parties_approved: bool = False


class CancelTransportIn(BaseModel):
    reason: str = Field(min_length=3)


# --- Disputes & Reviews ---
class DisputeIn(BaseModel):
    transaction_id: int
    reason: str
    description: str


class DisputeUpdateIn(BaseModel):
    status: str  # Evidence Requested, Under Review, Resolved, Reopened, Closed
    response_text: Optional[str] = None
    admin_decision: Optional[str] = None


class EvidenceIn(BaseModel):
    evidence_type: str = "document"
    file_ref: str
    caption: Optional[str] = None


class ReviewIn(BaseModel):
    transaction_id: int
    rating: int = Field(ge=1, le=5)
    quality_score: Optional[int] = Field(default=None, ge=1, le=5)
    punctuality_score: Optional[int] = Field(default=None, ge=1, le=5)
    communication_score: Optional[int] = Field(default=None, ge=1, le=5)
    comment: Optional[str] = None


# --- Offline Sync ---
class SyncBatchItem(BaseModel):
    client_mutation_id: str
    entity_type: str  # listing / purchase_request / message
    operation: str = "create"
    payload: dict[str, Any]
    client_updated_at: Optional[str] = None


class SyncBatchIn(BaseModel):
    operations: list[SyncBatchItem]


# --- AI ---
class PriceGuidanceIn(BaseModel):
    crop_id: int
    state_name: str
    grade: Optional[str] = "A"
    seller_price_per_ton: Optional[float] = None


class VisualInspectionIn(BaseModel):
    crop_name: str
    image_filename: str
    notes: Optional[str] = None
