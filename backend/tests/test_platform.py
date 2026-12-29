"""Comprehensive automated test suite verifying core business rules from Decisions 1–65."""
from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
sys.path.insert(0, str(ROOT))

# Use isolated temporary test DB
os.environ["DATABASE_URL"] = f"sqlite:///{ROOT / 'data' / 'test_agri_link.db'}"
os.environ["ALS_ENV"] = "development"

from fastapi.testclient import TestClient

from backend.core.database import Base, engine
from backend.main import app
from backend.seed import seed_all

# Fresh test database
db_file = ROOT / "data" / "test_agri_link.db"
if db_file.exists():
    db_file.unlink()
Base.metadata.create_all(bind=engine)
seed_all()

client = TestClient(app)


def _login(phone: str, password: str = "Password123!") -> str:
    r = client.post("/api/v1/identity/login", json={"phone": phone, "password": password})
    assert r.status_code == 200, r.text
    return r.json()["access_token"]


def test_health_and_commission_policy():
    r = client.get("/api/v1/health")
    assert r.status_code == 200
    data = r.json()
    assert data["architecture"] == "Modular Monolith"
    assert data["commission_policy"]["total_pct"] == 2.0
    assert data["commission_policy"]["seller_pct"] == 1.0
    assert data["commission_policy"]["buyer_pct"] == 1.0


def test_all_18_sudan_states_and_3_pilots():
    r = client.get("/api/v1/agriculture/states")
    assert r.status_code == 200
    data = r.json()
    assert data["total"] == 18
    pilots = {s["name_ar"] for s in data["states"] if s["is_pilot"]}
    assert pilots == {"القضارف", "سنار", "النيل الأبيض"}


def test_units_no_silent_conversion_and_matching_missing_data_rule():
    # Create listing using sack WITHOUT weight_per_unit_kg and WITHOUT moisture_pct
    farmer_tok = _login("+249911000002")
    lst = client.post(
        "/api/v1/marketplace/listings",
        headers={"Authorization": f"Bearer {farmer_tok}"},
        json={
            "crop_id": 1,
            "variety": "أبيض القضارف",
            "grade": "A",
            "quantity": 50,
            "unit": "sack",
            "asking_price": 300000,
            "state_name": "القضارف",
            "available_from": "2027-01-01",
        },
    )
    assert lst.status_code == 201
    item = lst.json()["item"]
    # Decision 17: No silent conversion when weight_per_unit_kg missing
    assert item["quantity_kg_equivalent"] is None
    assert item["price_per_kg_equivalent"] is None

    # Matching against request #1 (which requires max_moisture_pct=6.0)
    m = client.get("/api/v1/matching/request/1?limit=20")
    assert m.status_code == 200
    match_row = next(x for x in m.json()["matches"] if x["listing_id"] == item["id"])
    # Decision 13: missing moisture and missing unit weight must be explicitly flagged and not positive
    assert "listing.moisture_pct" in match_row["missing_fields"]
    assert "listing.weight_per_unit_kg" in match_row["missing_fields"]
    assert match_row["breakdown"]["price"]["raw"] == 0.0
    assert match_row["breakdown"]["quantity"]["raw"] == 0.0


def test_ai_price_guidance_and_visual_traits_disclaimer():
    pg = client.post(
        "/api/v1/ai/price-guidance",
        json={"crop_id": 1, "state_name": "القضارف", "grade": "A", "seller_price_per_ton": 3150000},
    )
    assert pg.status_code == 200
    data = pg.json()
    assert data["available"] is True
    assert data["advisory_only"] is True
    assert len(data["sources"]) >= 1
    assert data["latest_observation_date"]

    vi = client.post(
        "/api/v1/ai/visual-inspection",
        json={"crop_name": "السمسم", "image_filename": "sample.jpg"},
    )
    assert vi.status_code == 200
    assert "الرطوبة" in vi.json()["limitations_ar"]
    assert "السموم" in vi.json()["limitations_ar"]


