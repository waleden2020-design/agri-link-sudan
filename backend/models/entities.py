"""Complete SQLAlchemy relational model covering all 12 logical schemas (Section 16 & Decision 31).

Logical PostgreSQL schemas represented here:
  identity, geography, agriculture, marketplace, negotiation, transactions,
  finance, reputation, artificial_intelligence, communications, analytics, system.
When ALS_USE_PG_SCHEMAS=true on PostgreSQL, tables attach directly to those schemas.
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional

from sqlalchemy import (
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from backend.core.config import settings
from backend.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _schema_args(schema_name: str, *extra) -> tuple | dict:
    if settings.use_pg_schemas and not settings.database_url.startswith("sqlite"):
        if extra:
            return (*extra, {"schema": schema_name})
        return {"schema": schema_name}
    if extra:
        return extra
    return {}


def _fk(schema_name: str, table_col: str) -> str:
    if settings.use_pg_schemas and not settings.database_url.startswith("sqlite"):
        return f"{schema_name}.{table_col}"
    return table_col


# ==============================================================================
# Schema: identity
# ==============================================================================

class Organization(Base):
    __tablename__ = "organizations"
    __table_args__ = _schema_args("identity")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    name_ar: Mapped[str] = mapped_column(String(200), nullable=False)
    name_en: Mapped[Optional[str]] = mapped_column(String(200), nullable=True)
    org_type: Mapped[str] = mapped_column(String(60), default="cooperative")
    state_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    registration_number: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    verification_status: Mapped[str] = mapped_column(String(40), default="Pending Review")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class User(Base):
    __tablename__ = "users"
    __table_args__ = _schema_args("identity")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    full_name: Mapped[str] = mapped_column(String(160), nullable=False)
    phone: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    email: Mapped[Optional[str]] = mapped_column(String(180), unique=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(256), nullable=False)
    role: Mapped[str] = mapped_column(String(40), nullable=False, index=True)
    organization_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(_fk("identity", "organizations.id")), nullable=True
    )
    state_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    locality_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    preferred_lang: Mapped[str] = mapped_column(String(5), default="ar")

    # Verification workflow (Decision 7)
    verification_status: Mapped[str] = mapped_column(String(40), default="Unverified", index=True)
    phone_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    otp_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    otp_expires_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    id_document_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verification_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)

    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Consent(Base):
    """Decision 51: Separate purpose-based consent with versions and withdrawal."""
    __tablename__ = "consents"
    __table_args__ = _schema_args("identity")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    organization_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(_fk("identity", "organizations.id")), nullable=True
    )
    purpose: Mapped[str] = mapped_column(String(80), nullable=False)  # location, notifications, ai_training, analytics
    policy_version: Mapped[str] = mapped_column(String(20), default="1.0")
    granted: Mapped[bool] = mapped_column(Boolean, default=False)
    granted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawn_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)


class DataRequest(Base):
    """Decision 52: Data subject rights requests (access, export, correction, deletion, objection)."""
    __tablename__ = "data_requests"
    __table_args__ = _schema_args("identity")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    request_type: Mapped[str] = mapped_column(String(40), nullable=False)
    status: Mapped[str] = mapped_column(String(30), default="Open")
    details: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    resolution_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


# ==============================================================================
# Schema: geography
# ==============================================================================

class State(Base):
    """Decisions 18 & 19: All 18 Sudan states supported; 3 pilot states flagged."""
    __tablename__ = "states"
    __table_args__ = _schema_args("geography")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(12), unique=True, index=True)
    name_ar: Mapped[str] = mapped_column(String(100), unique=True, nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    is_pilot: Mapped[bool] = mapped_column(Boolean, default=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True)
    region_ar: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)


class Locality(Base):
    __tablename__ = "localities"
    __table_args__ = _schema_args("geography")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    state_id: Mapped[int] = mapped_column(ForeignKey(_fk("geography", "states.id")), index=True)
    name_ar: Mapped[str] = mapped_column(String(120), nullable=False)
    name_en: Mapped[str] = mapped_column(String(120), nullable=False)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)


# ==============================================================================
# Schema: agriculture
# ==============================================================================

class Crop(Base):
    __tablename__ = "crops"
    __table_args__ = _schema_args("agriculture")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    code: Mapped[str] = mapped_column(String(40), unique=True, index=True)
    name_ar: Mapped[str] = mapped_column(String(100), nullable=False)
    name_en: Mapped[str] = mapped_column(String(100), nullable=False)
    category_ar: Mapped[str] = mapped_column(String(60), default="محاصيل زيتية وحبوب")
    is_pilot_crop: Mapped[bool] = mapped_column(Boolean, default=True)
    default_unit: Mapped[str] = mapped_column(String(20), default="ton")


class CropSpecification(Base):
    __tablename__ = "crop_specifications"
    __table_args__ = _schema_args("agriculture")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey(_fk("agriculture", "crops.id")), index=True)
    variety_ar: Mapped[str] = mapped_column(String(100), nullable=False)
    variety_en: Mapped[str] = mapped_column(String(100), nullable=False)
    grade: Mapped[str] = mapped_column(String(40), default="A")
    typical_moisture_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    typical_purity_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    color_ar: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)


class Farm(Base):
    __tablename__ = "farms"
    __table_args__ = _schema_args("agriculture")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    owner_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    organization_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(_fk("identity", "organizations.id")), nullable=True
    )
    name: Mapped[str] = mapped_column(String(160), nullable=False)
    state_name: Mapped[str] = mapped_column(String(100), index=True)
    locality_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    area_feddan: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    location_consent: Mapped[bool] = mapped_column(Boolean, default=False)
    season: Mapped[str] = mapped_column(String(40), default="خريف 2026")
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# Schema: marketplace
# ==============================================================================

class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = _schema_args("marketplace")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    client_mutation_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    seller_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    organization_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(_fk("identity", "organizations.id")), nullable=True
    )
    farm_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("agriculture", "farms.id")), nullable=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey(_fk("agriculture", "crops.id")), index=True)
    variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    grade: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    purity_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    moisture_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    moisture_source: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)  # manual/lab_tested (Decision 12)
    color: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)  # kg, ton, sack, bag
    weight_per_unit_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    asking_price: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="SDG")
    state_name: Mapped[str] = mapped_column(String(100), index=True)
    locality_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    available_from: Mapped[str] = mapped_column(String(20), nullable=False)  # YYYY-MM-DD
    image_url: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Active", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class PurchaseRequest(Base):
    __tablename__ = "purchase_requests"
    __table_args__ = _schema_args("marketplace")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    client_mutation_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    buyer_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    organization_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(_fk("identity", "organizations.id")), nullable=True
    )
    crop_id: Mapped[int] = mapped_column(ForeignKey(_fk("agriculture", "crops.id")), index=True)
    preferred_variety: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    min_grade: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    max_moisture_pct: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    weight_per_unit_kg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    target_price: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="SDG")
    state_name: Mapped[str] = mapped_column(String(100), index=True)
    locality_name: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    needed_by: Mapped[str] = mapped_column(String(20), nullable=False)  # YYYY-MM-DD
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Open", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class PriceObservation(Base):
    """Historical pricing observations with explicit source & date (Decision 11 & 23)."""
    __tablename__ = "price_observations"
    __table_args__ = _schema_args("marketplace")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    crop_id: Mapped[int] = mapped_column(ForeignKey(_fk("agriculture", "crops.id")), index=True)
    state_name: Mapped[str] = mapped_column(String(100), index=True)
    market_name: Mapped[str] = mapped_column(String(140), nullable=False)
    grade: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    price_per_ton_sdg: Mapped[float] = mapped_column(Float, nullable=False)
    observed_date: Mapped[str] = mapped_column(String(20), index=True)
    source_name: Mapped[str] = mapped_column(String(160), nullable=False)
    source_type: Mapped[str] = mapped_column(String(40), default="field_survey")  # official/manual/field_survey
    quality_flag: Mapped[str] = mapped_column(String(30), default="verified_reference")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class MatchResult(Base):
    __tablename__ = "match_results"
    __table_args__ = _schema_args("marketplace")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    request_id: Mapped[int] = mapped_column(ForeignKey(_fk("marketplace", "purchase_requests.id")), index=True)
    listing_id: Mapped[int] = mapped_column(ForeignKey(_fk("marketplace", "listings.id")), index=True)
    total_score: Mapped[float] = mapped_column(Float, nullable=False)
    breakdown_json: Mapped[str] = mapped_column(Text, nullable=False)
    missing_fields_json: Mapped[str] = mapped_column(Text, default="[]")
    explanation_ar: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# Schema: negotiation
# ==============================================================================

class Conversation(Base):
    __tablename__ = "conversations"
    __table_args__ = _schema_args("negotiation")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    listing_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("marketplace", "listings.id")), nullable=True)
    request_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(_fk("marketplace", "purchase_requests.id")), nullable=True
    )
    seller_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    buyer_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    broker_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("identity", "users.id")), nullable=True)
    subject: Mapped[str] = mapped_column(String(200), default="تفاوض صفقة زراعية")
    status: Mapped[str] = mapped_column(String(30), default="Active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = _schema_args("negotiation")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey(_fk("negotiation", "conversations.id")), index=True)
    sender_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    client_mutation_id: Mapped[Optional[str]] = mapped_column(String(100), unique=True, nullable=True)
    body: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Offer(Base):
    """Decision 14: Offers, counter-offers, quantity/price revisions, accept/reject."""
    __tablename__ = "offers"
    __table_args__ = _schema_args("negotiation")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey(_fk("negotiation", "conversations.id")), index=True)
    sender_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    parent_offer_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("negotiation", "offers.id")), nullable=True)
    quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="SDG")
    delivery_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    delivery_location: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    terms_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Pending", index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Agreement(Base):
    __tablename__ = "agreements"
    __table_args__ = _schema_args("negotiation")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    conversation_id: Mapped[int] = mapped_column(ForeignKey(_fk("negotiation", "conversations.id")), index=True)
    accepted_offer_id: Mapped[int] = mapped_column(ForeignKey(_fk("negotiation", "offers.id")))
    seller_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    buyer_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    crop_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("agriculture", "crops.id")), nullable=True)
    agreed_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    unit: Mapped[str] = mapped_column(String(20), nullable=False)
    agreed_unit_price: Mapped[float] = mapped_column(Float, nullable=False)
    agreed_total_value: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="SDG")
    delivery_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    delivery_location: Mapped[Optional[str]] = mapped_column(String(160), nullable=True)
    terms_json: Mapped[str] = mapped_column(Text, default="{}")
    amendment_history_json: Mapped[str] = mapped_column(Text, default="[]")
    status: Mapped[str] = mapped_column(String(30), default="Active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# Schema: transactions & finance
# ==============================================================================

class Transaction(Base):
    """Decision 3 & Decision 46: Dual confirmation, dispute hold, logistics gate before closing."""
    __tablename__ = "transactions"
    __table_args__ = _schema_args("transactions")

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    agreement_id: Mapped[int] = mapped_column(ForeignKey(_fk("negotiation", "agreements.id")), unique=True)
    seller_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    buyer_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    broker_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("identity", "users.id")), nullable=True)
    original_value: Mapped[float] = mapped_column(Float, nullable=False)
    final_approved_value: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="SDG")
    seller_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    buyer_confirmed: Mapped[bool] = mapped_column(Boolean, default=False)
    status: Mapped[str] = mapped_column(String(40), default="Agreed", index=True)
    inspection_completed: Mapped[bool] = mapped_column(Boolean, default=False)
    notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Payment(Base):
    """Decisions 5, 36, 37: No card storage, manual proof review, gateway callback, idempotency."""
    __tablename__ = "payments"
    __table_args__ = _schema_args("finance")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey(_fk("transactions", "transactions.id")), index=True)
    payer_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    idempotency_key: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    method: Mapped[str] = mapped_column(String(40), default="manual_proof")
    provider_name: Mapped[str] = mapped_column(String(80), default="bankak_manual")
    provider_reference: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="SDG")
    proof_reference: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Pending", index=True)
    reviewed_by_admin_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("identity", "users.id")), nullable=True)
    review_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    callback_verified: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class Commission(Base):
    """Decisions 2 & 44: 2% total (1% seller + 1% buyer), frozen during disputes, only on Completed."""
    __tablename__ = "commissions"
    __table_args__ = _schema_args("finance")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey(_fk("transactions", "transactions.id")), unique=True)
    base_value: Mapped[float] = mapped_column(Float, nullable=False)
    seller_rate: Mapped[float] = mapped_column(Float, default=0.01)
    buyer_rate: Mapped[float] = mapped_column(Float, default=0.01)
    seller_amount: Mapped[float] = mapped_column(Float, nullable=False)
    buyer_amount: Mapped[float] = mapped_column(Float, nullable=False)
    total_amount: Mapped[float] = mapped_column(Float, nullable=False)
    currency: Mapped[str] = mapped_column(String(8), default="SDG")
    status: Mapped[str] = mapped_column(String(30), default="Accrued")  # Accrued, Frozen, Due, Waived, Settled
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


# ==============================================================================
# Logistics (part of transactions / logistics domain, Decisions 38–47)
# ==============================================================================

class TransportProvider(Base):
    __tablename__ = "transport_providers"
    __table_args__ = _schema_args("transactions")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("identity", "users.id")), nullable=True)
    company_name: Mapped[str] = mapped_column(String(180), nullable=False)
    phone: Mapped[str] = mapped_column(String(40), nullable=False)
    license_ref: Mapped[Optional[str]] = mapped_column(String(120), nullable=True)
    coverage_states: Mapped[str] = mapped_column(String(255), default="القضارف، سنار، النيل الأبيض")
    base_rate_per_km_ton: Mapped[float] = mapped_column(Float, default=450.0)
    approval_status: Mapped[str] = mapped_column(String(30), default="Pending Review")  # Decision 39
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Vehicle(Base):
    __tablename__ = "vehicles"
    __table_args__ = _schema_args("transactions")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    provider_id: Mapped[int] = mapped_column(ForeignKey(_fk("transactions", "transport_providers.id")), index=True)
    plate_number: Mapped[str] = mapped_column(String(40), unique=True, nullable=False)
    vehicle_type: Mapped[str] = mapped_column(String(60), default="شاحنة 20 طن")
    capacity_tons: Mapped[float] = mapped_column(Float, default=20.0)
    is_available: Mapped[bool] = mapped_column(Boolean, default=True)


class TransportRequest(Base):
    __tablename__ = "transport_requests"
    __table_args__ = _schema_args("transactions")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey(_fk("transactions", "transactions.id")), index=True)
    provider_id: Mapped[Optional[int]] = mapped_column(
        ForeignKey(_fk("transactions", "transport_providers.id")), nullable=True
    )
    vehicle_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("transactions", "vehicles.id")), nullable=True)
    origin_location: Mapped[str] = mapped_column(String(180), nullable=False)
    destination_location: Mapped[str] = mapped_column(String(180), nullable=False)
    distance_km: Mapped[float] = mapped_column(Float, default=120.0)
    quantity_tons: Mapped[float] = mapped_column(Float, nullable=False)
    estimated_cost_sdg: Mapped[float] = mapped_column(Float, nullable=False)  # Non-binding (Decision 40)
    agreed_cost_sdg: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    delivery_otp_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    pod_photo_ref: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    status: Mapped[str] = mapped_column(String(30), default="Requested", index=True)
    cancellation_reason: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    cancelled_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("identity", "users.id")), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class DeliveryEvent(Base):
    __tablename__ = "delivery_events"
    __table_args__ = _schema_args("transactions")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transport_request_id: Mapped[int] = mapped_column(
        ForeignKey(_fk("transactions", "transport_requests.id")), index=True
    )
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    location_note: Mapped[Optional[str]] = mapped_column(String(180), nullable=True)
    latitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    longitude: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    recorded_by_user_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("identity", "users.id")), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Inspection(Base):
    """Decisions 42, 43, 44: Delivery acceptance, partial acceptance, & value adjustment."""
    __tablename__ = "inspections"
    __table_args__ = _schema_args("transactions")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey(_fk("transactions", "transactions.id")), index=True)
    inspector_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    agreed_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    received_quantity: Mapped[float] = mapped_column(Float, nullable=False)
    outcome: Mapped[str] = mapped_column(String(40), nullable=False)
    quality_notes: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    photo_refs_json: Mapped[str] = mapped_column(Text, default="[]")
    proposed_adjusted_value: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    parties_approved: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# Schema: reputation
# ==============================================================================

class Dispute(Base):
    """Decision 4: Full dispute lifecycle freezing commission."""
    __tablename__ = "disputes"
    __table_args__ = _schema_args("reputation")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey(_fk("transactions", "transactions.id")), index=True)
    opened_by_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    reason: Mapped[str] = mapped_column(String(160), nullable=False)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    response_text: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    deadline_date: Mapped[Optional[str]] = mapped_column(String(20), nullable=True)
    status: Mapped[str] = mapped_column(String(40), default="Open", index=True)
    admin_decision: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    decided_by_admin_id: Mapped[Optional[int]] = mapped_column(ForeignKey(_fk("identity", "users.id")), nullable=True)
    reopen_count: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow)


class Evidence(Base):
    __tablename__ = "evidence"
    __table_args__ = _schema_args("reputation")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    dispute_id: Mapped[int] = mapped_column(ForeignKey(_fk("reputation", "disputes.id")), index=True)
    submitted_by_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    evidence_type: Mapped[str] = mapped_column(String(50), default="document")
    file_ref: Mapped[str] = mapped_column(String(255), nullable=False)
    caption: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class Review(Base):
    """Decision 22: Mutual 1–5 rating after Completed; one review per party per transaction."""
    __tablename__ = "reviews"
    __table_args__ = _schema_args(
        "reputation",
        UniqueConstraint("transaction_id", "reviewer_user_id", name="uq_review_tx_reviewer"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    transaction_id: Mapped[int] = mapped_column(ForeignKey(_fk("transactions", "transactions.id")), index=True)
    reviewer_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")))
    reviewee_user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    rating: Mapped[int] = mapped_column(Integer, nullable=False)  # 1..5
    quality_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    punctuality_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    communication_score: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    comment: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    is_reported: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# Schema: artificial_intelligence
# ==============================================================================

class AIModelVersion(Base):
    """Decision 49: Central AI model registry with versioning, metrics, rollback support."""
    __tablename__ = "ai_model_versions"
    __table_args__ = _schema_args("artificial_intelligence")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    model_name: Mapped[str] = mapped_column(String(100), nullable=False)
    task_type: Mapped[str] = mapped_column(String(60), nullable=False)  # matching / price_guidance / visual_quality
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    deployment_mode: Mapped[str] = mapped_column(String(40), default="hybrid_local")
    metrics_json: Mapped[str] = mapped_column(Text, default="{}")
    limitations_ar: Mapped[Text] = mapped_column(Text, default="")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    trained_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class DatasetVersion(Base):
    __tablename__ = "dataset_versions"
    __table_args__ = _schema_args("artificial_intelligence")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    version: Mapped[str] = mapped_column(String(40), nullable=False)
    source_summary: Mapped[str] = mapped_column(Text, nullable=False)
    record_count: Mapped[int] = mapped_column(Integer, default=0)
    consent_verified: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# Schema: communications
# ==============================================================================

class Notification(Base):
    __tablename__ = "notifications"
    __table_args__ = _schema_args("communications")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    event_type: Mapped[str] = mapped_column(String(60), nullable=False)
    title_ar: Mapped[str] = mapped_column(String(180), nullable=False)
    title_en: Mapped[str] = mapped_column(String(180), nullable=False)
    body_ar: Mapped[str] = mapped_column(Text, nullable=False)
    body_en: Mapped[str] = mapped_column(Text, nullable=False)
    channel: Mapped[str] = mapped_column(String(20), default="in_app")
    dedup_key: Mapped[Optional[str]] = mapped_column(String(160), nullable=True, index=True)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


# ==============================================================================
# Schema: system (governance, retention, audit, offline sync)
# ==============================================================================

class RetentionPolicy(Base):
    __tablename__ = "retention_policies"
    __table_args__ = _schema_args("system")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    data_domain: Mapped[str] = mapped_column(String(80), unique=True, nullable=False)
    classification: Mapped[str] = mapped_column(String(30), default="Confidential")
    retention_days: Mapped[int] = mapped_column(Integer, nullable=False)
    legal_basis: Mapped[str] = mapped_column(Text, nullable=False)
    disposal_method: Mapped[str] = mapped_column(String(80), default="secure_archive_then_shred")


class AuditLog(Base):
    __tablename__ = "audit_logs"
    __table_args__ = _schema_args("system")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    actor_user_id: Mapped[Optional[int]] = mapped_column(Integer, nullable=True, index=True)
    actor_role: Mapped[Optional[str]] = mapped_column(String(40), nullable=True)
    action: Mapped[str] = mapped_column(String(100), nullable=False, index=True)
    entity_type: Mapped[str] = mapped_column(String(80), nullable=False)
    entity_id: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    details_json: Mapped[str] = mapped_column(Text, default="{}")
    data_classification: Mapped[str] = mapped_column(String(30), default="Internal")
    ip_address: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)


class SyncOperation(Base):
    """Decisions 20 & 47: Idempotent offline sync queue log with conflict detection."""
    __tablename__ = "sync_operations"
    __table_args__ = _schema_args("system")

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey(_fk("identity", "users.id")), index=True)
    client_mutation_id: Mapped[str] = mapped_column(String(120), unique=True, index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(60), nullable=False)
    operation: Mapped[str] = mapped_column(String(30), nullable=False)
    status: Mapped[str] = mapped_column(String(30), nullable=False)  # applied/duplicate/conflict/rejected
    server_entity_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    conflict_details_json: Mapped[str] = mapped_column(Text, default="{}")
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
