"""Versioned assembly of approved-in-scope fields into fictional template structures."""

from .domain import Block, Draft
from . import firm_templates as firm

GROUPS = {
    "litigation": [
        ("claim", "Statement of claim", "صحيفة دعوى"), ("defence", "Defence memorandum", "مذكرة دفاع"),
        ("reply", "Reply memorandum", "مذكرة ردّ"), ("counterclaim", "Counterclaim", "دعوى متقابلة"),
        ("appeal", "Appeal memorandum", "مذكرة استئناف"), ("cassation", "Cassation memorandum", "مذكرة طعن بالنقض"),
        ("execution", "Execution application", "طلب تنفيذ"), ("execution_objection", "Execution objection", "إشكال في التنفيذ"),
        ("settlement_submission", "Settlement submission", "طلب إثبات تسوية"), ("bail", "Bail application", "طلب إخلاء سبيل"),
        ("mercy", "Mercy application", "طلب استرحام"),
    ],
    "contract": [
        ("nda", "Non-disclosure agreement", "اتفاقية عدم إفصاح"), ("commercial", "Commercial agreement", "اتفاقية تجارية"),
        ("brokerage", "Brokerage agreement", "اتفاقية وساطة"), ("referral", "Referral agreement", "اتفاقية إحالة"),
        ("lease", "Lease agreement", "عقد إيجار"), ("service", "Service agreement", "اتفاقية خدمات"),
        ("settlement", "Settlement agreement", "اتفاقية تسوية"), ("undertaking", "Undertaking", "تعهد"),
        ("amendment", "Contract amendment", "ملحق تعديل عقد"), ("termination", "Termination agreement", "اتفاقية إنهاء"),
    ],
    "corporate": [
        ("board", "Board resolution", "قرار مجلس الإدارة"), ("shareholder", "Shareholder resolution", "قرار الشركاء"),
        ("memorandum_amendment", "Constitution amendment", "تعديل عقد التأسيس"),
        ("corporate_undertaking", "Corporate undertaking", "تعهد مؤسسي"), ("authorization", "Authorization", "تفويض"),
        ("power_of_attorney", "Power of attorney draft", "مسودّة وكالة"), ("corporate_letter", "Corporate correspondence", "مراسلة مؤسسية"),
    ],
    "advisory": [
        ("opinion", "Legal opinion", "رأي قانوني"), ("risk", "Legal risk assessment", "تقييم مخاطر قانونية"),
        ("research", "Legal research memorandum", "مذكرة بحث قانوني"), ("notice", "Legal notice", "إنذار قانوني"),
        ("demand", "Demand letter", "خطاب مطالبة"), ("response", "Formal response", "رد رسمي"),
        ("briefing", "Management briefing", "إحاطة للإدارة"), ("counsel", "External counsel instructions", "تعليمات للمحامي الخارجي"),
    ],
}

SECTIONS = {
    "litigation": [("Procedural background", "الخلفية الإجرائية"), ("Facts and evidence", "الوقائع والأدلة"),
                   ("Submissions", "الدفوع والأسانيد"), ("Relief requested", "الطلبات")],
    "contract": [("Parties and capacity", "الأطراف والصفة"), ("Definitions and scope", "التعريفات والنطاق"),
                 ("Obligations and consideration", "الالتزامات والمقابل"), ("Term and notices", "المدة والإخطارات"),
                 ("Governing law and disputes", "القانون وتسوية المنازعات"), ("Signatures", "التوقيعات")],
    "corporate": [("Capacity and purpose", "الصفة والغرض"), ("Decision", "القرار"),
                  ("Implementation and signatures", "التنفيذ والتوقيعات")],
    "advisory": [("Instructions and scope", "التكليف والنطاق"), ("Material facts", "الوقائع الجوهرية"),
                 ("Analysis", "التحليل"), ("Conclusion and next steps", "الخلاصة والخطوات التالية")],
}

for _group, _definitions in firm.NEW_TYPES.items():
    GROUPS[_group] = GROUPS[_group] + _definitions

TYPES = {code: {"id": code, "en": en, "ar": ar, "group": group, "version": 1,
                "status": firm.STATUS if code in firm.SECTIONS_BY_TYPE else "SYNTHETIC_TEMPLATE",
                "required_for_review": ["represented"] if group == "litigation" else [],
                "optional": ["registration", "address", "signatory", "court", "relevant_date", "amount",
                             "asset_or_property", "agreement_reference"], "paper": "A4",
                "jurisdiction": "UAE" if code in firm.SECTIONS_BY_TYPE else "unconfirmed"}
         for group, definitions in GROUPS.items() for code, en, ar in definitions}
