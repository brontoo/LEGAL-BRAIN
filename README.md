# ⚖️ LEGAL-BRAIN — العقل القانوني الإماراتي

Visual preview: [isolated demo and private-preview access status](docs/platform-live-preview.md).
Demo mode is explicitly enabled with `NEXT_PUBLIC_LEGAL_BRAIN_DEMO=true` at build/run
time and is disabled by default. It never connects to a legal backend.

منصة عربية أولاً (Arabic-first) لتوليد المستندات القانونية الإماراتية **بأسلوب المحامي نفسه**.

الفكرة ليست الإجابة عن أسئلة قانونية عامة، بل استرجاع **سوابق المستخدم الشخصية** — عقوده،
إنذاراته، لوائحه، وكالاته، تشريعاته — ثم صياغة مستند جديد بنفس نبرته وهيكله ومفرداته.

---

## حالة المشروع والنشر

يحتوي المستودع على سجل المراحل وقائمة المتطلبات المتبقية، وتعليمات تشغيل نسخة محلية ببيانات اصطناعية. حالة نشر Vercel محجوبة إلى حين توافر الوصول والخدمات المعزولة.

[حالة المشروع](docs/enterprise-legal-os/PROJECT-STATE.md) · [دليل النشر](docs/deployment/README.md) · [المعاينة المحلية](docs/enterprise-legal-os/phase4d/README.md)

## ما الذي يفعله النظام

| العائلة المستندية | المصدر | جدول قاعدة المعرفة |
|---|---|---|
| تشريعات وأحكام | HTML من موقع التشريعات + PDF ممسوح (OCR) | `legal_documents` |
| مذكرات ولوائح | PDF / DOCX | `legal_drafts` |
| عقود واتفاقيات | PDF / DOCX | `legal_contracts` |
| إنذارات | PDF / DOCX | `legal_notices` |
| وكالات | PDF / DOCX | `legal_poa` |

يُقطَّع كل مستند إلى وحدات دلالية (مادة / بند / قسم / صلاحية)، تُحوَّل إلى متجهات
بعدد 1024 بُعداً بنموذج `intfloat/multilingual-e5-large`، وتُخزَّن في Supabase
(PostgreSQL + pgvector). ثم يسترجع وكيل LangGraph السوابق الأقرب دلالياً ويصوغ
المستند الجديد.

---

## المعمارية

```
Google Drive (5 مجلدات)
      │
      ▼  ① الاستيعاب — 6 سكربتات
 [ html / pdf / notices / contracts / drafts / poa ]_ingester.py
      │
      ▼  ② قاعدة المعرفة — Supabase + pgvector
 5 جداول + 5 دوال match_legal_*        ← schema.sql
      │
      ▼  ③ العقل — LangGraph ReAct
 legal_agent.py : Gemini + 5 أدوات RAG
      │
      ▼  ④ الواجهات
 main.py (FastAPI + SSE) ──> frontend/ (Next.js 16)
 app_chainlit.py (Chainlit) │ smart_office.py (سرب 3 وكلاء) │ ask_brain.py (CLI)
```

---

## المتطلبات

| المكوّن | الإصدار |
|---|---|
| Python | 3.11+ (طُوِّر على 3.14) |
| Node.js | 20.19+ أو 22.12+ (اختُبر على 24) |
| PostgreSQL | مع امتداد `vector` (Supabase يوفّره) |

**حزم نظام مطلوبة لمسار الـ OCR** (ليست حزم pip):

```bash
# Ubuntu / Debian
sudo apt install tesseract-ocr tesseract-ocr-ara poppler-utils

# macOS
brew install tesseract tesseract-lang poppler
```

للتحقق: `tesseract --list-langs` يجب أن تُظهر `ara`، و`pdftoppm -v` يجب أن يعمل.

---

## التثبيت

```bash
# ٠. ⚠️ على Linux / Codespaces: ثبّت torch نسخة CPU أولاً
#    بدونه يسحب torch حزمة CUDA بحجم 2.74 GB لا فائدة منها بلا GPU،
#    فيفشل التثبيت بـ "No space left on device".
pip install torch --index-url https://download.pytorch.org/whl/cpu

# ١. اعتماديات بايثون — تكفي لتشغيل الخادم وخطوط الاستيعاب
pip install -r requirements.txt

# ١-ب. اختياري: واجهة Chainlit + مزوّد Groq البديل
#      (لا يحتاجها main.py — تُثبَّت عند الحاجة إليها فقط)
pip install -r requirements-optional.txt

# ٢. متغيّرات البيئة
cp .env.example .env          # ثم املأ المفاتيح الفعلية

# ٣. اعتماد Google (للاستيعاب فقط، لا يلزم لتشغيل الخادم)
#    ضع ملف مفتاح حساب الخدمة باسم credentials.json في جذر المشروع

# ٤. بناء قاعدة المعرفة — نفّذ محتوى schema.sql داخل Supabase SQL Editor

# ٥. واجهة Next.js
cd frontend
cp .env.local.example .env.local
npm install
```

> **ملاحظة:** أول تشغيل يحمّل نموذج التضمين `intfloat/multilingual-e5-large` (~2.2 GB).

---

## التشغيل

### أمر واحد يشغّل الاثنين (موصى به)

```bash
./dev.sh
```

يشغّل الخادم الخلفي والواجهة معاً، ويعرض عنوانيهما، ويوقف **كليهما** عند `Ctrl+C`.

### أو يدوياً — كل واحد في طرفية

```bash
# الخادم الخلفي (FastAPI)
uvicorn main:app --reload --port 8000

# الواجهة الأمامية — في طرفية أخرى
cd frontend && npm run dev          # http://localhost:3000
```

### أوامر أخرى

```bash
# (اختياري) واجهة Chainlit
chainlit run app_chainlit.py

# (اختياري) تعبئة قاعدة المعرفة — عدّل معرّف المجلد في drive_folders.py أولاً
python notices_ingester.py
python contracts_ingester.py
```

---

## واجهة الـ API

