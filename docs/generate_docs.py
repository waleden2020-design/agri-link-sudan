"""Generate reformatted, properly shaped Arabic RTL documentation (HTML, PDF via headless Chrome, and Markdown).

Reproduces every single section (1–24) and every approved decision (1–65) from
AGRI_LINK_SUDAN_Full_Project_Documentation with proper Arabic RTL shaping and bidi isolation.
"""
from __future__ import annotations

import subprocess
from pathlib import Path

DOCS_DIR = Path(__file__).resolve().parent
HTML_PATH = DOCS_DIR / "AGRI_LINK_SUDAN_Documentation.html"
PDF_PATH = DOCS_DIR / "AGRI_LINK_SUDAN_Documentation_AR.pdf"
MD_PATH = DOCS_DIR / "AGRI_LINK_SUDAN_Documentation.md"


DECISIONS = [
    (1, "نموذج الوساطة الرقمية", "المنصة وسيط يربط البائع والمشتري ولا تشتري المحاصيل أو تمتلكها أو تخزنها أو تنقلها مادياً؛ وتستحق العمولة بعد اكتمال الصفقة.", "الأساس التجاري"),
    (2, "العمولة", "2% إجمالاً من قيمة الصفقة المكتملة (1% البائع + 1% المشتري)؛ لا عمولة على الملغاة أو غير المكتملة؛ تُعلَّق أثناء النزاع؛ قابلة للضبط الإداري لاحقاً.", "المالية والعمولات"),
    (3, "إتمام الصفقة", "تأكيد الطرفين يجعل الصفقة Completed، واعتراض أي طرف يحوّلها إلى Disputed.", "المالية والعمولات"),
    (4, "النزاعات", "تتضمن السبب والوصف والرد والأدلة والمهلة والمراجعة والقرار الموثق والتدقيق وإعادة الفتح بدليل جديد. الحالات: Open، Evidence Requested، Under Review، Resolved، Reopened، Closed.", "النزاعات والسمعة"),
    (5, "المدفوعات", "دعم إثبات التحويل اليدوي بمراجعة إدارية وبوابة دفع إلكترونية تتحقق خادمياً عبر callbacks. الصورة وحدها ليست تأكيداً. لا تخزن بيانات البطاقات. تطبق Idempotency. الحالات: Pending، Submitted، Under Review، Paid، Rejected، Failed، Refunded.", "المالية والعمولات"),
    (6, "الأدوار", "Farmer، Trader، Buyer، Broker، Admin، Agricultural Organization. المنظمة تدير عدة مزارع وأعضاء؛ والوسيط لا يحسم النزاعات.", "الأدوار والهوية"),
    (7, "التحقق من الهوية", "التحقق برقم الهاتف (OTP) ووثيقة هوية بمراجعة إدارية مع حماية المستندات. الحالات: Unverified، Phone Verified، Pending Review، Verified، Rejected.", "الأدوار والهوية"),
    (8, "اللغة والاتجاه", "العربية افتراضية والإنجليزية اختيارية، مع دعم RTL/LTR والتبديل الفوري وi18n.", "الواجهات وتجربة المستخدم"),
    (9, "هوية الواجهات", "Enterprise Professional وMobile-first بألوان الأخضر الداكن والأبيض والرمادي ولوحات مخصصة حسب الدور.", "الواجهات وتجربة المستخدم"),
    (10, "واجهة السوق", "بطاقات للمستخدمين وجداول للتجار والمنظمات، مع البحث والتصفية والترتيب والمقارنة والتصدير.", "الواجهات وتجربة المستخدم"),
    (11, "التسعير الذكي", "الجمع بين سعر البائع وتحليل AI إرشادي مبني على بيانات تاريخية موثقة، مع إظهار المصدر وتاريخ التحديث، ودون ضمان أو اختلاق أسعار.", "الذكاء الاصطناعي والسوق"),
    (12, "جودة المحصول", "مواصفات يدوية مع تحليل صور يقتصر على الصفات الظاهرية فقط، وإظهار درجة الثقة والتفسير. لا تثبت الصور الرطوبة أو السموم أو الجودة المخبرية.", "الذكاء الاصطناعي والسوق"),
    (13, "المطابقة الذكية", "الأوزان الأولية: 35% مواصفات ومحصول، 25% سعر، 20% كمية، 10% موقع، 10% موعد تسليم. أوزان تجريبية وتُمنع معاملة البيانات الناقصة كمطابقة إيجابية.", "الذكاء الاصطناعي والسوق"),
    (14, "التفاوض", "محادثات وعروض مضادة وتعديل السعر والكمية والقبول والرفض وحفظ السجل. القبول ينشئ اتفاقية وأي تعديل لاحق يتطلب موافقة موثقة.", "الصفقات والتفاوض"),
    (15, "الإشعارات", "داخل المنصة وPush وبريد إلكتروني وSMS عند توفر مزود؛ مع تفضيلات المستخدم ومزامنة ومنع التكرار.", "التكاملات والاتصالات"),
    (16, "نظم المعلومات الجغرافية (GIS)", "موقع يدوي أو إحداثيات، خرائط ومناطق إنتاج ومسافة تقريبية، وتصفية بالولاية والمحلية. التقنيات: OSM وLeaflet وPostGIS. موافقة المستخدم على تحديد الموقع وخرائط Offline مؤقتاً.", "الخرائط والوحدات"),
    (17, "وحدات القياس", "دعم kg وton وجوال وكيس بأوزان قابلة للضبط، والتحويل فقط عند تعريف الوزن مع حفظ الوحدة والسعر الأصليين.", "الخرائط والوحدات"),
    (18, "التوسع الجغرافي", "قاعدة البيانات تدعم جميع ولايات السودان (18 ولاية) منذ البداية مع التفعيل التدريجي.", "النطاق الجغرافي"),
    (19, "الولايات التجريبية", "القضارف وسنار والنيل الأبيض؛ وتحتاج جدوى الميدان وتوفر الشركاء والبيانات إلى تحقق ميداني لم يتم بعد.", "النطاق الجغرافي"),
    (20, "المزامنة", "طابور محلي ومعرفات فريدة ومزامنة تلقائية وIdempotency وكشف التعارضات وحلها وإعادة المحاولة وسجل التغييرات دون إسقاط صامت.", "Offline-first"),
    (21, "الوضع المتقدم Offline", "تصفح العروض والطلبات والرسائل وبيانات المزارع والمسودات والتقارير وAI محدود وخرائط محلية؛ بينما تبقى المدفوعات النهائية والعمولات والنزاعات والاتفاقيات خادمية.", "Offline-first"),
    (22, "السمعة والتقييم", "تقييم متبادل (1–5) بعد اكتمال الصفقة فقط، مع تعليق ومعايير ومؤشر موثوقية وتاريخ وإبلاغ واستئناف ومراجعة ومنع التكرار.", "النزاعات والسمعة"),
    (23, "جمع البيانات للذكاء الاصطناعي", "بيانات ميدانية ويدوية ورسمية وصور مرخصة مع المصدر والتاريخ والموافقة والتنظيف وإزالة التكرار والإصدارات وتقسيم Train/Validation/Test.", "الذكاء الاصطناعي والسوق"),
    (24, "تقييم نماذج AI", "المطابقة: Precision@K وRecall@K وNDCG وMRR. الأسعار: MAE وRMSE وR² عند كفاية البيانات. الصور: Precision/Recall/F1/Confusion Matrix. يُمنع أي ادعاء غير مثبت.", "الذكاء الاصطناعي والسوق"),
    (25, "الأمن السيبراني", "HTTPS وRBAC والتشفير وحماية API وتحديد المعدل والتدقيق وأمن الجلسات والأجهزة وMFA والمراقبة واختبارات الاختراق المصرح بها والاستجابة للحوادث وأمن Offline.", "الأمن والمعمارية"),
    (26, "التحليلات وBI", "لوحات حسب الدور وKPIs وأداء AI ومقارنة الولايات والتقارير وتصدير PDF/Excel مع إظهار آخر مزامنة للتقرير في وضع Offline.", "التحليلات والتشغيل"),
    (27, "المكدس التقني", "HTML/CSS/JS وPWA وFastAPI وPostgreSQL/PostGIS وSQLAlchemy وScikit-learn وPyTorch وOpenCV وREST وOSM/Leaflet وDocker.", "الأمن والمعمارية"),
    (28, "الاستضافة والبيئات", "سحابة مركزية ونشر هجين وPWA Offline ومزامنة وخوادم محلية مستقبلية للمنظمات. البيئات: Development / Staging / Production.", "الأمن والمعمارية"),
    (29, "النسخ الاحتياطي والتعافي", "نسخ يومي وPITR وWAL وتخزين منفصل مشفر ومراقبة واختبار استعادة وتحديد RTO/RPO قبل الإنتاج.", "الأمن والمعمارية"),
    (30, "نمط الواجهة الخلفية", "Modular Monolith بوحدات مستقلة منطقياً مع قابلية الفصل إلى Microservices مستقبلاً عند وجود مبرر.", "الأمن والمعمارية"),
    (31, "قاعدة البيانات", "PostgreSQL واحدة مع PostGIS ومتعددة المخططات (12 مخططاً: identity، agriculture، marketplace، negotiation، transactions، finance، reputation، geography، artificial_intelligence، communications، analytics، system).", "الأمن والمعمارية"),
    (32, "إدارة الصلاحيات", "تطبيق RBAC + ABAC حسب المستخدم والفعل والبيانات والمنظمة مع مبدأ أقل صلاحية والتدقيق المستمر.", "الأدوار والهوية"),
    (33, "المصادقة", "هاتف وكلمة مرور وOTP وMFA وتحقق إضافي للعمليات الحساسة؛ وإدارة الجلسات والأجهزة وتحديد المحاولات واستعادة كلمة المرور.", "الأدوار والهوية"),
    (34, "إدارة الملفات", "Hybrid File Storage: تخزين سحابي مركزي مع Cache محلي للصور والمحاضر والهوية والأدلة والإثباتات والتقارير مع فصل عام/خاص وتدقيق الوصول.", "الأمن والمعمارية"),
    (35, "واجهة API", "REST /api/v1/ وJSON وOpenAPI/Swagger واستجابات موحدة وPagination/Filtering/Sorting وحماية ومراقبة وIdempotency.", "الأمن والمعمارية"),
    (36, "بوابات الدفع", "دعم بوابات متعددة مع اختيار المتاح فعلياً في السودان وبديل يدوي وcallback خادمي وIdempotency دون تخزين بيانات البطاقات.", "المالية والعمولات"),
    (37, "إدارة مزودي الدفع", "واجهة مستقلة عن المزود مع تقييم API والتوفر واختبارات الدفع وcallback وrefund وsettlement وحماية الأسرار والمراقبة والبديل اليدوي.", "المالية والعمولات"),
    (38, "إدارة اللوجستيات", "تنسيق ناقلين مستقلين دون امتلاك أسطول أو تنفيذ النقل فعلياً، مع فصل تكلفة النقل عن قيمة المحصول وعدم ضمان الخدمة.", "النقل والتسليم"),
    (39, "تسجيل مزودي النقل", "مراجعة المستندات والمركبات. الحالات: Pending Review، Under Review، Approved، Rejected، Suspended، Revoked.", "النقل والتسليم"),
    (40, "تسعير النقل", "سعر أساس من المزود وتقدير حسب المسافة/الكمية/المركبة مع تعديل وموافقة الطرفين؛ التقدير غير ملزم مع حفظ التفاصيل التاريخية.", "النقل والتسليم"),
    (41, "تتبع التسليم", "تحديث يدوي وGPS اختياري بموافقة المستخدم؛ وإثبات التسليم بصورة أو OTP وتأكيد المشتري وسجل زمني. وصول المركبة وحده لا يثبت التسليم.", "النقل والتسليم"),
    (42, "قبول التسليم والفحص", "تسجيل الكمية المستلمة ومقارنتها مع المتفق عليه وملاحظات الجودة والصور والقبول أو الاعتراض؛ الصور ليست فحصاً مخبرياً.", "النقل والتسليم"),
    (43, "الاختلافات والقبول الجزئي", "قبول جزئي وتوثيق النقص/الجودة والتفاوض وتعديل السعر بموافقة الطرفين وتصعيد النزاع وتعليق العمولة.", "النقل والتسليم"),
    (44, "التسوية الجزئية", "حساب المقبول وعرض القيم قبل وبعد مع تعديل السعر للجودة بموافقة؛ وتُحسب العمولة 2% من القيمة النهائية المعتمدة (1% لكل طرف).", "النقل والتسليم"),
    (45, "إلغاء النقل", "تسجيل المبادر والسبب والمرحلة والتكاليف والمطالبات والتفاوض أو النزاع؛ ولا يلغي صفقة بيع المحصول تلقائياً ولا يفرض رسوماً دون اتفاق.", "النقل والتسليم"),
    (46, "تكامل النقل مع البيع", "طلب النقل مرتبط بالصفقة والاتفاقية لنقل الكمية والمواقع بسجل أحداث موحد وحالات مستقلة، دون إغلاق الصفقة قبل الفحص والتأكيد.", "النقل والتسليم"),
    (47, "اللوجستيات دون اتصال", "تحديث الحالات والفحص والصور محلياً وطابور مزامنة وتحقق خادمي ومعرف فريد وإعادة محاولة وكشف التعارض دون دفع أو تسوية أو إغلاق Offline.", "Offline-first"),
    (48, "نشر نماذج AI", "نشر هجين (محلي خفيف عند توفره + سحابي للمهام الثقيلة) وOffline محدود مع إظهار المصدر والثقة والحدود وبديل عند غياب النموذج.", "الذكاء الاصطناعي والسوق"),
    (49, "إدارة إصدارات النماذج", "سجل مركزي للإصدارات وتواريخ التدريب والتقييم، مع الاختبار قبل النشر والتدرج والمراقبة والتراجع والتحديث المحلي عند الاتصال.", "الذكاء الاصطناعي والسوق"),
    (50, "حوكمة البيانات", "التصنيف: Public / Internal / Confidential / Restricted. الموافقات ودورة الحياة والجودة ومراقبة التحيز ومخاطر الخصوصية والأطراف الثالثة والتدقيق؛ يُمنع التدريب بلا أساس وموافقة.", "الخصوصية والامتثال"),
    (51, "الموافقات (Consent)", "موافقة منفصلة حسب الغرض بسجل مركزي وموافقات المنظمات وممثليها وتوثيق المشاركة وإشعار تغيير الغرض والإصدارات والسحب الاختياري والتدقيق.", "الخصوصية والامتثال"),
    (52, "حقوق أصحاب البيانات", "العرض والتصحيح والتنزيل والحذف المؤهل والتقييد والاعتراض وطلبات المنظمات والمهل والتصعيد؛ مع استثناء ما يلزم الاحتفاظ به قانونياً/تعاقدياً.", "الخصوصية والامتثال"),
    (53, "دورة حياة البيانات", "الاحتفاظ الآلي حسب النوع والغرض والأرشفة والحذف الآمن ودورة النسخ وإتلاف الملفات والمراقبة والتقارير.", "الخصوصية والامتثال"),
    (54, "الامتثال القانوني", "سجل التزامات ومسؤول امتثال وتقييم مخاطر الخدمات ومراجعة الاتفاقيات وتقارير ومتابعة تنظيمية؛ يتطلب مختصاً قانونياً سودانياً قبل الإطلاق.", "الخصوصية والامتثال"),
    (55, "الأداء المستهدف", "هدف تحميل ~3 ثوانٍ، 95% من طلبات API خلال ثانيتين، والبحث خلال 3 ثوانٍ، مع تنفيذ AI الثقيل في الخلفية وضغط الصور والمراقبة.", "الجودة والتسليم"),
    (56, "المرونة والتوافر", "توافر عالٍ وتبديل تلقائي عند الفشل وتوزيع أحمال وتوسع أفقي وتكرار جغرافي عند الحاجة واختبارات DR وRTO/RPO.", "الجودة والتسليم"),
    (57, "الجودة والاختبارات", "Unit / Integration / System / API / DB / Security / Load / Penetration مصرح / AI / Offline / DR / Regression وتوافق الأجهزة والمتصفحات وCI.", "الجودة والتسليم"),
    (58, "معايير القبول", "وظائف مكتملة: بيع وتفاوض ومطابقة ومزامنة وأداء وأمن وتعافٍ وAI، دون عيوب حرجة، مع اختبار المستخدمين ووثائق وتوقيع وأرقام محددة ومقاسة.", "الجودة والتسليم"),
    (59, "التكامل المؤسسي", "بوابة مركزية وواجهات مزودين وحماية أسرار وإعادة محاولة وفشل بديل وفحص صحة واختبارات وإصدارات (دفع/رسائل/بريد/Push/GIS/AI/تخزين/بيانات زراعية).", "التكاملات والاتصالات"),
    (60, "المراقبة والدعم", "مراقبة وتنبيهات وأداء وحوادث وصيانة وإصدارات وتراجع وقاعدة معرفة وتذاكر دعم وSLA وتدقيق.", "التحليلات والتشغيل"),
    (61, "التنفيذ المرحلي", "مراحل بنطاق ومخرجات ومسؤولين واعتماديات ومخاطر وبوابات اعتماد؛ ثم Pilot بالولايات الثلاث فالتقييم والتوسع بمؤشرات.", "خطة التنفيذ والمخاطر"),
    (62, "إدارة المخاطر", "سجل تقني وتشغيلي ومالي وقانوني بالاحتمال والأثر والمالك والمعالجة والطوارئ والإنذار والقبول المتبقي وتقارير وربط بالاستمرارية.", "خطة التنفيذ والمخاطر"),
    (63, "الجدول الزمني للتنفيذ", "تقدير 20–24 أسبوعاً: تحليل (1–2)، تصميم (3–4)، أساسي (5–8)، عمليات (9–11)، AI (12–14)، Offline/تكامل (15–16)، اختبار (17–19)، Pilot (20–21)، تسليم (22–24).", "خطة التنفيذ والمخاطر"),
    (64, "الحزمة الأكاديمية", "كود + SRS + SAD + ERD + API + أمن + تقارير AI + اختبارات + تعافٍ + نشر + أدلة + عرض وDemo وخارطة مستقبلية.", "خطة التنفيذ والمخاطر"),
    (65, "الاعتماد المشروط", "تجميد القرارات 1–64 كخط أساس ومراجعة تقنية وقانونية وأكاديمية وتسجيل الفجوات قبل التنفيذ؛ لا يُعد اعتماداً قانونياً أو إثبات اكتمال.", "خطة التنفيذ والمخاطر"),
]


