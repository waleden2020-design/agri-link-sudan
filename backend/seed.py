"""Database seeder with all 18 Sudan states, 3 pilot states, 3 pilot crops & realistic demo data."""
from __future__ import annotations

import json

from sqlalchemy.orm import Session

from backend.core.database import Base, SessionLocal, engine
from backend.core.security import hash_password
from backend.models.entities import (
    AIModelVersion,
    Agreement,
    Commission,
    Conversation,
    Crop,
    CropSpecification,
    DatasetVersion,
    Farm,
    Listing,
    Locality,
    Message,
    Notification,
    Offer,
    Organization,
    PriceObservation,
    PurchaseRequest,
    RetentionPolicy,
    State,
    Transaction,
    TransportProvider,
    TransportRequest,
    User,
    Vehicle,
)

SUDAN_STATES = [
    ("GD", "القضارف", "Al Gedaref", 14.0349, 35.3834, "الشرق", True),
    ("SN", "سنار", "Sennar", 13.5691, 33.5672, "الوسط", True),
    ("WN", "النيل الأبيض", "White Nile", 13.1667, 32.6667, "الوسط", True),
    ("KH", "الخرطوم", "Khartoum", 15.5007, 32.5599, "الوسط", False),
    ("GZ", "الجزيرة", "Al Jazirah", 14.4000, 33.5167, "الوسط", False),
    ("RS", "البحر الأحمر", "Red Sea", 19.6158, 37.2164, "الشرق", False),
    ("KS", "كسلا", "Kassala", 15.4500, 36.4000, "الشرق", False),
    ("NR", "نهر النيل", "River Nile", 17.6889, 33.9616, "الشمال", False),
    ("NO", "الشمالية", "Northern", 19.1698, 30.4749, "الشمال", False),
    ("BN", "النيل الأزرق", "Blue Nile", 11.7667, 34.3500, "الجنوب الشرقي", False),
    ("NK", "شمال كردفان", "North Kordofan", 13.1833, 30.2167, "كردفان", False),
    ("SK", "جنوب كردفان", "South Kordofan", 11.0167, 29.7167, "كردفان", False),
    ("WK", "غرب كردفان", "West Kordofan", 11.7167, 28.3500, "كردفان", False),
    ("ND", "شمال دارفور", "North Darfur", 13.6279, 25.3494, "دارفور", False),
    ("SD", "جنوب دارفور", "South Darfur", 12.0500, 24.8833, "دارفور", False),
    ("WD", "غرب دارفور", "West Darfur", 13.4500, 22.4500, "دارفور", False),
    ("CD", "وسط دارفور", "Central Darfur", 12.9000, 23.4833, "دارفور", False),
    ("ED", "شرق دارفور", "East Darfur", 11.4667, 26.1333, "دارفور", False),
]

LOCALITIES = {
    "القضارف": [("بلدية القضارف", "Gedaref City"), ("الفاو", "Al Fao"), ("القلابات الشرقية", "Eastern Galabat"), ("قلع النحل", "Gala Al-Nahal")],
    "سنار": [("سنجة", "Singa"), ("سنار", "Sennar"), ("السوكي", "Al Suki"), ("الدندر", "Al Dinder")],
    "النيل الأبيض": [("كوستي", "Kosti"), ("ربك", "Rabak"), ("تندلتي", "Tendelti"), ("الدويم", "Ed Dueim")],
    "الجزيرة": [("ود مدني", "Wad Madani"), ("المناقل", "Al Managil")],
    "الخرطوم": [("بحري", "Khartoum North"), ("أم درمان", "Omdurman")],
}