def test_full_deal_lifecycle_partial_settlement_and_review_rules():
    farmer_tok = _login("+249911000002")
    buyer_tok = _login("+249911000004")
    broker_tok = _login("+249911000006")
    admin_tok = _login("+249911000001")

    # 1) Start conversation & submit offer
    conv = client.post(
        "/api/v1/negotiation/conversations",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={"listing_id": 1, "subject": "اختبار دورة صفقة كاملة"},
    )
    assert conv.status_code == 201
    conv_id = conv.json()["id"]

    off = client.post(
        f"/api/v1/negotiation/conversations/{conv_id}/offers",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={"quantity": 10, "unit": "ton", "unit_price": 3000000, "delivery_date": "2027-01-10"},
    )
    assert off.status_code == 201
    offer_id = off.json()["id"]

    # Buyer cannot self-accept
    self_acc = client.post(
        f"/api/v1/negotiation/offers/{offer_id}/accept",
        headers={"Authorization": f"Bearer {buyer_tok}"},
    )
    assert self_acc.status_code == 400

    # Seller accepts -> creates Agreement + Transaction (30M) + Commission (600K)
    acc = client.post(
        f"/api/v1/negotiation/offers/{offer_id}/accept",
        headers={"Authorization": f"Bearer {farmer_tok}"},
    )
    assert acc.status_code == 200
    tx_id = acc.json()["transaction_id"]
    assert acc.json()["agreed_total_value"] == 30_000_000
    assert acc.json()["commission_preview"]["total_2pct"] == 600_000

    # 2) Decision 46: Cannot close before inspection
    early = client.post(
        f"/api/v1/transactions/{tx_id}/confirm",
        headers={"Authorization": f"Bearer {buyer_tok}"},
    )
    assert early.status_code == 400

    # 3) Decision 5: Manual payment proof with idempotency
    pay1 = client.post(
        f"/api/v1/transactions/{tx_id}/payments/manual",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={"idempotency_key": "idem-pay-001", "amount": 24000000, "proof_reference": "BNK-998877"},
    )
    assert pay1.status_code == 201
    assert pay1.json()["status"] == "Submitted"  # Not Paid yet!
    pay_dup = client.post(
        f"/api/v1/transactions/{tx_id}/payments/manual",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={"idempotency_key": "idem-pay-001", "amount": 24000000, "proof_reference": "BNK-998877"},
    )
    assert pay_dup.json()["duplicate"] is True

    # 4) Decision 42–44: Partial acceptance adjusts value & recomputes 2% commission
    insp = client.post(
        f"/api/v1/logistics/transactions/{tx_id}/inspections",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={
            "agreed_quantity": 10,
            "received_quantity": 8,
            "outcome": "Partially Accepted",
            "quality_notes": "تم استلام 8 طن مطابقة",
            "parties_approved": True,
        },
    )
    assert insp.status_code == 201
    assert insp.json()["final_approved_value"] == 24_000_000
    assert insp.json()["commission_updated"] == 480_000  # 2% of 24M

    # 5) Review blocked before Completed (Decision 22)
    early_rev = client.post(
        "/api/v1/reputation/reviews",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={"transaction_id": tx_id, "rating": 5},
    )
    assert early_rev.status_code == 400

    # 6) Dual confirmation completes tx
    c1 = client.post(f"/api/v1/transactions/{tx_id}/confirm", headers={"Authorization": f"Bearer {buyer_tok}"})
    assert c1.json()["status"] == "Pending Confirmation"
    c2 = client.post(f"/api/v1/transactions/{tx_id}/confirm", headers={"Authorization": f"Bearer {farmer_tok}"})
    assert c2.json()["status"] == "Completed"
    assert c2.json()["commission"]["status"] == "Due"

    # 7) Mutual review succeeds once and rejects duplicate
    r1 = client.post(
        "/api/v1/reputation/reviews",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={"transaction_id": tx_id, "rating": 5, "comment": "ممتاز والتزام بالموعد"},
    )
    assert r1.status_code == 201
    r_dup = client.post(
        "/api/v1/reputation/reviews",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={"transaction_id": tx_id, "rating": 4},
    )
    assert r_dup.status_code == 409

    # 8) Decision 6: Dispute freezes commission & Broker CANNOT resolve disputes
    disp = client.post(
        "/api/v1/reputation/disputes",
        headers={"Authorization": f"Bearer {buyer_tok}"},
        json={"transaction_id": tx_id, "reason": "خلاف وزن", "description": "طلب مراجعة فرق الميزان"},
    )
    assert disp.status_code == 201
    assert disp.json()["commission_status"] == "Frozen"
    d_id = disp.json()["id"]

    broker_try = client.patch(
        f"/api/v1/reputation/disputes/{d_id}",
        headers={"Authorization": f"Bearer {broker_tok}"},
        json={"status": "Resolved", "admin_decision": "محاولة غير مصرح بها"},
    )
    assert broker_try.status_code == 403

    admin_ok = client.patch(
        f"/api/v1/reputation/disputes/{d_id}",
        headers={"Authorization": f"Bearer {admin_tok}"},
        json={"status": "Resolved", "admin_decision": "حسم إداري موثق بعد مراجعة الأدلة"},
    )
    assert admin_ok.status_code == 200


def test_offline_sync_idempotency_and_server_authority():
    farmer_tok = _login("+249911000002")
    batch = {
        "operations": [
            {
                "client_mutation_id": "offline-test-1",
                "entity_type": "listing",
                "payload": {"crop_id": 2, "quantity": 12, "unit": "ton", "asking_price": 900000, "state_name": "سنار"},
            },
            {
                "client_mutation_id": "offline-forbidden-pay",
                "entity_type": "payment",
                "payload": {"status": "Paid"},
            },
        ]
    }
    res1 = client.post("/api/v1/sync/batch", headers={"Authorization": f"Bearer {farmer_tok}"}, json=batch)
    assert res1.status_code == 200
    assert res1.json()["results"][0]["status"] == "applied"
    assert res1.json()["results"][1]["status"] == "rejected"  # server-authoritative rule!

    # Replay same mutation -> duplicate
    res2 = client.post("/api/v1/sync/batch", headers={"Authorization": f"Bearer {farmer_tok}"}, json=batch)
    assert res2.json()["results"][0]["status"] == "duplicate"