def _render_decisions_html() -> str:
    rows = []
    for num, title, body, group in DECISIONS:
        rows.append(
            f"""<tr>
              <td class="num-cell">{num}</td>
              <td class="title-cell"><strong>{title}</strong><div class="cat-chip">{group}</div></td>
              <td>{body}</td>
            </tr>"""
        )
    return "\n".join(rows)


def generate_markdown() -> str:
    lines = [
        "# AGRI LINK SUDAN — أغري لينك السودان",
        "## الوثيقة الشاملة للمشروع (SRS | SAD | سجل القرارات 1–65)",
        "",
        "> **حالة الوثيقة:** خط أساس تأسيسي — الإصدار `1.0` (اعتماد مشروط؛ يلزم استكمال المراجعة التقنية والقانونية والأكاديمية قبل التشغيل التجاري).",
        "",
        "---",
        "",
        "## تنبيه مهم",
        "تصف هذه الوثيقة المتطلبات والتصميم المقترح لبناء منصة **AGRI LINK SUDAN** وفق القرارات المعتمدة (1–65). بعض الأهداف الرقمية تقديرية وتحتاج إلى اختبار ميداني وتقني. توفر مزودي الخدمات والبيانات والشركاء والتشريعات يتطلب تحققاً خارجياً مستقلاً.",
        "",
        "## 1. الملخص التنفيذي",
        "منصة **AGRI LINK SUDAN** هي منصة وساطة زراعية رقمية تربط المزارعين والتجار والمشترين والوسطاء والمنظمات الزراعية في السودان. تدعم نشر عروض المحاصيل وطلبات الشراء والبحث والمقارنة والتسعير الإرشادي والمطابقة الذكية والتفاوض والاتفاقيات والمدفوعات والتنسيق اللوجستي والتقييمات والنزاعات.",
        "- **نموذج العمل:** لا تشتري المنصة المحاصيل ولا تمتلكها ولا تخزنها ولا تنقلها مادياً.",
        "- **العمولة المعتمدة:** **2%** إجمالاً من الصفقة المكتملة (**1%** على البائع + **1%** على المشتري).",
        "- **الطبيعة التقنية:** تطبيق ويب تقدمي (`PWA`) بنهج `Offline-first` و`Mobile-first`، عربي افتراضياً مع إنجليزية اختيارية، ويستخدم الذكاء الاصطناعي ضمن حدود البيانات والثقة والتقييم العلمي.",
        "",
        "## 2. المشكلة والرؤية والأهداف",
        "- **المشكلة:** صعوبة الوصول إلى أطراف السوق، مقارنة العروض والأسعار، توثيق التفاوض والاتفاق، تقييم المعلومات، وتنسيق النقل والتسليم مع تفاوت توفر الإنترنت.",
        "- **الرؤية:** منصة زراعية موثوقة وقابلة للتوسع تربط أطراف السوق وتدعم القرار بالبيانات.",
        "- **الأهداف:** تسهيل البيع والشراء، تحسين المطابقة، توثيق الاتفاقيات والعمولات والنزاعات، عرض أسعار إرشادية بمصادر واضحة، دعم العمل دون اتصال، وبناء بنية قابلة للاختبار والتوسع.",
        "",
        "## 3. النطاق الجغرافي والمحاصيل",
        "- **المحاصيل الأولية:** السمسم، الذرة الرفيعة، الفول السوداني.",
        "- **الولايات التجريبية:** القضارف، سنار، النيل الأبيض (مع دعم قاعدة البيانات لجميع ولايات السودان الـ **18** منذ البداية وتفعيل تدريجي).",
        "- **ملاحظة ميدانية:** لم يتم بعد التحقق الميداني من توفر الشركاء والبيانات في الولايات التجريبية.",
        "",
        "## 4. أصحاب المصلحة والأدوار",
        "الأدوار المعتمدة: `Farmer`، `Trader`، `Buyer`، `Broker`، `Admin`، `Agricultural Organization`.",
        "- تدير المنظمات عدة مزارع وأعضاء.",
        "- **الوسيط (`Broker`)** لا يحسم النزاعات ولا يتجاوز صلاحيات الإدارة.",
        "- تُطبق `RBAC` و`ABAC` بمبدأ أقل صلاحية مع التقييد حسب المستخدم والإجراء والبيانات والمنظمة والسياق وتسجيل التدقيق.",
        "",
        "## 5. المتطلبات الوظيفية الأساسية",
        "1. إدارة الحسابات والمصادقة والتحقق من الهاتف والهوية.",
        "2. إدارة المنظمات والمزارع والمحاصيل والمواسم والمواصفات.",
        "3. إنشاء عروض المحاصيل وطلبات الشراء وتعديلها وإيقافها.",
        "4. البحث والتصفية والترتيب والمقارنة والتصدير.",
        "5. تحليل أسعار إرشادي، وتقييم صفات ظاهرة بالصور، ومطابقة قابلة للتفسير.",
        "6. محادثات وعروض مضادة واتفاقيات ومدفوعات وعمولات.",
        "7. تنسيق النقل والتسليم والفحص والقبول الجزئي.",
        "8. النزاعات والتقييمات والإشعارات والخرائط والتقارير والامتثال.",
        "",
        "## 6. السوق والتسعير والجودة والمطابقة",
        "- يجمع التسعير بين سعر البائع وتحليل `AI` إرشادي مبني على بيانات تاريخية موثقة مع عرض المصدر وتاريخ التحديث دون اختلاق أسعار أو ضمانات.",
        "- يقتصر تحليل الصور على الصفات الظاهرية ويعرض الثقة والتفسير؛ **لا تثبت الصور الرطوبة أو السموم أو الجودة المخبرية.**",
        "- **أوزان المطابقة الأولية (تجريبية — القرار 13):**",
        "  - المحصول والمواصفات: **35%**",
        "  - السعر: **25%**",
        "  - الكمية: **20%**",
        "  - الموقع: **10%**",
        "  - موعد التسليم: **10%**",
        "  - *البيانات المفقودة لا تُعد مطابقة إيجابية أبداً.*",
        "",
        "## 7–13. التفاوض، الدفع، النقل، النزاعات، الخرائط، المزامنة والخصوصية",
        "- **التفاوض والصفقات:** قبول العرض ينشئ اتفاقية؛ تأكيد الطرفين ← `Completed`؛ اعتراض أحدهما ← `Disputed`؛ لا إغلاق قبل الفحص والاستلام.",
        "- **المدفوعات والعمولات:** **2%** (1%+1%) تُستحق عند الاكتمال فقط وتُعلَّق أثناء النزاع. دعم إثبات يدوي (بمراجعة إدارية) وبوابة إلكترونية (`callbacks` + `idempotency`). لا تخزن بيانات البطاقات.",
        "- **النقل والتسليم:** مزودون مستقلون (6 حالات اعتماد)، تقدير تكلفة غير ملزم منفصل عن قيمة المحصول، وصول المركبة لا يثبت التسليم (يتطلب OTP/صورة + تأكيد المشتري)، وقبول جزئي يعيد حساب العمولة على القيمة النهائية المعتمدة. إلغاء النقل لا يلغي البيع تلقائياً.",
        "- **النزاعات والسمعة:** 6 حالات (`Open`, `Evidence Requested`, `Under Review`, `Resolved`, `Reopened`, `Closed`). تقييم متبادل 1–5 بعد الاكتمال فقط دون تكرار.",
        "- **GIS والوحدات والإشعارات:** `OSM + Leaflet + PostGIS`؛ وحدات `kg`, `ton`, جوال، كيس دون تحويل صامت؛ إشعارات `In-app`, `Push`, بريد، `SMS` مع منع التكرار.",
        "- **Offline-first:** `PWA + Service Worker + IndexedDB` وطابور مزامنة بمعرفات فريدة و`idempotency` وكشف التعارضات. تبقى المدفوعات النهائية والاتفاقيات وحسم النزاعات والعمولات وإغلاق الصفقات خادمية.",
        "- **الخصوصية والامتثال:** تصنيف `Public / Internal / Confidential / Restricted`، موافقات منفصلة حسب الغرض، حقوق أصحاب البيانات، سياسات الاحتفاظ والإتلاف الآمن، ومراجعة قانونية سودانية قبل الإطلاق التجاري.",
        "",
        "## 14–21. التصميم المعماري (`SAD`)، قاعدة البيانات، API، الأمن والأداء",
        "- **النمط:** `Modular Monolith` بـ 5 طبقات (`Presentation`, `Application`, `Business Logic`, `Data`, `AI & Integration`).",
        "- **التقنيات:** `HTML5/CSS3/JS PWA` • `Python FastAPI` • `SQLAlchemy` • `PostgreSQL + PostGIS` (12 مخططاً) • `Scikit-learn / PyTorch / OpenCV` • `REST /api/v1/` (`OpenAPI/Swagger`) • `OSM/Leaflet` • `Docker`.",
        "- **الأداء المستهدف:** تحميل ~3 ثوانٍ، 95% من طلبات API خلال ثانيتين، والبحث خلال 3 ثوانٍ (تُختبر ولا تُختلق).",
        "- **التعافي والجودة:** نسخ يومي، `PITR`، `WAL archiving`، اختبارات `Unit/Integration/System/API/DB/Security/Load/Penetration/AI/Offline/DR/Regression` و`CI`.",
        "",
        "## 22–24. خطة التنفيذ (20–24 أسبوعاً)، المخاطر وحزمة التسليم",
        "- **الجدول الزمني:** تحليل (1–2) • تصميم (3–4) • وظائف أساسية (5–8) • عمليات تجارية (9–11) • ذكاء اصطناعي (12–14) • Offline وتكامل (15–16) • اختبار وأمن (17–19) • تجربة الولايات الثلاث (20–21) • تقييم وتسليم (22–24).",
        "",
        "## 25. سجل القرارات المعتمدة (1–65)",
        "| # | المجال | القرار | التصنيف |",
        "|---:|---|---|---|",
    ]
    for n, title, body, group in DECISIONS:
        lines.append(f"| {n} | **{title}** | {body} | {group} |")
    lines.extend([
        "",
        "---",
        "## ملحق التنفيذ البرمجي الحالي (MVP)",
        "تم بناء نسخة تشغيلية أولية (`MVP`) داخل نفس المشروع متوافقة مع خط الأساس أعلاه:",
        "- `backend/`: تطبيق **FastAPI** بنمط `Modular Monolith` يغطي كل الوحدات والكيانات.",
        "- `frontend/`: واجهة **Arabic RTL / English LTR PWA** تدعم `IndexedDB` وقائمة المزامنة المعلّقة.",
        "- `backend/tests/test_platform.py`: حزمة اختبارات `pytest` آلية (6/6 اختبارات ناجحة).",
        "- `docker-compose.yml` و`Dockerfile`: جاهزية النشر مع `PostgreSQL + PostGIS`.",
    ])
    return "\n".join(lines)