SECTIONS_BY_TYPE = {
    "nda": [("Confidential information", "المعلومات السرية"), ("Use and disclosure", "الاستخدام والإفصاح"),
            ("Permitted and compelled disclosure", "الإفصاح المسموح والإلزامي"), ("Term and return", "المدة والإعادة"),
            ("Signatures", "التوقيعات")],
    "notice": [("To and from", "المرسل والمرسل إليه"), ("Background", "الوقائع"), ("Demand and response", "المطالبة والرد")],
    "reply": [("Scope of reply", "نطاق الرد"), ("Admissions and disputes", "الإقرار والمنازعة"),
              ("Response to submissions", "الرد على الدفوع"), ("Relief requested", "الطلبات")],
    "referral": [("Parties and scope", "الأطراف ونطاق الإحالة"), ("Referral and fee", "الإحالة والمقابل"),
                 ("No authority and confidentiality", "انعدام سلطة التمثيل والسرية"), ("Term and signatures", "المدة والتوقيعات")],
}

SECTIONS_BY_TYPE.update(firm.SECTIONS_BY_TYPE)

CLAUSES = [
    {"id": "nda-purpose", "category": "confidentiality", "position": "balanced", "status": "SYNTHETIC_CANDIDATE",
     "en": "Each party may use disclosed confidential information only to evaluate the proposed transaction.",
     "ar": "يجوز لكل طرف استخدام المعلومات السرية المفصح عنها لغرض تقييم المعاملة المقترحة وحده."},
    {"id": "notice-receipt", "category": "notices", "position": "recipient", "status": "SYNTHETIC_CANDIDATE",
     "en": "A notice takes effect on documented receipt at the address specified in this agreement.",
     "ar": "ينتج الإخطار أثره عند ثبوت استلامه على العنوان المحدد في هذه الاتفاقية."},
    {"id": "notice-delivery", "category": "notices", "position": "sender", "status": "REQUIRES_REVIEW",
     "en": "The parties may agree a deemed-delivery rule and specify the evidence and exceptions that apply.",
     "ar": "يجوز للطرفين الاتفاق على قاعدة للتسليم الحكمي وتحديد أدلتها واستثناءاتها."},
] + firm.NEW_CLAUSES


def assemble(kind, language, intake, example_style=None):
    specification = TYPES[kind]
    group = specification["group"]
    languages = ("ar", "en") if language == "bilingual" else (language,)
    sections = SECTIONS_BY_TYPE.get(kind, SECTIONS[group])
    blocks = []
    fields = {"Parties and capacity": ("represented", "opponent", "company", "registration", "address"),
              "Parties and scope": ("represented", "opponent", "company"),
              "Procedural background": ("court", "matter_reference", "stage", "represented", "opponent"),
              "Facts and evidence": ("facts", "disputes"), "Material facts": ("facts", "disputes"),
              "Instructions and scope": ("objective",), "Relief requested": ("position",),
              "To and from": ("represented", "opponent", "address"), "Background": ("facts",),
              "Signatures": ("signatory",), "Demand and response": ("position",)}
    for locale in languages:
        direction = "rtl" if locale == "ar" else "ltr"
        for en, ar in sections:
            label = ar if locale == "ar" else en
            value = "\n\n".join(str(getattr(intake, field)) for field in fields.get(en, ())
                                if getattr(intake, field))
            if not value and (kind, en) in firm.SKELETON:
                value = firm.SKELETON[(kind, en)][1 if locale == "ar" else 0]
            blocks.append(Block(label=label, direction=direction, text=value[:3800]))
        if intake.amount and group == "contract":
            label = "بيانات المقابل" if locale == "ar" else "Consideration details"
            blocks.append(Block(label=label, direction=direction, text=intake.amount))
        if intake.position and kind in ("board", "shareholder"):
            blocks.append(Block(label="القرار المقترح" if locale == "ar" else "Proposed resolution",
                                direction=direction, text=intake.position))
    if example_style == "compact":
        for block in blocks:
            block.spacing = "single"
    return Draft(blocks=blocks, intake=intake)