| الطريقة | المسار | الوصف |
|---|---|---|
| `GET` | `/` | صفحة اختبار مستقلة للبثّ الحي (SSE) |
| `GET` | `/health` | فحص الصحة وجاهزية الأدوات |
| `POST` | `/generate` | توليد مستند ببثّ حيّ — تستخدمه واجهة Next.js |
| `POST` | `/chat` | محادثة بردّ JSON كامل |
| `POST` | `/revisions` | حفظ زوج (مسودّة ← نسخة المحامي) مع نسبة التعديل |
| `GET` | `/revisions/stats` | تقدّم تقليد الأسلوب: عدد الأزواج وتوزيع نسب التعديل |
| `GET` | `/archive/overview` | أرقام الأرشيف الحقيقية: مستندات ومقاطع لكل عائلة من الخمس |
| `GET` | `/archive/documents` | مستندات الأرشيف مجموعةً بالاسم — بحث وتصفية وسقف صفوف |

في وضع المؤسسات، يسمح وسيط FastAPI بالمسارات المعتمدة فقط، ويتحقق من جلسة المستخدم ونطاقه. فحص `/health` متاح دون جلسة. يحتفظ وضع التطوير المحلي بمسارات توافق قديمة.

> **ونقطتا الأرشيف تحتاجان القسم ١١ من `schema.sql`.** والسبب أنهما تحتاجان
> `count(distinct document_name)` و`group by`، **ولا يدعمهما PostgREST** —
> فالعمل يجري في دالّتَي SQL بدل تنزيل آلاف الصفوف وجمعها في بايثون.

**عقد البثّ (SSE) من `/generate`:**

```
data: {"type": "stage", "stage": "intake", "message": "جاري تحليل الطلب..."}
data: {"type": "stage", "stage": "legislation", "message": "جاري البحث في التشريعات..."}
data: {"type": "stage", "stage": "evidence", "message": "تم استرجاع السند..."}
data: {"type": "stage", "stage": "drafting", "message": "الفريق يصوغ المستند..."}
data: {"type": "stage", "stage": "verifying", "message": "مدقّق الأسانيد يراجع..."}
data: {"type": "citations", "report": {"summary": "...", "verified": [...]}}
data: {"type": "done",  "document": "إنذار قانوني\n\nالسيد/ ..."}
data: {"type": "error", "message": "..."}
```

**ولكل مرحلة حقلان:** `stage` مفتاح آلي ثابت، و`message` نصّ عربي يُعرض.
والفصل مقصود: الواجهة تقرّر **بالمفتاح** وتعرض **النصّ**. ولو رُبطت بالنصّ
لانكسر **مشهد المكتب** بصمت عند أول تعديل صياغة.

المفاتيح: `intake` · `evidence` · `drafting` · `verifying` · ومفاتيح الأدوات
الخمس: `legislation` و`drafts` و`contracts` و`notices` و`poa`.

مثال:

```bash
curl -N -X POST http://localhost:8000/generate \
  -H 'Content-Type: application/json' \
  -d '{"prompt":"مطالبة مالية 20,000 درهم عن فواتير غير مسددة","doc_type":"لائحة دعوى تجارية"}'
```

---

## متغيّرات البيئة

### الخادم (`.env`)

| المتغيّر | إلزامي | الوصف |
|---|---|---|
| `LEGAL_BRAIN_DATABASE_URL` | للنشر المتصل | اتصال بقاعدة معزولة بحساب تشغيل محدود الصلاحيات |
| `LEGAL_BRAIN_AUTH_ISSUER` و`LEGAL_BRAIN_AUTH_PUBLISHABLE_KEY` | للنشر المتصل | إعدادات مزوّد الهوية الاصطناعية |
| `LEGAL_BRAIN_INGRESS_KEY` | للنشر المتصل | مفتاح مشترك بين الخادمين، يُحفظ في مدير الأسرار |
| `SUPABASE_URL` و`SUPABASE_KEY` | للأرشيف القديم | إعدادات تُستخدم فقط عند اعتماد الأرشيف |
| `GOOGLE_API_KEY` و`GROQ_API_KEY` | اختياري | تُستخدم فقط عند اعتماد تشغيل مزوّد النموذج |
| `API_TOKEN` | اختياري محلياً | توافق قديم، ومعاينة المؤسسات تستخدم تسجيل الدخول |
| `PORT` و`ALLOWED_ORIGINS` و`MAX_HISTORY_TURNS` | اختياري | إعدادات تشغيل FastAPI |

### الواجهة (`frontend/.env.local`)

| المتغيّر | الوصف |
|---|---|
| `BACKEND_URL` | عنوان FastAPI **كما يراه خادم Next.js** (افتراضي `http://127.0.0.1:8000`) |
| `LEGAL_BRAIN_APP_ORIGIN` | أصل واجهة المعاينة المطابق لعنوانها المعتمد |
| `LEGAL_BRAIN_INGRESS_KEY` | مفتاح الخادم المشترك مع FastAPI |

> ⚠️ **لا بادئة `NEXT_PUBLIC_` في أيٍّ منهما، وهذا مقصود.**
> الواجهة لا تخاطب FastAPI مباشرة، بل تمرّ عبر الوسيط
> `frontend/app/api/[...path]/route.ts` الذي يضيف رمز المصادقة **من جهة الخادم**.
> ولو وُضع الرمز في متغيّر `NEXT_PUBLIC_` لكُشف في جافاسكربت المتصفح
> وأصبحت المصادقة بلا معنى.
>
> ونتيجة لذلك: **لا حاجة إلى CORS إطلاقاً** (المتصفح يخاطب نفس الأصل)،
> و**لا حاجة لجعل المنفذ 8000 عاماً** (الوصول كله من جهة الخادم).


---

## الأدوات المتاحة للوكيل

| الأداة | الغرض | دالة الـ SQL | العتبة |
|---|---|---|---|
| `search_uae_legislation` | التشريعات والأحكام | `match_legal_documents` | 0.75 |
| `search_drafting_style` | أسلوب المذكرات واللوائح | `match_legal_drafts` | 0.70 |
| `search_contract_clauses` | بنود العقود | `match_legal_contracts` | 0.70 |
| `search_legal_notices` | صيغ الإنذارات | `match_legal_notices` | 0.70 |
| `search_poa_clauses` | صلاحيات الوكالات | `match_legal_poa` | 0.70 |

