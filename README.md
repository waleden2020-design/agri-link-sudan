# AGRI LINK SUDAN — أغري لينك السودان

> **الموقع الإلكتروني التفاعلي المباشر:** https://waleden2020-design.github.io/agri-link-sudan/  
> **الوثيقة الشاملة (PDF عربي):** https://waleden2020-design.github.io/agri-link-sudan/AGRI_LINK_SUDAN_Documentation_AR.pdf

منصة وساطة زراعية رقمية ذكية للسودان مبنية وفق خط الأساس المعتمد (**القرارات 1–65**) بنمط **Modular Monolith** وواجهة **PWA Offline-first / Mobile-first**.

## المكونات الرئيسية
- **الواجهة الخلفية (`backend/`):** Python **FastAPI** + **SQLAlchemy** (`PostgreSQL + PostGIS` للإنتاج، و`SQLite` جاهز للتشغيل المحلي الفوري).
- **الواجهة الأمامية (`frontend/`):** HTML5 / CSS3 / Vanilla JS PWA عربية افتراضياً (`RTL`) مع تبديل إنجليزي (`LTR`)، `Service Worker`، و`IndexedDB` مع قائمة مزامنة معلّقة (`Sync Queue`).
- **قاعدة البيانات (`backend/models/entities.py`):** تمثل المخططات الـ 12 والكيانات المنطقية (`identity`, `geography`, `agriculture`, `marketplace`, `negotiation`, `transactions`, `finance`, `reputation`, `artificial_intelligence`, `communications`, `analytics`, `system`).
- **التوثيق (`docs/`):**
  - `docs/AGRI_LINK_SUDAN_Documentation_AR.pdf` — نسخة PDF عربية سليمة العرض (`RTL` متصل) ومُعاد تنسيقها بالكامل.
  - `docs/AGRI_LINK_SUDAN_Documentation.html` — المصدر القابل للتعديل والطباعة.
  - `docs/AGRI_LINK_SUDAN_Documentation.md` — نسخة Markdown كاملة.

## التشغيل المحلي السريع
```bash
cd /home/antigravity/agri-link-sudan
pip install -r requirements.txt
uvicorn backend.main:app --reload --port 8000
```
- واجهة التطبيق (`PWA`): `http://localhost:8000/`
- توثيق الواجهات (`OpenAPI/Swagger`): `http://localhost:8000/docs`

## التشغيل باستخدام Docker (PostgreSQL + PostGIS)
```bash
docker compose up --build
```

## الحسابات التجريبية (كلمة المرور للجميع: `Password123!`)
| الدور | الهاتف | الولاية |
|---|---|---|
| الإدارة (`admin`) | `+249911000001` | الخرطوم |
| مزارع (`farmer`) | `+249911000002` | القضارف |
| مشتري (`buyer`) | `+249911000004` | النيل الأبيض |
| تاجر (`trader`) | `+249911000005` | القضارف |
| وسيط (`broker`) | `+249911000006` | سنار |

## الاختبارات الآلية
```bash
pytest -v backend/tests/test_platform.py
```