def generate_html() -> str:
    timeline_phases = [
        ("تحليل وبحث", "الأسبوع 1–2", 0, 8.3, "#0f4c35"),
        ("تصميم معماري وUI", "الأسبوع 3–4", 8.3, 8.3, "#195e44"),
        ("الوظائف الأساسية", "الأسبوع 5–8", 16.6, 16.6, "#1f7354"),
        ("العمليات التجارية والدفع", "الأسبوع 9–11", 33.2, 12.5, "#288864"),
        ("الذكاء الاصطناعي والمطابقة", "الأسبوع 12–14", 45.7, 12.5, "#b8862b"),
        ("Offline والتكاملات", "الأسبوع 15–16", 58.2, 8.3, "#9c7021"),
        ("الاختبار والأمن", "الأسبوع 17–19", 66.5, 12.5, "#334155"),
        ("التجربة الميدانية (Pilot)", "الأسبوع 20–21", 79.0, 8.3, "#475569"),
        ("التقييم والتسليم", "الأسبوع 22–24", 87.3, 12.7, "#0f4c35"),
    ]
    gantt_rows = "\n".join(
        f"""<div class="gantt-row">
          <div class="gantt-label"><strong>{name}</strong><span>{weeks}</span></div>
          <div class="gantt-track">
            <div class="gantt-bar" style="inset-inline-start:{start}%;width:{width}%;background:{color};"></div>
          </div>
        </div>"""
        for name, weeks, start, width, color in timeline_phases
    )

    schemas = [
        ("identity", "المستخدمون، الأدوار، المنظمات، الموافقات، طلبات حقوق البيانات"),
        ("geography", "الولايات (18)، المحليات، الإحداثيات الجغرافية، مناطق الإنتاج"),
        ("agriculture", "المزارع، المحاصيل، المواصفات القياسية، المواسم"),
        ("marketplace", "العروض، طلبات الشراء، مشاهدات الأسعار، نتائج المطابقة"),
        ("negotiation", "المحادثات، الرسائل، العروض والعروض المضادة، الاتفاقيات"),
        ("transactions", "الصفقات، مزودو النقل، المركبات، طلبات النقل، التتبع، الفحص"),
        ("finance", "المدفوعات، الإثباتات اليدوية، العمولات (2%: 1%+1%)"),
        ("reputation", "النزاعات، الأدلة، التقييمات المتبادلة (1–5)، البلاغات"),
        ("artificial_intelligence", "سجل إصدارات النماذج، إصدارات مجموعات البيانات"),
        ("communications", "الإشعارات، التفضيلات، القنوات ومفاتيح منع التكرار"),
        ("analytics", "مؤشرات الأداء (KPIs)، مقارنات الولايات، التقارير الدورية"),
        ("system", "سياسات الاحتفاظ، سجل التدقيق الأمني، عمليات المزامنة Offline"),
    ]
    schema_cards = "\n".join(
        f"""<div class="mini-card"><div class="mono-tag"><bdi dir="ltr">{s}</bdi></div><p>{desc}</p></div>"""
        for s, desc in schemas
    )

    return f"""<!DOCTYPE html>
<html lang="ar" dir="rtl">
<head>
<meta charset="UTF-8" />
<title>AGRI LINK SUDAN — الوثيقة الشاملة للمشروع</title>
<style>
  @page {{
    size: A4;
    margin: 18mm 14mm 18mm 14mm;
    @top-right {{
      content: "AGRI LINK SUDAN — الوثيقة الشاملة للمشروع (1.0)";
      font-family: "Noto Sans Arabic", sans-serif;
      font-size: 8.5pt;
      color: #52635c;
      border-bottom: 0.75pt solid #d9e2de;
      padding-bottom: 4pt;
    }}
    @bottom-left {{
      content: "صفحة " counter(page) " من " counter(pages);
      font-family: "Noto Sans Arabic", sans-serif;
      font-size: 8.5pt;
      color: #52635c;
    }}
    @bottom-right {{
      content: "خط الأساس المعتمد — القرارات 1 إلى 65 (اعتماد مشروط)";
      font-family: "Noto Sans Arabic", sans-serif;
      font-size: 8pt;
      color: #70827a;
    }}
  }}
  @page :first {{
    margin: 0;
    @top-right {{ content: none; }}
    @bottom-left {{ content: none; }}
    @bottom-right {{ content: none; }}
  }}

  * {{ box-sizing: border-box; }}
  body {{
    font-family: "Noto Sans Arabic", "Noto Kufi Arabic", sans-serif;
    color: #16241f;
    background: #ffffff;
    margin: 0;
    padding: 0;
    line-height: 1.7;
    font-size: 10pt;
    direction: rtl;
  }}

  /* Cover Page */
  .cover {{
    width: 210mm;
    height: 297mm;
    background: linear-gradient(155deg, #0b3a28 0%, #0f4c35 55%, #165f43 100%);
    color: #ffffff;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: 24mm 20mm;
    page-break-after: always;
    position: relative;
    overflow: hidden;
  }}
  .cover-accent-circle {{
    position: absolute;
    width: 360px;
    height: 360px;
    border-radius: 50%;
    background: radial-gradient(circle, rgba(212,162,76,0.22) 0%, rgba(212,162,76,0) 70%);
    top: -90px;
    left: -90px;
  }}
  .cover-top {{
    display: flex;
    justify-content: space-between;
    align-items: center;
    border-bottom: 1px solid rgba(255,255,255,0.2);
    padding-bottom: 14px;
  }}
  .cover-logo {{
    display: flex;
    align-items: center;
    gap: 12px;
  }}
  .cover-badge {{
    background: rgba(212, 162, 76, 0.22);
    border: 1px solid rgba(212, 162, 76, 0.6);
    color: #f6dfb2;
    padding: 5px 14px;
    border-radius: 999px;
    font-size: 9pt;
    font-weight: 700;
  }}
  .cover-main {{
    margin: auto 0;
  }}
  .cover-en {{
    font-size: 13pt;
    letter-spacing: 2px;
    color: #f1d08a;
    font-weight: 700;
    margin-bottom: 10px;
  }}
  .cover-title {{
    font-size: 32pt;
    font-weight: 800;
    line-height: 1.3;
    margin: 0 0 14px;
  }}
  .cover-sub {{
    font-size: 13pt;
    color: #d9ece4;
    max-width: 155mm;
    line-height: 1.8;
    margin-bottom: 24px;
  }}
  .cover-pills {{
    display: flex;
    gap: 10px;
    flex-wrap: wrap;
  }}
  .cover-pill {{
    background: rgba(255,255,255,0.12);
    border: 1px solid rgba(255,255,255,0.25);
    border-radius: 8px;
    padding: 6px 11px;
    font-size: 8.6pt;
    font-weight: 600;
  }}
  .cover-meta {{
    background: rgba(0,0,0,0.2);
    border: 1px solid rgba(255,255,255,0.18);
    border-radius: 12px;
    padding: 16px 20px;
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 14px;
    font-size: 9pt;
  }}
  .cover-meta-label {{ color: #bcd9cd; font-size: 8pt; margin-bottom: 2px; }}

  /* Headings & Sections */
  h2.section-title {{
    color: #0f4c35;
    font-size: 14pt;
    font-weight: 800;
    border-right: 4px solid #0f4c35;
    padding-right: 10px;
    margin: 18px 0 8px;
    page-break-after: avoid;
  }}
  h3.sub-title {{
    color: #1d6b4d;
    font-size: 11pt;
    font-weight: 700;
    margin: 12px 0 6px;
    page-break-after: avoid;
  }}
  p {{ margin: 0 0 7px; }}
  ul {{ margin: 4px 0 10px; padding-right: 20px; }}
  li {{ margin-bottom: 3px; }}

  .callout {{
    background: #fbf5e8;
    border: 1px solid #ead4a4;
    border-right: 4px solid #b8862b;
    border-radius: 8px;
    padding: 10px 14px;
    margin: 10px 0 14px;
    font-size: 9.3pt;
    color: #5e410c;
    page-break-inside: avoid;
  }}
  .callout-green {{
    background: #e8f2ee;
    border: 1px solid #c2dcd1;
    border-right: 4px solid #0f4c35;
    color: #0f4c35;
  }}

  /* Grid helpers */
  .grid-2 {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 12px;
    margin: 8px 0 12px;
  }}
  .grid-3 {{
    display: grid;
    grid-template-columns: repeat(3, 1fr);
    gap: 10px;
    margin: 8px 0 12px;
  }}
  .grid-4 {{
    display: grid;
    grid-template-columns: repeat(4, 1fr);
    gap: 8px;
    margin: 8px 0 12px;
  }}
  .info-box {{
    background: #f6f9f7;
    border: 1px solid #d9e2de;
    border-radius: 8px;
    padding: 10px 12px;
    page-break-inside: avoid;
  }}
  .info-box h4 {{
    margin: 0 0 4px;
    color: #0f4c35;
    font-size: 9.8pt;
  }}
  .mini-card {{
    background: #f8faf9;
    border: 1px solid #d9e2de;
    border-radius: 7px;
    padding: 5px 8px;
    font-size: 7.8pt;
    page-break-inside: avoid;
  }}
  .mini-card p {{ margin: 2px 0 0; line-height: 1.38; color: #3c4d47; }}
  .mono-tag {{
    font-family: "DejaVu Sans Mono", monospace;
    font-size: 7.6pt;
    font-weight: 700;
    color: #0f4c35;
    background: #e8f2ee;
    display: inline-block;
    padding: 1px 5px;
    border-radius: 4px;
  }}

  /* Tables */
  table {{
    width: 100%;
    border-collapse: collapse;
    margin: 8px 0 14px;
    font-size: 8.8pt;
  }}
  th, td {{
    border: 1px solid #d9e2de;
    padding: 6px 8px;
    text-align: right;
    vertical-align: top;
  }}
  th {{
    background: #0f4c35;
    color: #ffffff;
    font-weight: 700;
  }}
  tr:nth-child(even) td {{ background: #f8faf9; }}
  tr {{ page-break-inside: avoid; }}
  .num-cell {{ width: 32px; text-align: center; font-weight: 800; color: #0f4c35; }}
  .title-cell {{ width: 150px; }}
  .cat-chip {{
    display: inline-block;
    font-size: 7.2pt;
    color: #1d6b4d;
    background: #e8f2ee;
    border-radius: 4px;
    padding: 1px 5px;
    margin-top: 2px;
  }}

  /* Weights Bars */
  .bar-row {{ margin-bottom: 7px; font-size: 9pt; }}
  .bar-head {{ display: flex; justify-content: space-between; margin-bottom: 2px; }}
  .bar-track {{ height: 9px; background: #e3ebe7; border-radius: 999px; overflow: hidden; }}
  .bar-fill {{ height: 100%; background: linear-gradient(90deg, #0f4c35, #237a58); border-radius: 999px; }}

  /* Gantt */
  .gantt-row {{
    display: grid;
    grid-template-columns: 165px 1fr;
    align-items: center;
    gap: 10px;
    margin-bottom: 3px;
    font-size: 8pt;
    page-break-inside: avoid;
  }}
  .gantt-label {{ display: flex; flex-direction: column; line-height: 1.2; }}
  .gantt-label span {{ color: #52635c; font-size: 7.2pt; }}
  .gantt-track {{
    position: relative;
    height: 11px;
    background: #eef3f1;
    border-radius: 6px;
    overflow: hidden;
  }}
  .gantt-bar {{
    position: absolute;
    top: 1.5px;
    height: 8px;
    border-radius: 4px;
  }}

  /* TOC */
  .toc-grid {{
    display: grid;
    grid-template-columns: 1fr 1fr;
    gap: 4px 20px;
    font-size: 9.2pt;
    margin-top: 8px;
  }}
  .toc-item {{
    border-bottom: 1px dotted #cbd6d1;
    padding: 4px 0;
    display: flex;
    justify-content: space-between;
  }}

  .page-break {{ page-break-before: always; }}
</style>
</head>
<body>

<!-- ==================== COVER PAGE ==================== -->
<section class="cover">
  <div class="cover-accent-circle"></div>
  <div class="cover-top">
    <div class="cover-logo">
      <svg width="42" height="42" viewBox="0 0 192 192">
        <rect width="192" height="192" rx="40" fill="rgba(255,255,255,0.14)" stroke="rgba(212,162,76,0.7)" stroke-width="6"/>
        <path d="M96 150c-3-42-25-70-58-82 28 2 50 18 58 46 8-28 30-44 58-46-33 12-55 40-58 82z" fill="#e5b961"/>
        <circle cx="96" cy="52" r="14" fill="#ffffff"/>
      </svg>
      <div>
        <div style="font-weight:800;font-size:12pt;"><bdi dir="ltr">AGRI LINK SUDAN</bdi></div>
        <div style="font-size:8.5pt;color:#cde4da;">منصة الوساطة الزراعية الرقمية الذكية للسودان</div>
      </div>
    </div>
    <span class="cover-badge">الإصدار 1.0 • خط أساس معتمد مشروطاً</span>
  </div>

  <div class="cover-main">
    <div class="cover-en"><bdi dir="ltr">AN AI-POWERED AGRICULTURAL MARKETPLACE &amp; SMART BROKERAGE PLATFORM</bdi></div>
    <h1 class="cover-title">الوثيقة الشاملة للمشروع</h1>
    <p class="cover-sub">
      وثيقة مرجعية موحّدة تضم متطلبات النظام (<bdi dir="ltr">SRS</bdi>)، والتصميم المعماري (<bdi dir="ltr">SAD</bdi>)،
      وسجل القرارات المعتمدة الكامل (<bdi dir="ltr">1–65</bdi>) — أُعيد تنسيقها وإنتاجها بإخراج عربي سليم الاتجاه (<bdi dir="ltr">RTL</bdi>)
      مع ملحق التنفيذ البرمجي الفعلي (<bdi dir="ltr">MVP</bdi>).
    </p>
    <div class="cover-pills">
      <div class="cover-pill">Offline-first PWA</div>
      <div class="cover-pill">Modular Monolith • FastAPI</div>
      <div class="cover-pill">PostgreSQL + PostGIS (12 مخططاً)</div>
      <div class="cover-pill">العمولة المعتمدة: 2% (1% + 1%)</div>
    </div>
  </div>

  <div class="cover-meta">
    <div>
      <div class="cover-meta-label">النطاق التجريبي الأولي</div>
      <div>القضارف • سنار • النيل الأبيض</div>
    </div>
    <div>
      <div class="cover-meta-label">المحاصيل الأولية</div>
      <div>السمسم • الذرة الرفيعة • الفول السوداني</div>
    </div>
    <div>
      <div class="cover-meta-label">حالة الوثيقة</div>
      <div>اعتماد مشروط (مراجعة تقنية/قانونية/أكاديمية)</div>
    </div>
  </div>
</section>

<!-- ==================== TOC & IMPORTANT NOTICE ==================== -->
<h2 class="section-title">فهرس المحتويات</h2>
<div class="toc-grid">
  <div class="toc-item"><span>1. الملخص التنفيذي</span><span>نظرة عامة</span></div>
  <div class="toc-item"><span>13. الخصوصية والبيانات والامتثال</span><span>الحوكمة</span></div>
  <div class="toc-item"><span>2. المشكلة والرؤية والأهداف</span><span>الأعمال</span></div>
  <div class="toc-item"><span>14. التصميم المعماري (<bdi dir="ltr">SAD</bdi>)</span><span>المعمارية</span></div>
  <div class="toc-item"><span>3. النطاق الجغرافي والمحاصيل</span><span>النطاق</span></div>
  <div class="toc-item"><span>15–16. الوحدات وقاعدة البيانات (12 مخططاً)</span><span>البيانات</span></div>
  <div class="toc-item"><span>4. أصحاب المصلحة والأدوار</span><span>الصلاحيات</span></div>
  <div class="toc-item"><span>17–19. API والملفات والأمن والتعافي</span><span>البنية</span></div>
  <div class="toc-item"><span>5–6. المتطلبات والمطابقة الذكية</span><span>السوق وAI</span></div>
  <div class="toc-item"><span>20–21. الأداء والجودة والتحليلات</span><span>الاعتماد</span></div>
  <div class="toc-item"><span>7–8. التفاوض والصفقات والمدفوعات</span><span>المالية</span></div>
  <div class="toc-item"><span>22–24. خطة التنفيذ والمخاطر والتسليم</span><span>الإدارة</span></div>
  <div class="toc-item"><span>9–10. النقل والتسليم والنزاعات والسمعة</span><span>العمليات</span></div>
  <div class="toc-item"><span>25. سجل القرارات المعتمدة (1–65)</span><span>السجل الكامل</span></div>
  <div class="toc-item"><span>11–12. الخرائط والوحدات وOffline-first</span><span>الاستمرارية</span></div>
  <div class="toc-item"><span>ملحق أ. ملخص التنفيذ البرمجي الفعلي</span><span>MVP</span></div>
</div>

<div class="callout">
  <strong>تنبيه مهم:</strong>
  تصف هذه الوثيقة التصميم المقترح ومتطلبات بناء منصة <bdi dir="ltr">AGRI LINK SUDAN</bdi> وفق خط الأساس المعتمد (القرارات 1–65).
  الأهداف الرقمية تقديرية وتحتاج إلى اختبار وتحقق ميداني، كما يتطلب توفر مزودي الخدمات والبيانات والشركاء والتشريعات تحققاً خارجياً مستقلاً قبل التشغيل التجاري.
</div>

<h2 class="section-title">1. الملخص التنفيذي</h2>
<p>
  منصة <strong><bdi dir="ltr">AGRI LINK SUDAN</bdi></strong> هي منصة وساطة زراعية رقمية تربط المزارعين والتجار والمشترين والوسطاء والمنظمات الزراعية في السودان.
  تدعم نشر عروض المحاصيل وطلبات الشراء والبحث والمقارنة والتسعير الإرشادي والمطابقة الذكية والتفاوض والاتفاقيات والمدفوعات والتنسيق اللوجستي والنزاعات والتقييمات.
</p>
<div class="grid-3">
  <div class="info-box"><h4>نموذج الوساطة</h4><p>لا تشتري المنصة المحاصيل ولا تمتلكها ولا تخزنها ولا تنقلها مادياً.</p></div>
  <div class="info-box"><h4>العمولة المعتمدة</h4><p><strong>2%</strong> إجمالاً من الصفقة المكتملة (<strong>1%</strong> على البائع + <strong>1%</strong> على المشتري).</p></div>
  <div class="info-box"><h4>النهج التقني</h4><p><bdi dir="ltr">PWA Offline-first / Mobile-first</bdi> عربية افتراضياً مع إنجليزية اختيارية.</p></div>
</div>

<h2 class="section-title">2. المشكلة والرؤية والأهداف</h2>
<ul>
  <li><strong>المشكلة:</strong> صعوبة الوصول إلى أطراف السوق، مقارنة الأسعار والعروض، توثيق التفاوض والاتفاق، تقييم المعلومات، وتنسيق النقل والتسليم مع تفاوت توفر الإنترنت.</li>
  <li><strong>الرؤية:</strong> منصة زراعية موثوقة وقابلة للتوسع تربط أطراف السوق وتدعم القرار بالبيانات.</li>
  <li><strong>الأهداف:</strong> تسهيل البيع والشراء، تحسين المطابقة، توثيق الاتفاقيات والعمولات والنزاعات، عرض أسعار إرشادية بمصادر واضحة، دعم العمل دون اتصال، وبناء بنية قابلة للاختبار والتوسع.</li>
</ul>

<h2 class="section-title">3. النطاق الجغرافي والمحاصيل</h2>
<div class="grid-2">
  <div class="info-box">
    <h4>المحاصيل الأولية</h4>
    <p>السمسم • الذرة الرفيعة • الفول السوداني (مع قابلية إضافة محاصيل ومواصفات لاحقاً).</p>
  </div>
  <div class="info-box">
    <h4>الولايات التجريبية</h4>
    <p>القضارف • سنار • النيل الأبيض. تدعم قاعدة البيانات <strong>جميع ولايات السودان (18 ولاية)</strong> منذ البداية مع التفعيل التدريجي. لم يتم بعد التحقق الميداني من توفر البيانات أو الشركاء.</p>
  </div>
</div>

<h2 class="section-title">4. أصحاب المصلحة والأدوار</h2>
<p>الأدوار الأساسية المعتمدة: <bdi dir="ltr">Farmer, Trader, Buyer, Broker, Admin, Agricultural Organization</bdi>.</p>
<ul>
  <li>تدير المنظمات الزراعية عدة مزارع وأعضاء مع عزل واضح للبيانات.</li>
  <li><strong>الوسيط (<bdi dir="ltr">Broker</bdi>)</strong> لا يحسم النزاعات ولا يتجاوز صلاحيات الإدارة.</li>
  <li>تُطبق آليتا <bdi dir="ltr">RBAC</bdi> و<bdi dir="ltr">ABAC</bdi> ومبدأ أقل صلاحية مع التقييد حسب المستخدم والإجراء والبيانات والمنظمة والسياق وسجل التدقيق.</li>
</ul>

<h2 class="section-title">5. المتطلبات الوظيفية الأساسية</h2>
<div class="grid-2">
  <ul>
    <li>إدارة الحسابات والمصادقة والتحقق من الهاتف والهوية.</li>
    <li>إدارة المنظمات والمزارع والمحاصيل والمواسم والمواصفات.</li>
    <li>إنشاء عروض المحاصيل وطلبات الشراء وتعديلها وإيقافها.</li>
    <li>البحث والتصفية والترتيب والمقارنة والتصدير (<bdi dir="ltr">CSV</bdi>).</li>
  </ul>
  <ul>
    <li>تحليل أسعار إرشادي وتقييم صفات ظاهرة بالصور ومطابقة مفسَّرة.</li>
    <li>محادثات وعروض مضادة واتفاقيات ومدفوعات وعمولات.</li>
    <li>تنسيق النقل والتسليم والفحص والقبول الجزئي.</li>
    <li>النزاعات والتقييمات والإشعارات والخرائط والتقارير والامتثال.</li>
  </ul>
</div>

<h2 class="section-title">6. السوق والجودة والتسعير والمطابقة الذكية</h2>
<p>
  يسجل البائع المحصول والكمية والوحدة والموقع والمواصفات والسعر المطلوب وتاريخ التوفر، ويسجل المشتري احتياجه والكمية والمواصفات والموقع والموعد.
  يجمع التسعير بين سعر البائع وتحليل <bdi dir="ltr">AI</bdi> إرشادي مبني على بيانات تاريخية موثقة مع عرض المصدر وتاريخ التحديث دون اختلاق أسعار أو ضمانات.
  كما يقتصر تحليل الصور على الصفات الظاهرية ويعرض الثقة والتفسير؛ <strong>لا تثبت الصور الرطوبة أو السموم أو الجودة المخبرية.</strong>
</p>
<div class="info-box">
  <h4>أوزان المطابقة الأولية التجريبية (القرار 13)</h4>
  <div class="bar-row"><div class="bar-head"><span>المحصول والمواصفات</span><strong>35%</strong></div><div class="bar-track"><div class="bar-fill" style="width:35%"></div></div></div>
  <div class="bar-row"><div class="bar-head"><span>السعر (مع توحيد الوحدة عند تعريف الوزن)</span><strong>25%</strong></div><div class="bar-track"><div class="bar-fill" style="width:25%"></div></div></div>
  <div class="bar-row"><div class="bar-head"><span>الكمية المتاحة مقابل المطلوبة</span><strong>20%</strong></div><div class="bar-track"><div class="bar-fill" style="width:20%"></div></div></div>
  <div class="bar-row"><div class="bar-head"><span>الموقع الجغرافي والمسافة التقريبية</span><strong>10%</strong></div><div class="bar-track"><div class="bar-fill" style="width:10%"></div></div></div>
  <div class="bar-row"><div class="bar-head"><span>موعد التسليم / التوفر</span><strong>10%</strong></div><div class="bar-track"><div class="bar-fill" style="width:10%"></div></div></div>
  <p style="font-size:8.4pt;color:#6f4e10;margin-top:6px;"><strong>قاعدة إلزامية:</strong> لا تُعد البيانات المفقودة (مثل الرطوبة غير المقاسة أو وزن الجوال غير المحدد) مطابقة إيجابية أبداً.</p>
</div>

<div class="page-break"></div>

<h2 class="section-title">7. التفاوض والاتفاقيات والصفقات</h2>
<p>
  تشمل الوحدة المحادثات الداخلية، العروض المضادة، تعديل السعر والكمية، القبول والرفض، وحفظ السجل الكامل.
  قبول العرض ينشئ اتفاقية وأي تعديل لاحق يتطلب موافقة موثقة. تأكيد الطرفين يجعل الصفقة <bdi dir="ltr">Completed</bdi> واعتراض أحدهما يجعلها <bdi dir="ltr">Disputed</bdi>.
  <strong>لا تُغلق الصفقة نهائياً قبل استكمال متطلبات الفحص والاستلام والتأكيدات.</strong>
</p>

<h2 class="section-title">8. المدفوعات والعمولات</h2>
<ul>
  <li>العمولة المعتمدة <strong>2%</strong> إجمالاً (<strong>1%</strong> على البائع + <strong>1%</strong> على المشتري)؛ لا عمولة على الصفقات الملغاة أو غير المكتملة؛ يتوقف التحصيل أثناء النزاع؛ قابلة للضبط الإداري لاحقاً.</li>
  <li>يدعم النظام إثبات الدفع اليدوي بمراجعة إدارية، وبوابة إلكترونية تتحقق خادمياً عبر <bdi dir="ltr">callbacks</bdi>. صورة الإثبات وحدها ليست تأكيداً نهائياً.</li>
  <li>لا تُخزَّن بيانات البطاقات المصرفية، وتُطبَّق <bdi dir="ltr">Idempotency</bdi>.</li>
  <li><strong>حالات الدفع:</strong> <bdi dir="ltr">Pending • Submitted • Under Review • Paid • Rejected • Failed • Refunded</bdi>.</li>
</ul>

<h2 class="section-title">9. النقل والتسليم والفحص والقبول الجزئي</h2>
<ul>
  <li>تنسق المنصة مزودي نقل مستقلين ولا تملك أسطولاً ولا تنفذ النقل مادياً؛ تكلفة النقل منفصلة عن قيمة المحصول.</li>
  <li><strong>حالات مزود النقل:</strong> <bdi dir="ltr">Pending Review • Under Review • Approved • Rejected • Suspended • Revoked</bdi>.</li>
  <li>التقدير السعري للنقل غير ملزم ويحتاج موافقة الطرفين؛ وصول المركبة وحده لا يثبت التسليم (يتطلب صورة أو <bdi dir="ltr">OTP</bdi> + تأكيد المشتري).</li>
  <li>الفحص يشمل الكمية المستلمة ومقارنتها بالمتفق عليه والصفات الظاهرية والقبول أو القبول الجزئي أو الاعتراض. الصور ليست فحصاً مخبرياً.</li>
  <li>إلغاء النقل لا يلغي بيع المحصول تلقائياً ولا يفرض رسوماً دون اتفاق.</li>
</ul>

<h2 class="section-title">10. النزاعات والسمعة</h2>
<p>
  يتضمن النزاع السبب والوصف والرد والأدلة والمهلة والمراجعة الإدارية والقرار وسجل التدقيق وإعادة الفتح عند ظهور دليل جديد.
  <strong>الحالات:</strong> <bdi dir="ltr">Open • Evidence Requested • Under Review • Resolved • Reopened • Closed</bdi>. تتوقف العمولة أثناء النزاع.
  بعد اكتمال الصفقة يمكن للطرفين التقييم المتبادل من <strong>1 إلى 5</strong> مع معايير وتعليق ومؤشر موثوقية وحق الإبلاغ والاستئناف ومنع التكرار.
</p>

<h2 class="section-title">11. الخرائط والوحدات والإشعارات</h2>
<div class="grid-3">
  <div class="info-box"><h4><bdi dir="ltr">GIS</bdi></h4><p>موقع يدوي أو إحداثيات، تصفية بالولاية والمحلية، ومسافة تقريبية باستخدام <bdi dir="ltr">OSM / Leaflet / PostGIS</bdi> مع موافقة المستخدم وتخزين مؤقت للخرائط.</p></div>
  <div class="info-box"><h4>الوحدات</h4><p><bdi dir="ltr">kg • ton</bdi> • جوال • كيس بأوزان قابلة للضبط دون تحويل صامت، مع حفظ الوحدة والسعر الأصليين.</p></div>
  <div class="info-box"><h4>الإشعارات</h4><p>داخل المنصة، <bdi dir="ltr">Push</bdi>، بريد، و<bdi dir="ltr">SMS</bdi> عند توفر مزود؛ مع تفضيلات المستخدم ومزامنة ومنع التكرار.</p></div>
</div>

<h2 class="section-title">12. <bdi dir="ltr">Offline-first</bdi> والمزامنة</h2>
<p>
  تدعم الواجهة (<bdi dir="ltr">PWA + Service Worker + IndexedDB</bdi>) تصفح المخزن، إنشاء وتعديل العروض والطلبات محلياً، الرسائل المعلقة، بيانات المزارع، المسودات، التقارير المحلية، و<bdi dir="ltr">AI</bdi> محدود وخرائط مخزنة مؤقتاً.
  يستخدم طابور المزامنة معرفات فريدة و<bdi dir="ltr">Idempotency</bdi> وكشف التعارضات دون إسقاط صامت، مع إظهار العمليات المعلقة بوضوح (<bdi dir="ltr">Sync Pending</bdi>).
  <strong>تبقى خادمية:</strong> المدفوعات النهائية، الاتفاقيات النهائية، حسم النزاعات، العمولات، وإغلاق الصفقات.
</p>

<h2 class="section-title">13. البيانات والخصوصية والامتثال</h2>
<p>
  تصنيف البيانات: <bdi dir="ltr">Public • Internal • Confidential • Restricted</bdi>. تُدار موافقات منفصلة حسب الغرض مع سجل مركزي وإصدارات وإمكانية السحب الاختياري.
  تُكفل حقوق صاحب البيانات (العرض، التصحيح، التنزيل، الحذف المؤهل، التقييد والاعتراض) مع استثناء السجلات الواجب حفظها قانونياً أو تعاقدياً.
  يتطلب الإطلاق التجاري مراجعة مختص قانوني سوداني.
</p>

<h2 class="section-title">14. التصميم المعماري (<bdi dir="ltr">SAD</bdi>)</h2>
<div class="callout callout-green">
  <strong>النمط المعماري المعتمد:</strong> <bdi dir="ltr">Modular Monolith</bdi> بوحدات مستقلة منطقياً مع قابلية الفصل إلى خدمات مصغرة (<bdi dir="ltr">Microservices</bdi>) مستقبلاً عند وجود مبرر.
  الخادم هو المرجع النهائي للمعاملات والمدفوعات وتسوية النزاعات وإغلاق الاتفاقيات.
</div>
<svg viewBox="0 0 700 175" width="100%" style="margin:6px 0 12px;">
  <rect x="8" y="8" width="684" height="28" rx="6" fill="#0f4c35"/>
  <text x="350" y="27" text-anchor="middle" fill="#fff" font-family="Noto Sans Arabic" font-size="11.5" font-weight="700">1. Presentation Layer — HTML5 / CSS3 / JS PWA (RTL/LTR • Service Worker • IndexedDB)</text>
  <rect x="8" y="42" width="684" height="28" rx="6" fill="#1d6b4d"/>
  <text x="350" y="61" text-anchor="middle" fill="#fff" font-family="Noto Sans Arabic" font-size="11.5" font-weight="700">2. Application &amp; API Layer — FastAPI REST /api/v1/ (OpenAPI • RBAC/ABAC • Idempotency)</text>
  <rect x="8" y="76" width="684" height="28" rx="6" fill="#2c8462"/>
  <text x="350" y="95" text-anchor="middle" fill="#fff" font-family="Noto Sans Arabic" font-size="11.5" font-weight="700">3. Business Logic Layer — Matching • Negotiation • Payments (2%) • Logistics • Disputes • Sync</text>
  <rect x="8" y="110" width="336" height="52" rx="6" fill="#e8f2ee" stroke="#0f4c35" stroke-width="1.5"/>
  <text x="176" y="132" text-anchor="middle" fill="#0f4c35" font-family="Noto Sans Arabic" font-size="11" font-weight="700">4. Data &amp; Storage Layer</text>
  <text x="176" y="150" text-anchor="middle" fill="#334155" font-family="Noto Sans Arabic" font-size="9.5">PostgreSQL + PostGIS (12 Schemas) • Hybrid Files</text>
  <rect x="356" y="110" width="336" height="52" rx="6" fill="#fbf5e8" stroke="#b8862b" stroke-width="1.5"/>
  <text x="524" y="132" text-anchor="middle" fill="#8c6318" font-family="Noto Sans Arabic" font-size="11" font-weight="700">5. AI &amp; Integration Layer</text>
  <text x="524" y="150" text-anchor="middle" fill="#5e410c" font-family="Noto Sans Arabic" font-size="9.5">Scikit-learn / PyTorch / OpenCV • SMS / Payment / GIS</text>
</svg>

<div class="page-break"></div>

<h2 class="section-title">15–16. الوحدات المقترحة ومخططات قاعدة البيانات (12 مخططاً)</h2>
<div class="grid-4">{schema_cards}</div>

<h2 class="section-title">17–21. <bdi dir="ltr">API</bdi> والملفات والأمن والأداء والتحليلات</h2>
<ul>
  <li><strong><bdi dir="ltr">API</bdi> والتكاملات:</strong> <bdi dir="ltr">REST /api/v1/</bdi> مع <bdi dir="ltr">JSON</bdi> و<bdi dir="ltr">OpenAPI/Swagger</bdi>، استجابات وأخطاء موحدة، <bdi dir="ltr">Pagination / Filtering / Sorting</bdi>، مراقبة و<bdi dir="ltr">Idempotency</bdi>.</li>
  <li><strong>الملفات:</strong> <bdi dir="ltr">Hybrid File Storage</bdi> (سحابي مركزي + <bdi dir="ltr">Cache</bdi> محلي) مع فصل العام والخاص وتدقيق الوصول.</li>
  <li><strong>الأمن والتعافي:</strong> <bdi dir="ltr">HTTPS</bdi>، <bdi dir="ltr">RBAC/ABAC</bdi>، <bdi dir="ltr">MFA</bdi>، نسخ يومي، <bdi dir="ltr">PostgreSQL PITR</bdi> و<bdi dir="ltr">WAL archiving</bdi> واختبار استعادة و<bdi dir="ltr">RTO/RPO</bdi>.</li>
  <li><strong>أهداف الأداء الأولية:</strong> تحميل الصفحة ~3 ثوانٍ؛ 95% من طلبات <bdi dir="ltr">API</bdi> خلال ثانيتين؛ البحث والتصفية خلال 3 ثوانٍ (تُقاس وتُختبر ولا تُعد نتائج مثبتة).</li>
</ul>

<h2 class="section-title">22. خطة التنفيذ التقديرية (20–24 أسبوعاً)</h2>
<div class="info-box">{gantt_rows}</div>

<h2 class="section-title">23–24. المخاطر الرئيسية وحزمة التسليم</h2>
<div class="grid-2">
  <div class="info-box">
    <h4>المخاطر وسبل التخفيف</h4>
    <p style="font-size:8.6pt;">ضعف البيانات (جمع ميداني موثق) • عدم توفر مزودي الدفع/SMS (بدائل يدوية) • انقطاع الإنترنت (Offline-first) • الاحتيال (OTP ومراجعة هوية) • نزاعات الجودة (توثيق الفحص والأدلة) • المخاطر القانونية (مراجعة محلية) • تجاوز الوقت (تنفيذ مرحلي).</p>
  </div>
  <div class="info-box">
    <h4>حزمة التسليم النهائية</h4>
    <p style="font-size:8.6pt;">الشفرة المصدرية • <bdi dir="ltr">SRS / SAD / ERD</bdi> • قاموس البيانات • توثيق <bdi dir="ltr">API</bdi> • وثائق الأمن والامتثال • تقارير <bdi dir="ltr">AI</bdi> وتقييمه • تقارير الاختبارات والأداء والتعافي • أدلة النشر والاستخدام • عرض و<bdi dir="ltr">Demo</bdi> وخارطة طريق.</p>
  </div>
</div>

<div class="page-break"></div>

<h2 class="section-title">25. سجل القرارات المعتمدة الكامل (القرارات 1–65)</h2>
<p style="font-size:8.8pt;color:#52635c;margin-bottom:6px;">
  تم تجميد القرارات من 1 إلى 64 كخط أساس للتصميم والتطوير، مع القرار 65 للاعتماد المشروط بعد استكمال المراجعة التقنية والقانونية والأكاديمية.
</p>
<table>
  <thead>
    <tr>
      <th style="width:34px;text-align:center;">#</th>
      <th style="width:155px;">القرار / التصنيف</th>
      <th>التفاصيل والضوابط المعتمدة</th>
    </tr>
  </thead>
  <tbody>
    {_render_decisions_html()}
  </tbody>
</table>

<h2 class="section-title">ملحق أ: ملخص التنفيذ البرمجي المنفَّذ (<bdi dir="ltr">MVP</bdi>)</h2>
<div class="callout callout-green">
  ترافق هذه الوثيقة نسخة برمجية تشغيلية أولية داخل المجلد <bdi dir="ltr">agri-link-sudan/</bdi> تلتزم بدقة بالقرارات المعتمدة:
</div>
<table>
  <thead>
    <tr><th style="width:180px;">المكوّن</th><th>الوصف والمسار</th></tr>
  </thead>
  <tbody>
    <tr><td><strong>الواجهة الخلفية (<bdi dir="ltr">Backend</bdi>)</strong></td><td><bdi dir="ltr">FastAPI Modular Monolith</bdi> في <bdi dir="ltr">backend/</bdi> — يغطي الوحدات: <bdi dir="ltr">identity, agriculture, marketplace, matching, ai_pricing, negotiation, transactions, logistics, reputation, sync, notifications, analytics</bdi>.</td></tr>
    <tr><td><strong>قاعدة البيانات</strong></td><td><bdi dir="ltr">backend/models/entities.py</bdi> — SQLAlchemy يغطي المخططات الـ 12 مع دعم <bdi dir="ltr">PostgreSQL + PostGIS</bdi> عبر <bdi dir="ltr">docker-compose.yml</bdi> وتبديل فوري إلى <bdi dir="ltr">SQLite</bdi> محلياً.</td></tr>
    <tr><td><strong>الواجهة الأمامية (<bdi dir="ltr">PWA</bdi>)</strong></td><td><bdi dir="ltr">frontend/</bdi> — واجهة عربية <bdi dir="ltr">RTL</bdi> افتراضية مع تبديل إنجليزي <bdi dir="ltr">LTR</bdi>، <bdi dir="ltr">Service Worker</bdi> (<bdi dir="ltr">sw.js</bdi>)، و<bdi dir="ltr">IndexedDB</bdi> مع قائمة مزامنة معلّقة (<bdi dir="ltr">db.js</bdi>).</td></tr>
    <tr><td><strong>الاختبارات الآلية</strong></td><td><bdi dir="ltr">backend/tests/test_platform.py</bdi> — تحققت <strong>6/6</strong> اختبارات <bdi dir="ltr">pytest</bdi> من العمولة 2%، الولايات الـ 18، منع التحويل الصامت، قواعد المطابقة والبيانات المفقودة، التسعير الإرشادي، التسوية الجزئية، حظر الوسيط من حسم النزاع، و<bdi dir="ltr">idempotency</bdi> للمدفوعات والمزامنة.</td></tr>
  </tbody>
</table>

<p style="margin-top:16px;font-size:8.8pt;color:#52635c;border-top:1px solid #d9e2de;padding-top:8px;text-align:center;">
  AGRI LINK SUDAN — الإصدار 1.0 • وثيقة معادة التنسيق بإخراج عربي سليم (<bdi dir="ltr">RTL</bdi>) وملحق تنفيذ برمجي
</p>
</body>
</html>
"""


def main():
    MD_PATH.write_text(generate_markdown(), encoding="utf-8")
    HTML_PATH.write_text(generate_html(), encoding="utf-8")
    cmd = [
        "google-chrome",
        "--headless",
        "--disable-gpu",
        "--no-sandbox",
        "--no-pdf-header-footer",
        f"--print-to-pdf={PDF_PATH}",
        HTML_PATH.as_uri(),
    ]
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        raise RuntimeError(f"Chrome PDF generation failed: {res.stderr}")
    print(f"Generated:\n  - {MD_PATH}\n  - {HTML_PATH}\n  - {PDF_PATH} ({PDF_PATH.stat().st_size} bytes)")


if __name__ == "__main__":
    main()