عتبة التشريعات أعلى عمداً: الدقة القانونية لا تحتمل اجتهاداً.

---

## الاختبارات

```bash
cd legal-brain
python -m unittest discover -s tests -t . -v
```

> ⚠️ **لا تشغّل `python -m unittest discover` بلا معاملات من الجذر.**
> الاكتشاف الافتراضي يلتقط `test_groq.py` في الجذر — وهو يحتاج مفتاح Groq
> وشبكة، فيفشل ويسقط معه الاختبار كله. تحديد `-s tests` يحصره في مجلده.

### ما الذي يُختبر

| الملف | ما يغطّيه |
|---|---|
| `tests/test_citations.py` | تطبيع النصّ العربي · مطابقة الاقتباس · قراءة كتلة الأسانيد · الحكم على الاستشهادات · فحص أرقام المواد |
| `tests/test_legal_agent.py` | أدوات الاسترجاع الخمس · جامع الأدلة · عزل الطلبات المتزامنة · الموجّه · الإدماج الكامل |
| `tests/test_main.py` | المسارات والمصادقة · عقدة التحقّق · المسار الكامل عبر الوكيل · إطارات SSE · نقاط النهاية · حفظ التصحيحات · **عقد مشهد المكتب** |
| `tests/test_revisions.py` | تطبيع الفراغات · نسبة التعديل · `autojunk` · التصنيف · رفض التصحيح بلا تغيير · الإحصاء |
| `tests/fake_deps.py` | وحدات وهمية للتبعيات الثقيلة — ليُختبر الكود الحقيقي بلا تثبيت شيء |

**١٩٧ اختباراً تعمل في أقل من نصف ثانية** — بلا شبكة، وبلا مفتاح API، وبلا
نموذج تضمين، وبلا قاعدة بيانات.

السبب عملي لا أكاديمي: **الاختبار الذي يحتاج شبكة أو رصيداً لن يُشغَّل**، ومجموعة
اختبارات لا تُشغَّل أسوأ من عدمها لأنها تُوهم بالأمان. ولذلك كل ما يُختبر هنا
دوالّ نقية أو تُحجب تبعياته. أما ما يحتاج نموذجاً — جودة الصياغة ومطابقة أسلوب
المحامي — فمحلّه اختبارات منفصلة تُشغَّل يدوياً عند الطلب.

### كيف تُختبر أدوات الاسترجاع بلا Supabase

`tests/fake_deps.py` يُسجّل وحدات وهمية في `sys.modules` **قبل** استيراد
`legal_agent`، فيُحمَّل هو **حقيقياً** — بأدواته وموجّهه ومنطقه — بينما تُستبدل
الطبقة الخارجية وحدها. فلا torch ولا نموذج 2.2 GB ولا قاعدة بيانات.

وهذا يسمح بفحص لا يمكن فعله يدوياً: **أن كل أداة تنادي دالة RPC الصحيحة بنفس
العتبة ونفس الحدّ** — وهو بالضبط ما يُسقِطه جمع الأدوات الخمس في مسار واحد.

---

## عقد الاستشهاد — `citations.py`

**المشكلة:** الوكيل يكتب المسودّة، ولا شيء يتحقّق أن ما فيها من مواد موجود فعلاً
في أرشيفك. فمادة مؤلَّفة تمرّ صامتة إلى مستند يُسلَّم.

**الحلّ:** النموذج **يروي**، والخادم **يُقرّر**.

1. كل مقطع مسترجع يحمل مرجعاً قصيراً (`L1` للتشريعات · `C2` للعقود · `N1` للإنذارات).
2. يُطلب من النموذج أن يُرفق **اقتباساً حرفياً** لكل سند — لا رقم مادة.
3. `citations.py` **يتحقّق حتمياً** أن كل اقتباس موجود حرفياً في نصّ المقطع
   الذي رآه النموذج.
4. ويفحص كل رقم مادة في المتن: ما لم يظهر في أي مقطع مسترجَع = **بلا سند**.

**الفائدة:** مادة مؤلَّفة لا تستطيع إنتاج اقتباس حرفي موجود في أرشيفك.

صيغة الكتلة التي يُرفقها النموذج في آخر المستند:

```
[[الأسانيد]]
L1 :: الغرامة سبعون درهماً عن كل يوم تأخير
C2 :: مدة الإخطار ثلاثون يوماً
[[/الأسانيد]]
```

ويُحذف هذه الكتلة `strip_citations_block()` قبل النسخ إلى Word، فلا يظهر في
المستند النهائي إلا المتن.

> **⚠️ حدود الفحص بصراحة:** التحقّق يمنع **التأليف**، ولا يمنع **سوء التطبيق**.
> فمادة موجودة في الأرشيف قد تكون غير منطبقة على الواقعة — وهذا حكم قانوني لا
> يحسمه كود. الفحص يجعل الأسانيد مرئية وقابلة للتتبّع، والقرار يبقى للمحامي.

### تشغيل التحقّق — جامع الأدلة

التحقّق يحتاج أن نعرف **ما أُعطي للنموذج** في هذه الجولة. وهذا ما يفعله
`collect_evidence`:

```python
from legal_agent import agent, collect_evidence, SYSTEM_PROMPT_CITED
from citations import parse_citations, verify_citations, strip_citations_block

with collect_evidence() as collected:
    final = ""
    for event in agent.stream({"messages": messages}):
        final = event["messages"][-1].content or final

parsed = parse_citations(final)
outcome = verify_citations(parsed.citations, collected.evidence)

print(outcome.summary())          # «موثَّق: 2 · مرفوض: 1 من 3.»
print(strip_citations_block(final))   # المستند نظيف للنسخ إلى Word
```

**ثلاث دقائق تصميمية في هذا المثال:**

| # | التفصيل |
|---|---|
**١** | `SYSTEM_PROMPT_CITED` لا `SYSTEM_PROMPT` — قواعد التوثيق تُضاف فقط حيث يوجد جامع يتحقّق فعلاً |
**٢** | الجامع **سياق** (`with`) لا دالّة تُستدعى وتُنسى: لو بقي مفتوحاً لتسرّبت أدلّته إلى الجولة التالية |
**٣** | `strip_citations_block` قبل العرض أو النسخ — فكتلة الأسانيد ليست جزءاً من المستند |