def seed_all(db: Session | None = None) -> None:
    Base.metadata.create_all(bind=engine)
    own_session = db is None
    if own_session:
        db = SessionLocal()
    try:
        if db.query(State).count() > 0:
            return

        # 1) All 18 Sudan States (Decisions 18 & 19)
        state_objs = {}
        for code, ar, en, lat, lon, reg, is_pilot in SUDAN_STATES:
            st = State(code=code, name_ar=ar, name_en=en, latitude=lat, longitude=lon, region_ar=reg, is_pilot=is_pilot)
            db.add(st)
            db.flush()
            state_objs[ar] = st
            for loc_ar, loc_en in LOCALITIES.get(ar, []):
                db.add(Locality(state_id=st.id, name_ar=loc_ar, name_en=loc_en, latitude=lat, longitude=lon))

        # 2) Initial Pilot Crops (Section 3)
        sesame = Crop(code="sesame", name_ar="السمسم", name_en="Sesame", category_ar="محاصيل زيتية", is_pilot_crop=True, default_unit="ton")
        sorghum = Crop(code="sorghum", name_ar="الذرة الرفيعة", name_en="Sorghum", category_ar="حبوب غذائية", is_pilot_crop=True, default_unit="ton")
        peanut = Crop(code="peanut", name_ar="الفول السوداني", name_en="Peanut / Groundnut", category_ar="محاصيل زيتية", is_pilot_crop=True, default_unit="ton")
        db.add_all([sesame, sorghum, peanut])
        db.flush()

        db.add_all([
            CropSpecification(crop_id=sesame.id, variety_ar="أبيض القضارف", variety_en="Gedaref White", grade="A", typical_moisture_pct=5.5, typical_purity_pct=98.5, color_ar="أبيض كريمي"),
            CropSpecification(crop_id=sesame.id, variety_ar="أحمر مخلوط", variety_en="Mixed Red", grade="B", typical_moisture_pct=6.5, typical_purity_pct=96.0, color_ar="بني فاتح"),
            CropSpecification(crop_id=sorghum.id, variety_ar="فتريتة", variety_en="Feterita", grade="A", typical_moisture_pct=11.0, typical_purity_pct=97.0, color_ar="أبيض رمادي"),
            CropSpecification(crop_id=sorghum.id, variety_ar="ود أحمد", variety_en="Wad Ahmed", grade="A", typical_moisture_pct=10.5, typical_purity_pct=98.0, color_ar="أبيض ناصع"),
            CropSpecification(crop_id=peanut.id, variety_ar="سودري (مقشر)", variety_en="Sodari Shelled", grade="A", typical_moisture_pct=7.0, typical_purity_pct=97.5, color_ar="وردي فاتح"),
            CropSpecification(crop_id=peanut.id, variety_ar="أشرفورد (بقشره)", variety_en="Ashford In-shell", grade="B", typical_moisture_pct=8.0, typical_purity_pct=95.0, color_ar="بيج"),
        ])

        # 3) Organizations
        coop_gd = Organization(name_ar="تعاونية منتجي القضارف الزراعية", name_en="Gedaref Producers Cooperative", org_type="cooperative", state_name="القضارف", registration_number="GD-COOP-2026-01", verification_status="Verified")
        db.add(coop_gd)
        db.flush()

        # 4) Users across all 6 core roles + Transport Provider (demo password: Password123!)
        pw = hash_password("Password123!")
        admin = User(full_name="إدارة أغري لينك السودان", phone="+249911000001", email="admin@agrilinksudan.sd", password_hash=pw, role="admin", state_name="الخرطوم", verification_status="Verified", phone_verified=True)
        farmer1 = User(full_name="أحمد محمد دفع الله", phone="+249911000002", password_hash=pw, role="farmer", organization_id=coop_gd.id, state_name="القضارف", locality_name="الفاو", verification_status="Verified", phone_verified=True)
        farmer2 = User(full_name="عثمان إبراهيم الحسن", phone="+249911000003", password_hash=pw, role="farmer", state_name="سنار", locality_name="سنجة", verification_status="Phone Verified", phone_verified=True)
        buyer1 = User(full_name="شركة النيل للمحاصيل والتصدير", phone="+249911000004", password_hash=pw, role="buyer", state_name="النيل الأبيض", locality_name="كوستي", verification_status="Verified", phone_verified=True)
        trader1 = User(full_name="تاجر: الطيب عبد الرحمن", phone="+249911000005", password_hash=pw, role="trader", state_name="القضارف", locality_name="بلدية القضارف", verification_status="Verified", phone_verified=True)
        broker1 = User(full_name="وسيط: ياسر محمود علي", phone="+249911000006", password_hash=pw, role="broker", state_name="سنار", locality_name="سنار", verification_status="Verified", phone_verified=True)
        org_mgr = User(full_name="مشرف تعاونية القضارف", phone="+249911000007", password_hash=pw, role="agricultural_organization", organization_id=coop_gd.id, state_name="القضارف", verification_status="Verified", phone_verified=True)
        trans_user = User(full_name="شركة الشروق للنقليات", phone="+249911000008", password_hash=pw, role="transport_provider", state_name="القضارف", verification_status="Verified", phone_verified=True)
        db.add_all([admin, farmer1, farmer2, buyer1, trader1, broker1, org_mgr, trans_user])
        db.flush()

        # 5) Farms
        farm1 = Farm(owner_user_id=farmer1.id, organization_id=coop_gd.id, name="مشروع الفاو الزراعي — القطاع 4", state_name="القضارف", locality_name="الفاو", area_feddan=450, latitude=14.08, longitude=35.22, location_consent=True)
        farm2 = Farm(owner_user_id=farmer2.id, name="مزرعة الدندر للمحاصيل المطرية", state_name="سنار", locality_name="الدندر", area_feddan=280, latitude=13.52, longitude=33.71, location_consent=True)
        db.add_all([farm1, farm2])
        db.flush()

        # 6) Listings
        l1 = Listing(seller_user_id=farmer1.id, organization_id=coop_gd.id, farm_id=farm1.id, crop_id=sesame.id, variety="أبيض القضارف", grade="A", purity_pct=98.5, moisture_pct=5.4, moisture_source="lab_tested", color="أبيض كريمي", quantity=40, unit="ton", asking_price=3_150_000, state_name="القضارف", locality_name="الفاو", latitude=14.08, longitude=35.22, available_from="2026-12-30", description="سمسم أبيض نقي محصول موسم 2026 — مفحوص ومعبأ في جوالات خيش قياسية.")
        l2 = Listing(seller_user_id=trader1.id, crop_id=sesame.id, variety="أحمر مخلوط", grade="B", purity_pct=96.0, moisture_pct=None, moisture_source="untested", color="بني فاتح", quantity=25, unit="ton", asking_price=2_850_000, state_name="القضارف", locality_name="بلدية القضارف", latitude=14.03, longitude=35.38, available_from="2027-01-05", description="سمسم أحمر مخلوط جاهز للتحميل من مخازن سوق القضارف.")
        l3 = Listing(seller_user_id=farmer2.id, farm_id=farm2.id, crop_id=sorghum.id, variety="فتريتة", grade="A", purity_pct=97.2, moisture_pct=10.8, moisture_source="manual", color="أبيض رمادي", quantity=120, unit="ton", asking_price=920_000, state_name="سنار", locality_name="سنجة", latitude=13.57, longitude=33.57, available_from="2026-12-31", description="ذرة فتريتة عالية الجودة — خالية من الشوائب الظاهرية.")
        l4 = Listing(seller_user_id=trader1.id, crop_id=peanut.id, variety="سودري (مقشر)", grade="A", purity_pct=97.8, moisture_pct=6.9, moisture_source="lab_tested", color="وردي فاتح", quantity=30, unit="ton", asking_price=2_400_000, state_name="النيل الأبيض", locality_name="كوستي", latitude=13.17, longitude=32.67, available_from="2027-01-02", description="فول سوداني مقشر درجة أولى مناسب للمصانع والتصدير.")
        l5 = Listing(seller_user_id=farmer2.id, crop_id=sorghum.id, variety="ود أحمد", grade="A", purity_pct=98.0, moisture_pct=10.2, moisture_source="manual", color="أبيض ناصع", quantity=80, unit="sack", weight_per_unit_kg=100, asking_price=96_000, state_name="سنار", locality_name="الدندر", latitude=13.45, longitude=33.80, available_from="2027-01-10", description="معبأ في جوالات وزن 100 كجم للجوال الواحد.")
        db.add_all([l1, l2, l3, l4, l5])
        db.flush()

        # 7) Purchase Requests
        r1 = PurchaseRequest(buyer_user_id=buyer1.id, crop_id=sesame.id, preferred_variety="أبيض", min_grade="A", max_moisture_pct=6.0, quantity=30, unit="ton", target_price=3_200_000, state_name="القضارف", locality_name="الفاو", needed_by="2027-01-10", notes="مطلوب للتصدير — يشترط شهادة فحص رطوبة.")
        r2 = PurchaseRequest(buyer_user_id=buyer1.id, crop_id=sorghum.id, preferred_variety="فتريتة", min_grade="A", max_moisture_pct=12.0, quantity=100, unit="ton", target_price=940_000, state_name="النيل الأبيض", locality_name="ربك", needed_by="2027-01-20", notes="توريد لمطاحن كوستي وربك.")
        r3 = PurchaseRequest(buyer_user_id=trader1.id, crop_id=peanut.id, min_grade="A", max_moisture_pct=7.5, quantity=20, unit="ton", target_price=2_450_000, state_name="النيل الأبيض", locality_name="كوستي", needed_by="2027-01-15", notes="استلام من مخزن كوستي.")
        db.add_all([r1, r2, r3])
        db.flush()

        # 8) Historical Price Observations (explicit source & date — Decision 11)
        obs_data = [
            (sesame.id, "القضارف", "بورصة القضارف", "A", 3_100_000, "2026-12-20", "سجل رصد ميداني (تجريبي)", "field_survey"),
            (sesame.id, "القضارف", "بورصة القضارف", "A", 3_180_000, "2026-12-24", "سجل رصد ميداني (تجريبي)", "field_survey"),
            (sesame.id, "القضارف", "سوق الفاو", "A", 3_050_000, "2026-12-26", "تعاونية منتجي القضارف", "manual"),
            (sesame.id, "القضارف", "بورصة القضارف", "B", 2_820_000, "2026-12-22", "سجل رصد ميداني (تجريبي)", "field_survey"),
            (sesame.id, "سنار", "سوق سنجة", "A", 3_020_000, "2026-12-21", "رصد تجاري (تجريبي)", "field_survey"),
            (sorghum.id, "سنار", "سوق سنار", "A", 910_000, "2026-12-19", "رصد ميداني (تجريبي)", "field_survey"),
            (sorghum.id, "سنار", "سوق سنجة", "A", 935_000, "2026-12-25", "رصد ميداني (تجريبي)", "field_survey"),
            (sorghum.id, "القضارف", "بورصة القضارف", "A", 895_000, "2026-12-23", "رصد ميداني (تجريبي)", "field_survey"),
            (peanut.id, "النيل الأبيض", "سوق كوستي", "A", 2_380_000, "2026-12-20", "رصد سوق كوستي (تجريبي)", "field_survey"),
            (peanut.id, "النيل الأبيض", "سوق ربك", "A", 2_420_000, "2026-12-26", "رصد سوق ربك (تجريبي)", "field_survey"),
            (peanut.id, "سنار", "سوق الدندر", "B", 2_210_000, "2026-12-22", "رصد ميداني (تجريبي)", "field_survey"),
        ]
        for row in obs_data:
            db.add(PriceObservation(crop_id=row[0], state_name=row[1], market_name=row[2], grade=row[3], price_per_ton_sdg=row[4], observed_date=row[5], source_name=row[6], source_type=row[7]))

        # 9) Transport Providers & Vehicles
        tp1 = TransportProvider(user_id=trans_user.id, company_name="شركة الشروق للنقليات الزراعية", phone="+249912345601", license_ref="TR-GD-2026-88", coverage_states="القضارف، سنار، النيل الأبيض، الخرطوم", base_rate_per_km_ton=420.0, approval_status="Approved")
        tp2 = TransportProvider(company_name="مؤسسة الرهد للشحن البري", phone="+249912345602", license_ref="TR-SN-2026-14", coverage_states="سنار، النيل الأبيض، الجزيرة", base_rate_per_km_ton=460.0, approval_status="Approved")
        db.add_all([tp1, tp2])
        db.flush()
        db.add_all([
            Vehicle(provider_id=tp1.id, plate_number="ق ض 4581", vehicle_type="شاحنة 25 طن", capacity_tons=25.0),
            Vehicle(provider_id=tp1.id, plate_number="ق ض 9012", vehicle_type="مقطورة 40 طن", capacity_tons=40.0),
            Vehicle(provider_id=tp2.id, plate_number="س ن 2219", vehicle_type="شاحنة 20 طن", capacity_tons=20.0),
        ])

        # 10) Sample Conversation -> Accepted Offer -> Agreement -> Transaction -> Commission -> Transport
        conv = Conversation(listing_id=l1.id, request_id=r1.id, seller_user_id=farmer1.id, buyer_user_id=buyer1.id, broker_user_id=broker1.id, subject="صفقة سمسم أبيض — 20 طن (الفاو إلى كوستي)", status="Agreed")
        db.add(conv)
        db.flush()
        db.add_all([
            Message(conversation_id=conv.id, sender_user_id=buyer1.id, body="السلام عليكم، هل تتوفر 20 طن سمسم أبيض نقي مع شهادة رطوبة؟"),
            Message(conversation_id=conv.id, sender_user_id=farmer1.id, body="وعليكم السلام، نعم متوفرة وجاهزة للتحميل من الفاو بنسبة رطوبة 5.4%."),
        ])
        offer = Offer(conversation_id=conv.id, sender_user_id=buyer1.id, quantity=20, unit="ton", unit_price=3_120_000, delivery_date="2027-01-05", delivery_location="كوستي — مستودع النيل", terms_notes="التحقق من الرطوبة عند الاستلام", status="Accepted")
        db.add(offer)
        db.flush()
        agr = Agreement(conversation_id=conv.id, accepted_offer_id=offer.id, seller_user_id=farmer1.id, buyer_user_id=buyer1.id, crop_id=sesame.id, agreed_quantity=20, unit="ton", agreed_unit_price=3_120_000, agreed_total_value=62_400_000, delivery_date="2027-01-05", delivery_location="كوستي — مستودع النيل")
        db.add(agr)
        db.flush()
        tx = Transaction(agreement_id=agr.id, seller_user_id=farmer1.id, buyer_user_id=buyer1.id, broker_user_id=broker1.id, original_value=62_400_000, final_approved_value=62_400_000, status="In Logistics")
        db.add(tx)
        db.flush()
        db.add(Commission(transaction_id=tx.id, base_value=62_400_000, seller_rate=0.01, buyer_rate=0.01, seller_amount=624_000, buyer_amount=624_000, total_amount=1_248_000, status="Accrued"))
        db.add(TransportRequest(transaction_id=tx.id, provider_id=tp1.id, origin_location="القضارف — الفاو", destination_location="النيل الأبيض — كوستي", distance_km=340, quantity_tons=20, estimated_cost_sdg=2_856_000, status="Approved"))

        # 11) AI Model Registry & Dataset Registry (Decision 49)
        db.add_all([
            AIModelVersion(model_name="ExplainableRuleMatcher", task_type="matching", version="1.0.0", deployment_mode="hybrid_local", metrics_json=json.dumps({"weights": {"crop_specs": 0.35, "price": 0.25, "quantity": 0.20, "location": 0.10, "date": 0.10}, "status": "experimental_baseline"}), limitations_ar="أوزان تجريبية أولية تحتاج تقييم Precision@K وRecall@K وNDCG بعد توفر بيانات ميدانية."),
            AIModelVersion(model_name="PriceEstimatorStatistical", task_type="price_guidance", version="1.0.0", deployment_mode="hybrid_local", metrics_json=json.dumps({"method": "median_iqr_by_state_crop_grade", "requires_min_samples": 1, "note": "MAE/RMSE/R2 pending field dataset"}), limitations_ar="إرشادي فقط — يعتمد على مشاهدات موثقة ومعلنة المصدر والتاريخ ولا يضمن الأسعار."),
            AIModelVersion(model_name="VisibleTraitsClassifier", task_type="visual_quality", version="0.1.0-stub", deployment_mode="cloud_deferred", metrics_json=json.dumps({"status": "not_trained_yet"}), limitations_ar="يقتصر على الصفات الظاهرية فقط؛ لا يثبت الرطوبة أو السموم أو الجودة المخبرية (القرار 12)."),
        ])
        db.add(DatasetVersion(name="Sudan Pilot Price Observations (Demo Seed)", version="0.1-demo", source_summary="بيانات تجريبية غير حقيقية لتمثيل البنية — يلزم التحقق الميداني قبل التشغيل التجاري.", record_count=len(obs_data), consent_verified=True))

        # 12) Data Retention Policies (Decision 53)
        db.add_all([
            RetentionPolicy(data_domain="transactions_and_agreements", classification="Confidential", retention_days=2555, legal_basis="التزامات تعاقدية وتدقيق مالي (7 سنوات — يُراجع قانونياً في السودان)"),
            RetentionPolicy(data_domain="identity_verification_docs", classification="Restricted", retention_days=365, legal_basis="توثيق الهوية والتحقق من الحساب ثم الأرشفة أو الإتلاف الآمن"),
            RetentionPolicy(data_domain="dispute_evidence", classification="Confidential", retention_days=1825, legal_basis="حفظ أدلة النزاعات والمراجعة والتدقيق (5 سنوات)"),
            RetentionPolicy(data_domain="audit_logs", classification="Internal", retention_days=1095, legal_basis="الأمن السيبراني وتتبع الصلاحيات (3 سنوات)"),
            RetentionPolicy(data_domain="offline_sync_metadata", classification="Internal", retention_days=180, legal_basis="منع التكرار ومعالجة التعارضات (6 أشهر)"),
        ])

        # 13) Welcome notification
        db.add(Notification(user_id=farmer1.id, event_type="system", title_ar="مرحباً بك في أغري لينك السودان", title_en="Welcome to Agri Link Sudan", body_ar="تم تفعيل حسابك الموثق. يمكنك الآن نشر عروض المحاصيل ومراجعة الصفقات.", body_en="Your verified account is active. You can now publish listings and track deals.", dedup_key="welcome-f1"))

        db.commit()
    finally:
        if own_session:
            db.close()


if __name__ == "__main__":
    seed_all()
    print("Seed completed successfully.")