**⚠️ ولماذا `ContextVar` لا متغيّر عام؟** لأن `main.py` يُشغّل الوكيل في **خيط
منفصل لكل طلب**. والمتغيّر العام يخلط أدلّة الطلبات المتزامنة، فيُقبل استشهاد
مسودّة بمقطع من مسودّة أخرى — وهو خطأ يمرّ بصمت لأنه يبدو تحقّقاً ناجحاً.
وهناك اختبار مخصّص لهذا (`test_two_threads_do_not_share_evidence`).

### عقد البثّ — إطار جديد: `citations`

بعد ربط التحقّق بـ `/generate`، صار البثّ يُرسل ثلاثة أنواع من الإطارات:

```jsonc
{"type": "stage",     "message": "جاري البحث..."}
{"type": "citations", "report": { /* تقرير الأسانيد */ }}
{"type": "done",      "document": "المستند نظيفاً بلا كتلة الأسانيد"}
```

**و`citations` يصل قبل `done`** عمداً: فتكون الأسانيد جاهزة في الواجهة لحظة
عرض المستند لا بعده.

وشكل التقرير:

| الحقل | المعنى |
|---|---|
| `verified[]` | أسانيد ثبت أنها منقولة حرفياً — بالمرجع واسم المستند والاقتباس ودرجة التشابه |
| `rejected[]` | أسانيد رُفضت — **مع سببها بالعربية** |
| `unbacked_articles[]` | مواد ذُكرت في المتن ولم ترد في أي مقطع مسترجَع |
| `malformed_lines[]` | أسطر أسانيد لم تُقرأ — سند ضائع يُعرَض لا يُسقَط |
| `has_evidence` | هل نجا سند واحد على الأقل |
| `summary` | سطر عربي موجز للعرض |

> **ونقطة أمنية في الواجهة:** كل نصّ من النموذج يُعرض كمحتوى React عادي، **ولا
> `dangerouslySetInnerHTML` في المشروع**. السبب أن الاقتباسات تأتي من مخرج
> النموذج، وإدراجها كـ HTML يجعلها قابلة للحقن.

**و`/chat`** صار يُرجع الحقل `citations` مع `response` — إضافة لا كسر للعقود
السابقة، واختبار يفحصها.

### صفحة الاختبار المدمجة

`GET /` تعرض الأسانيد أيضاً: الأخضر لما ثبت، والأحمر لما رُفض بسببه،
والكهرماني لما ذُكر بلا سند. مفيدة لتشخيص التحقّق بمعزل عن واجهة Next.js.

---

## جمع تصحيحاتك — `revisions.py`

**المشكلة:** الهدف المُعلَن أن يكتب الوكيل **بأسلوبك**. لكن تقليد الأسلوب يحتاج
مادة خام: أزواج (ما كتبه النموذج ← ما اعتمدتَه فعلاً). وكل تصحيح في Word **يضيع**
إن لم يُسجَّل، فيبقى الأسلوب في الموجّه تخميناً لا تعلّماً.

**الحلّ:** زرّ «عدّل واحفظ نسختك» بعد كل مسودّة. يُخزَّن الزوج مع **نسبة
التعديل**، وهي مفيدة لثلاثة أمور لا لقياس الجودة وحده:

| الفائدة | التفصيل |
|---|---|
| **مؤشّر جودة فوري** | مسودّة تُعدّلها ٨٠٪ أسوأ من أخرى تُعدّلها ٥٪ — بلا استبيان ولا تخمين |
| **ترتيب الأمثلة لاحقاً** | الأكثر تعديلاً هي الأغنى بالدروس عن أسلوبك |
| **قياس تقدّم** | «٢٠٠ زوج» رقم يُتابع، بخلاف «تحسين الأسلوب» الذي لا يُقاس |

### ⚠️ وهذا الجدول ليس جزءاً من قاعدة المعرفة

**ولا عمود `embedding` فيه — عن قصد.** والسبب أهمّ من الميزة نفسها:

> المسودّة المولَّدة قد تحوي **مادة مؤلَّفة**. ولو دُمجت في الاسترجاع، لعادت في
> جولة لاحقة كـ«سياق موثوق» — **فتصير الهلوسة حقيقة مؤرشفة**. وهي أسوأ من
> الهلوسة العابرة، لأنها تترسّخ وتتكرّر.

**المبدأ: الحقيقة ما قاله المحامي، لا ما قاله النموذج.** وفيه اختبار يحمي هذا
القرار تحديداً (`test_stored_row_has_no_embedding`).

### قياسان دقيقان — وسبب كلٍّ منهما

**١) المقارنة على الكلمات لا المحارف.** «١٢٪ من الكلمات تغيّرت» مفهومة للمحامي؛
«٣٪ من المحارف» لا يعرف كيف يترجمها.

**٢) `autojunk=False` في `difflib`.** الافتراضي يعتبر الكلمات الشائعة في
المتتاليات الطويلة «نفايات» ويستبعدها من المقارنة. والنصّ القانوني العربي
**مليء** بكلمات متكرّرة («المادة»، «على»، «من»، «التي»)، فكانت النتيجة نسبة
تعديل **مضخّمة بصمت**: «تعديل ٤٠٪» على مسودّة لم تتغيّر فيها إلا كلمة واحدة.
وفيه اختبار يمنع عودة ذلك.

### وما لا يُقاس

> نسبة التعديل تقيس **الكمّ لا الجودة**. نسبة منخفضة تعني «شابه أسلوبك»، لا
> «صحيح قانوناً». وقد تكون مسودّة قريبة من أسلوبك وفيها مادة مؤلَّفة.
> فالتحقّق من الأسانيد منفصل عن هذا القياس، ولا يُغني أحدُهما عن الآخر.

### ولا تُحفظ مسودّة بلا تغيير

`build_revision` يرفض ثلاث حالات، ولكلٍّ سبب مكتوب: مسودّة فارغة، نسخة فارغة،
**وتصحيح بلا أي فرق**. والثالث مهمّ: لو حُفظ لضخّم العدّاد بلا فائدة، فأوهم
المكتب أنه جمع ٢٠٠ زوج لتقليد أسلوبه وهو لم يجمع شيئاً.

---

## مشهد المكتب — `frontend/components/office-scene.tsx`

أثناء الصياغة يُعرض **فريق يعمل فعلاً**: كل شخص على مكتبه، واسمه ومهمته تحته،
ولمن يعمل شاشة مضيئة وحركة وهالة، ولمن ينتظر فنجان قهوة. وبعد الانتهاء يظهر
المستند، ويُعرض تحته **من عمل عليه فعلاً**.

### ⚠️ والأهم: ليس رسوماً متحركة تجميلية

كل شخصية مرتبطة بمفتاح مرحلة **حقيقي** يبثّه الخادم. فإن لم تُستدعَ أداة
الوكالات مثلاً، **تبقى ليلى على قهوتها** — ولا يُوهم المشهد بأنها عملت.

> ولو حُرِّك المشهد بمؤقّت زمني لصار **مسرحاً يخفي ما يجري فعلاً** — وهو النمط
> المضادّ نفسه الذي رأيناه في مشروع «محاكاة التفاوض»: قيود مكتوبة في الموجّه
> ولا فحص واحد في الكود.

### الفريق — خمسة بأسمائهم في النظام

**والأسماء ليست من عندي:** هي موجودة في `smart_office.py` و`office_test.py`،
وقد اخترعتُ سابقاً تسعة أسماء فرفضها صاحب المكتب. والصحيح هو:

| المفتاح | الاسم | المهمة | المصدر |
|---|---|---|---|
| `library` | **أمين المكتبة** | البحث في الأرشيف — يستقبل الطلب ويجمع الأسانيد | `smart_office.py:68` |
| `drafter` | **مُسوَدَّة أفندي** | وكيل الصياغة | `smart_office.py:129` |
| `inspector` | **المفتش ثُغرة** | المدقق القانوني | `smart_office.py:130` |
| `polisher` | **سيبويه المُكشّر** | المدقق اللغوي | `smart_office.py:131` |
| `sealer` | **المعلم أبو الختم** | الاعتماد والختم | `office_test.py:45` |

**وثلاثة منهم نكات كاملة:** مفتش اسمه «**ثُغرة**»، وعالم نحو أسطوري اسمه
سيبويه ووجهه «**مُكشّر**» أبداً، ومن لا يُعتمد المستند إلا بـ«**ختمه**».

#### ⚠️ وهؤلاء لم يكونوا يعملون في الموقع

الأسماء في `smart_office.py` — وهو **سكربت مستقلّ لا يستدعيه `/generate`**.
فـ«المفتش ثُغرة» و«سيبويه المُكشّر» **لم يراجعا مستنداً واحداً** أنتجه الموقع.

وقد مُنحا عملاً حقيقياً في المسار الفعلي:

| من | عمله الآن | الأداة |
|---|---|---|
**المفتش ثُغرة** | التحقّق من الأسانيد | `citations.py` |
**سيبويه المُكشّر** | التدقيق اللغوي | `language_audit.py` |

**وكلاهما فحص حتمي لا نموذج** — على المبدأ نفسه: النموذج يروي والخادم يُقرّر.

### ما يفحصه سيبويه

| الفحص | الخطورة | لماذا |
|---|---|---|
مخلفات Markdown (`**` · `###` · `>`) | **خطأ** | **عيب وقع في هذا المشروع فعلاً** — ظهرت علامات حرفية في مستند مولَّد، والمستند يُنسخ إلى Word |
افتتاح حواري («بالتأكيد، إليك…») | **خطأ** | الموجّه يمنع المقدمات، وهذا عيب لا ذوق |
فراغ في المستند (`[..]` · `[الاسم]` · `XXX` · `___`) | ملاحظة | **ملاحظة لا خطأً** — النموذج لا يعرف اسم الطرف ولا التوقيع، فتركه فراغاً **هو الصواب**. ويبقى جديراً بالتذكير قبل الإرسال |
كلمات لاتينية | ملاحظة | أسماء الشركات مشروعة — تُعرَض ليقرّر المحامي |
أسطر مكرّرة | ملاحظة | أثر لصق مزدوج |

> **وحدّه بصراحة:** فحص **شكلي**. يمنع عيوب الصياغة والتحرير ولا يحكم على القيمة
> القانونية. وقد يكون مستند سليم التنسيق تماماً وهو خطأ قانوناً — ولذلك هو
> منفصل عن التحقّق من الأسانيد ولا يُغني عنه.

> ⚠️ **وحدّ ثانٍ تعلّمناه من تشغيل حقيقي:** **الخطأ يمنع التسليم، والملاحظة لا
> تمنعه — والحدّ بينهما لا يُوضع بالحدس.**
>
> أول تشغيل حقيقي أنتج إنذاراً فيه `الاسم والصفة [..]` و`التوقيع: [..]`،
> **فوسمته الأداة أحد عشر خطأً أحمر — والمستند سليم.** ولو بقي ذلك لَما قرأ
> المحامي التقرير بعد يومين، **ولضاع معه عيب Markdown الحقيقي حين يظهر**.
> **فأداة تُنذر دائماً لا تُنذر أبداً.**
>
> والتمييز الذي جرّبناه أولاً — «فراغ مجرّد مشروع، وحقل مسمّى خطأ» — **لم
> يصمد**: فالنموذج لا يعرف الاسم في الحالتين. والفرق الحقيقي في **هل كانت
> المعلومة متاحة في الموجز**، وذلك لا يعرفه هذا الفحص. فلا يُدّعى.

**والأسماء استعارة لا أكثر:** لا وكلاء منفصلون في الخادم — وكيل واحد وأدوات
خمس، وأداتا فحص حتميتان. والشخصيات تمثيل بصري لمفاتيح مراحل حقيقية.

### صور الفريق (اختيارية)

المشهد يعمل بالأيقونات بلا أي صورة. وإن أردت وجوهاً مولَّدة، فالموجّهات الجاهزة
في **[agent-art-prompts.md](agent-art-prompts.md)** — تسعة موجّهات إنجليزية
بأسلوب موحّد، مع موجّه سلبي وإعدادات تقنية وطريقة «ورقة الشخصيات» التي تضمن
اتّساق التسعة.

**ولا تحتاج أي تعديل برمجي:** أَسقِط الصور في `frontend/public/agents/`
بأسماء المفاتيح (`intake.png` · `legislation.png` …) وستظهر تلقائياً. ومن لا
صورة له **يرجع إلى أيقونته بصمت**.

### واختبار يعبر حدّ اللغتين

`TestOfficeSceneContract` في `tests/test_main.py` يقرأ **ملف TSX** ويتحقّق أن:

- كل مرحلة يبثّها الخادم لها شخصية في المشهد
- ولا شخصية بمفتاح لا يبثّه الخادم

**والسبب أن العطب الذي يمنعه صامت تماماً:** لو أُضيفت مرحلة في `main.py` ولم
تُضف شخصيتها، لما ظهر خطأ — تبقى الشخصية نائمة أبداً ولا يلاحظ أحد. وهو النوع
نفسه من الانحراف الصامت الذي أصلحناه في الأدوات الخمس.

ويُفحص أيضاً أن المشهد **لا يستخدم خصائص فيزيائية** (`ml-`، `left-`) — فالتطبيق
RTL بالكامل، والخاصية الفيزيائية تُنتج الفراغ في الجهة الخطأ.

---

## المساحة على القرص (Codespaces)

**القاعدة أولاً:** المستودع نفسه لا يستهلك شيئاً.

| البند | الحجم |
|---|---|
المستودع كاملاً (١١٧ ملفاً) | **١.٩ ميغابايت** |
`.git` كاملاً | ١.٨ ميغابايت |
أكبر ملف | `package-lock.json` — ٣٦٨ كيلوبايت |

فـ**كل** ما يستهلك المساحة **قابل لإعادة البناء**، والمشكلة إدارة مخزونات لا
تصغير مستودع.

### ما يستهلك المساحة فعلاً

> ⚠️ **والقياس الحقيقي جاء مخالفاً للتوقّع.** أكبر استهلاك لم يكن `node_modules`
> ولا مخزون Turbopack، بل **ثلاث بيئات بايثون افتراضية في مستودع واحد — ١٠.٨ غ.ب**:
>
> ```
> .venv       5.1 GB   ← إضافة Python في VS Code تُنشئها تلقائياً
> .venv-1      29 MB   ← أثر محاولة ثانية للإضافة نفسها
> legal_env   5.7 GB   ← أُنشئت يدوياً
> ```
>
> **وكل بيئة تحمل نسختها من حزمة CUDA (٢.٧ غ.ب)** — فالثلاث تُضاعف الهدر ثلاث مرات.
> **والحلّ: بيئة واحدة عاملة، والباقي يُحذف.**

| # | البند | الحجم التقريبي | الحكم |
|---|---|---|---|
**١** | **بيئات بايثون المكرّرة** | **حتى ١٠.٨ غ.ب** | ❌ **أكبر هدر — بيئة واحدة تكفي** |
٢ | **`torch` بنسخة CUDA** + `nvidia-*` | **حتى ٣.٣ غ.ب في كل بيئة** | ❌ **مهدور تماماً بلا GPU** |
٣ | `node_modules` | ~١ غ.ب وأكثر | لازم |
٤ | نموذج التضمين `multilingual-e5-large` | ~٢.٢ غ.ب | لازم للاسترجاع |
٥ | **مخزون Turbopack** `.next/dev/cache` | **ينمو بلا سقف** | ⚠️ أُصلح في الإعداد |
٦ | `pip cache` · `npm cache` | مئات الم.ب | قابل للمسح |

### ٠) احذف البيئات المكرّرة — أكبر مكسب منفرد

```bash
# ① حدّد العاملة فعلاً — هذا ما يستخدمه الخادم
python -c 'import sys; print(sys.prefix)'
which uvicorn pip

# ② ثم احذف ما ليس عاملاً
rm -rf legal_env
```

**و`./scripts/reclaim-space.sh` يعرض البيئات كلها وأحجامها** — **ولا يحذفها آلياً عن
قصد**، لأن حذف العاملة يُعطّل الخادم فوراً، والأداة للاستعادة لا للتكسير.

**و`.gitignore` يحميها الآن كلها** (`.venv*` و`legal_env/`) — **وكان `legal_env/`
غير مستثنى**، فأي `git add -A` كان سيحاول رفع **٥.٧ غ.ب** إلى GitHub.

### ١) السبب الجذري — أُصلح في الإعداد

```ts
// frontend/next.config.ts
experimental: {
  turbopackFileSystemCacheForDev: false,
}
```

**`true` هو الافتراضي في Next 16**، والمخزون **ينمو ولا يُنقّى** حتى يمتلئ
القرص — وقد حدث:

```
failed to write to `…/.next/dev/cache/turbopack/…/00000184.sst`
No space left on device (os error 28)
FATAL: An unexpected Turbopack error occurred.
```

**والكلفة أقلّ من الفائدة:** التطبيق تسع صفحات، وTurbopack يعلن
`✓ Ready in 456ms` — فإعادة البناء من الصفر **أرخص من أن يمتلئ القرص أثناء
العمل**. ومخزون **البناء** بقي مفعّلاً لأن Vercel تحفظه فتُسرّع النشر.

> المصدر: [وثيقة Next.js الرسمية](https://nextjs.org/docs/app/api-reference/config/next-config-js/turbopackFileSystemCache) — والخيار متاح منذ `v16.0.0`.

### ٢) استعادة المساحة الآن

```bash
./scripts/reclaim-space.sh          # الأمين: مخزونات تُبنى من جديد فوراً
./scripts/reclaim-space.sh --deep   # ومعها .next كاملاً (إعادة بناء أطول)
```

**ولا يُحذف فيه شيء لا يُعاد بناؤه** — لا `.env` ولا `node_modules` ولا النموذج.

### ٣) و`dev.sh` يفحص قبل التشغيل

```bash
MIN_FREE_MB=2048 ./dev.sh     # الافتراضي: تنظيف تلقائي تحت ٢ غ.ب
```

**حزام ثانٍ** بعد إصلاح الإعداد: لبيانات قديمة، ولبناء الإنتاج، ولكل ما لم
نتوقّعه.

### ٤) وأكبر خطر متبقٍّ: `torch` بنسخة CUDA

```bash
bash scripts/setup-python.sh
```

**يُثبّت نسخة CPU (~٢٠٠ م.ب) قبل باقي الاعتماديات**، فلا يسحب pip حزمة CUDA
بحجم **٢.٧ غ.ب** لا تُستخدم بلا GPU. **والترتيب إلزامي** — العكس لا يعمل لأن
`requirements.txt` يسحب torch بنسخته الافتراضية قبل أن نتمكّن من اعتراضه.

**وللتحقّق:**
```bash
python -c "import torch; print(torch.__version__)"   # يجب أن تنتهي بـ +cpu
pip list | grep -ci '^nvidia-'                        # يجب أن يكون صفراً
```

### ٥) وإن ضاق القرص رغم ذلك

| # | الحل |
|---|---|
١ | **كبّر قرص Codespace** — من إعدادات الجهاز، غيّر نوع الآلة |
٢ | **أعد بناء الحاوية** — Command Palette ← `Rebuild Container` |
٣ | **امسح النموذج** (~٢.٢ غ.ب): `rm -rf ~/.cache/huggingface` — يُنزَّل عند أول استرجاع |

---

## حلّ المشكلات

| العرض | السبب المرجّح |
|---|---|
| الخادم لا يبدأ / `create_client` يفشل | `.env` ناقص أو غير مُحمَّل |
| «لا توجد نصوص مطابقة» دائماً | سكربتات الاستيعاب لم تُشغَّل، أو `schema.sql` لم يُنفَّذ |
| `match_legal_* does not exist` | لم تُنفَّذ دوال الـ RPC في `schema.sql` |
| الواجهة تبقى في شاشة التحميل | تأكد أن الخادم يعمل؛ والوسيط يعرض عنوانه الحقيقي في رسالة الخطأ |
| الواجهة تقول «تعذّر الوصول إلى خادم FastAPI» | الخادم متوقف — شغّل `./dev.sh` |
| `401 مصادقة مطلوبة` | تحقق من تسجيل الدخول ومن صلاحية الجلسة |
| خطأ CORS في المتصفح | أضف عنوان الواجهة إلى `ALLOWED_ORIGINS` في `.env` |
| `tesseract` يفشل | حزمة اللغة العربية `ara` غير مثبَّتة |
| OCR ينتج نصاً مشوّهاً | ملف PDF صوري بجودة منخفضة، أو حزمة `ara` مفقودة |

---

## الفجوات المعروفة

**أُصلحت مؤخراً:**
- ✅ **معرّفات مجلدات Drive** انتقلت إلى `drive_folders.py` — مصدر واحد بدل سبعة
  ملفات، مع إمكانية التجاوز من متغيّرات البيئة (`DRIVE_FOLDER_*`).
- ✅ **`ingest_documents.py`** — استُبدل `flow.run_console()` المُزال من
  `google-auth-oauthlib` 1.x بـ `run_local_server`، وأُضيف فحص منع التكرار
  الذي كان **غائباً فيه وحده** (كان تشغيله مرتين يُضاعف كل التشريعات).
- ✅ **التحميل الثقيل عند الاستيراد** — `legal_agent.py` صار يُهيّئ النموذج
  واتصال Supabase **عند أول استخدام** بدل الاستيراد، مع رسالة واضحة عند نقص
  متغيّرات البيئة. إقلاع الخادم لم يعد ينتظر تحميل 2.2 GB.
- ✅ **تسريب المفتاح** في `smart_office.py` — أُزيل طبع أول 10 أحرف من مفتاح
  Gemini، وصار فحص وجوده **قبل** استخدامه (كان ينهار بـ `TypeError`).
- ✅ `server.py` حُذف (نسخة مكررة حرفياً من `main.py`).
- ✅ **مصادقة المؤسسات** — يتحقق وسيط Next.js وFastAPI من الجلسة والنطاق، وتطبق قاعدة البيانات صلاحيات السجلات.
- ✅ **أول شبكة اختبارات** — `tests/` بـ **١٩٧ اختباراً حتمياً** تعمل بلا شبكة
  ولا رصيد ولا تثبيت شيء. وستُضاف إليها اختبارات مع كل تغيير.
- ✅ **الأدوات الخمس في مسار واحد** — كانت نسخاً شبه حرفية، وقد كلّف التكرار
  خطأً فعلياً (سقوط أداة التشريعات من نسخة موجّه واحدة). الآن جدول إعداد
  واحد ومسار واحد، فتحذير «انحراف أداة عن أخواتها» صار مستحيلاً.
- ✅ **الأدوات تُرقّم مصادرها** — كل مقطع مسترجَع يحمل مرجعاً (`L1`، `C2` …)
  ويُسجَّل في جامع الأدلة للجولة، فيصير التحقّق ممكناً.
- ✅ **إصلاح اقتطاع كان يُسقط مقاطع كاملة** — كان السقف 1800 محرفاً على
  **مجموع** المقاطع، فمقطع طويل يستهلك الميزانية وتُسقَط التي تليه. صار
  السقف لكل مقطع.
- ✅ **🔒 الحلقة مغلقة: التحقّق من الأسانيد** — `/generate` يفتح جامع أدلة،
  ويتحقّق حتمياً من كل سند، **ويبثّ التقرير**، ويعرض المستند **بلا كتلة
  الأسانيد**. والواجهة تُظهر ما ثبت وما رُفض ولماذا، وما ذُكر من مواد بلا سند.
- ✅ **جمع تصحيحات المحامي** — زوج (ما كتبه النموذج ← ما اعتمده) يُحفظ مع
  **نسبة تعديل**، وهي مؤشّر جودة فوري ومادة خام لتقليد الأسلوب.

**ما يلزم لتشغيل جمع التصحيحات — مرة واحدة:**

```sql
-- Supabase Dashboard → SQL Editor → انسخ القسم ١٠ من schema.sql → Run
```

وستُرفض المحاولة برسالة صريحة تسمّي القسم إن لم يُنفَّذ بعد، فلا خطأ غامض.

**لا تزال قائمة:**

- **التغطية الاختبارية جزئية** — `citations.py` و`legal_agent.py` و`main.py`
  و`revisions.py` مُختبَرون. الباقي (السكربتات السبعة، `smart_office.py`،
  `app_chainlit.py`) بلا اختبارات بعد.
- **التصحيحات تُجمَع ولا تُستعمل بعد** — الجمع سبق الاستعمال عن قصد: كل تصحيح
  لا يُسجَّل يضيع، فالبيانات هي المقيّد. أما تغذية الموجّه بالأمثلة منها
  (few-shot) فتتطلّب حجمًا كافيًا أولاً.
- **`vercel.json` لا يعمل** — يوجّه كل المسارات إلى خدمة FastAPI، وهي لا
  يمكن رفعها على Vercel أصلاً (حدّ الحزمة 500 MB مقابل `torch` ~800 MB
  ونموذج 2.2 GB، وحدّ التنفيذ 60 ثانية في خطة Hobby).
- **بيانات الواجهة وهمية** في لوحة القيادة والمكتبة (لا تتصل بالـ backend بعد)،
  واللوحة تذكر «Qdrant» بينما المخزن الفعلي هو Supabase/pgvector.
- **`Select`** مبني ولم يُستخدم؛ `InputGroup` صار مستخدماً في صفحة المكتبة.
- **`legal_contracts`** قد يحوي مقاطع مكرّرة من تشغيلات سابقة (قبل إصلاح فحص
  منع التكرار).


---

## ⚠️ الأمان

`.env` و`credentials.json` و`token.pickle` مُستثناة من git — لا ترفعها أبداً.
إن كانت `SUPABASE_KEY` هي `service_role` فهي تتجاوز RLS وتملك صلاحية كاملة على القاعدة:
لا تضعها في أي متغيّر يبدأ بـ `NEXT_PUBLIC_` ولا تُرسلها إلى المتصفح.

### قبل إتاحة المعاينة المستضافة

1. اربط تسجيل الدخول بموفّر هوية اصطناعي معتمد واضبط متغيّرات الخادمين في مدير الأسرار.
2. تحقق من RLS ومنع المستخدم من الوصول إلى كيانات ووثائق خارج نطاقه.
3. فعّل حماية المعاينة وراجع إجراءات تدوير أي مفتاح ظهر في سجل أو لقطة شاشة أو محادثة.

[قائمة التحقق الأمني](docs/deployment/deployment-security.md)

---

## الترخيص

مشروع خاص — جميع الحقوق محفوظة.

## Optional Legal Skills Framework (Phase 1)

The five local UAE legal playbooks are disabled by default
(`ENABLE_LEGAL_SKILLS=false`). See [architecture, API, activation and developer
guide](docs/legal-skills.md), [license/provenance review](docs/skills-provenance.md),
and [compatibility and validation report](docs/skills-phase1-report.md).

Phase 1.5 adds production authentication guards, licensed local fonts, frontend
validation fixes and bilingual acceptance tests. See the
[stabilization report](docs/skills-phase1-5-report.md) and
[production configuration requirements](docs/skills-production-readiness.md).

## Optional hybrid legal retrieval (Phase 2A)

`ENABLE_HYBRID_LEGAL_RETRIEVAL=false` preserves legacy vector retrieval and remains
independent of legal skills. See [architecture/configuration](docs/hybrid-retrieval-architecture.md),
[manual migration/rollback](docs/hybrid-retrieval-migration.md),
[measured synthetic benchmark](docs/hybrid-retrieval-benchmark.md),
[legal safeguards](docs/hybrid-retrieval-legal-safeguards.md),
[acceptance matrix](docs/hybrid-retrieval-acceptance.md), and
[completion report](docs/phase2a-completion-report.md).

## Phase 2B: Clause intelligence

Optional, default-off analysis of explicitly supplied document text is available
through the authenticated `/api/analyze/clauses` server proxy. It preserves exact
source spans and returns extraction candidates, evidence gaps and pending human
review. It does not approve enforceability or signature.

See [architecture/API](docs/phase2b-architecture.md),
[taxonomy](docs/phase2b-clause-taxonomy.md),
[evidence safeguards](docs/phase2b-evidence-reasoning.md),
[measured benchmark](docs/phase2b-benchmark.md),
[acceptance](docs/phase2b-acceptance.md) and
[completion report](docs/phase2b-completion-report.md).

## Phase 2C: Optional semantic-role hardening

`ENABLE_CLAUSE_ROLE_V2=false` preserves Phase 2B extraction. Opt-in roles add exact
field evidence, bilingual negation/condition handling and conservative alignment
without legal or signature approval. The existing API/schema/proxy remains.

See [architecture](docs/phase2c-architecture.md),
[role metrics](docs/phase2c-semantic-role-evaluation.md),
[bilingual benchmark](docs/phase2c-bilingual-benchmark.md),
[lawyer protocol](docs/phase2c-lawyer-review-protocol.md),
[live validation blockers](docs/phase2c-live-validation.md),
[security/performance](docs/phase2c-security-performance.md),
[acceptance](docs/phase2c-acceptance.md) and
[completion report](docs/phase2c-completion-report.md).

## Phase 2D: Validation integrity and targeted corrections

The Phase 2C A/B packet is retired for blinded review because its key was committed;
history was not purged. New reviewer material and keys must stay outside Git.
`ENABLE_CLAUSE_PRECISION_V3=false` preserves current extraction defaults and requires
role_v2 for opt-in identity/action/object corrections.

See [architecture](docs/phase2d-architecture.md), [blinding security](docs/phase2d-blinded-evaluation-security.md),
[accuracy](docs/phase2d-beneficiary-and-arabic-accuracy.md), [held-out evaluation](docs/phase2d-held-out-evaluation.md),
[lawyer assessment](docs/phase2d-lawyer-assessment.md), [live harnesses](docs/phase2d-live-integration.md),
[privacy/auth audit](docs/phase2d-privacy-authentication.md), [performance](docs/phase2d-performance.md),
[acceptance](docs/phase2d-acceptance.md) and [completion](docs/phase2d-completion-report.md).
