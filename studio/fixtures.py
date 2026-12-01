"""Fictional Phase 3D assignments. No docket, company, or statute is represented as real."""

from .domain import Block, Draft, Intake
from .templates import assemble

SCENARIOS = [
    {"id":"labour","split":"development","type":"defence","language":"ar","represented":"شركة السهل الافتراضية",
     "opponent":"العامل الافتراضي","amount":"AED 7,500","fact":"2026-01-10 سُلّم كشف الأجور التجريبي.",
     "risk":"contradictory_amounts"},
    {"id":"payment","split":"held_out","type":"claim","language":"ar","represented":"شركة السداد الافتراضية",
     "opponent":"شركة المقابل الافتراضية","amount":"AED 25,000","fact":"2026-05-11 استُلمت فاتورة افتراضية.",
     "risk":"missing_documents"},
    {"id":"rental","split":"held_out","type":"reply","language":"ar","represented":"المستأجر التجريبي",
     "opponent":"المؤجر التجريبي","amount":"AED 18,000","fact":"2026-02-17 ورد إشعار افتراضي.",
     "risk":"stage_mismatch"},
    {"id":"brokerage","split":"held_out","type":"brokerage","language":"bilingual","represented":"Fictional Brokerage A",
     "opponent":"Fictional Buyer B","amount":"AED 4,000","fact":"2026-03-12 Fictional referral was disputed.",
     "risk":"opposing_allegations"},
    {"id":"breach","split":"held_out","type":"commercial","language":"en","represented":"Fictional Buyer C",
     "opponent":"Fictional Vendor D","amount":"AED 3,400","fact":"2026-02-31 Delivery alleged on an impossible date.",
     "risk":"incorrect_dates"},
    {"id":"nda","split":"development","type":"nda","language":"en","represented":"Fictional Meridian LLC",
     "opponent":"Fictional Acacia LLC","amount":"","fact":"2026-03-28 The parties considered a fictional transaction.",
     "risk":"ambiguous_party_names"},
    {"id":"referral","split":"development","type":"referral","language":"bilingual","represented":"الطرف الأول الافتراضي",
     "opponent":"الطرف الثاني الافتراضي","amount":"AED 2,500","fact":"2026-04-03 ورد سجل إحالة تجريبي.",
     "risk":"inconsistent_relief"},
    {"id":"board","split":"held_out","type":"board","language":"en","represented":"Fictional Cedar LLC",
     "opponent":"","amount":"","fact":"2026-06-12 Directors discussed a synthetic restructuring.",
     "risk":"unverified_title"},
    {"id":"notice","split":"held_out","type":"notice","language":"ar","represented":"شركة السدر الافتراضية",
     "opponent":"المستلم الافتراضي","amount":"AED 800","fact":"2026-07-10 تم إرسال إشعار افتراضي.",
     "risk":"superseded_source"},
    {"id":"opinion","split":"held_out","type":"opinion","language":"en","represented":"Fictional Client X",
     "opponent":"","amount":"","fact":"2026-02-02 An instructional example was received.",
     "risk":"unsupported_and_fabricated_authority"},
]

SAMPLES = {
    "labour":{"title":"مذكرة دفاع تجريبية في مطالبة عمالية","sections":[
        "تتمسّك شركة السهل الافتراضية بدفاعها في مواجهة العامل الافتراضي بخصوص مبلغ AED 7,500. هذه صياغة تدريبية خيالية تخضع للمراجعة البشرية.",
        "في 2026-01-10 تسلّمت الشركة كشف أجور تجريبياً. وتنازع في مقدار الرصيد، لأن نسخة السجل المرفقة لا تتضمن قيداً نهائياً واضحاً.",
        "تطلب الشركة مقارنة سجل الأجور بكشف الحساب، وحصر أثر كل قيد مثبت. لا تتضمن هذه المسودّة استشهاداً بتشريع أو حكم حقيقي.",
        "تلتمس الشركة التحقق من المستندات، والبت في حدود المبلغ الذي تؤيده الأدلة بعد مراجعتها.\nالمراجع البشري: ____________________",
    ]},
    "nda":{"title":"Fictional Mutual Non-Disclosure Agreement","sections":[
        "Fictional Meridian LLC and Fictional Acacia LLC are considering a fictional transaction. This example is for drafting and rendering review.",
        "Each party may use disclosed confidential information only to evaluate the proposed transaction. It must restrict disclosure to representatives with a need to know.",
        "A recipient may disclose the minimum information required by a binding order after giving prior notice where permitted.",
        "The confidentiality period is twelve months from 2026-03-28. On termination, each party will return or delete the information subject to lawful retention.",
        "Fictional Meridian LLC ____________________\nFictional Acacia LLC ____________________",
    ]},
    "referral":{"title":"اتفاقية إحالة تجريبية · Fictional Referral Agreement","sections":[
        "يقتصر دور الطرف الأول الافتراضي والطرف الثاني الافتراضي على الإحالات الموصوفة في هذه العينة.",
        "المقابل التجريبي AED 2,500 مشروط بتسلم قيد الإحالة واستيفاء الشروط المتفق عليها.",
        "لا تمنح الإحالة صلاحية التوقيع أو إبرام أي التزام باسم الطرف الآخر.",
        "سجل الإحالة مؤرخ في 2026-04-03.\nالتوقيع بعد المراجعة: ____________________",
        "The fictional parties limit this agreement to the specified referral and do not authorize representation.",
        "The illustrative AED 2,500 fee falls due after documented receipt of the referral and satisfaction of the stated conditions.",
        "The referral is confidential. Neither party may bind the other or disclose the referral outside its documented purpose.",
        "The referral register is dated 2026-04-03.\nSignature after review: ____________________",
    ]},
}


def sample(key):
    scenario = next(item for item in SCENARIOS if item["id"]==key)
    specimen = SAMPLES[key]
    draft=assemble(scenario["type"],scenario["language"],Intake())
    edits = [block.model_copy(update={"text":text}) for block,text in zip(draft.blocks,specimen["sections"],strict=True)]
    table = Block(label="بيانات تجريبية · Fictional particulars" if scenario["language"]!="en" else "Fictional particulars",
                  kind="table",direction="rtl" if scenario["language"]=="ar" else "ltr",
                  rows=[["Reference","Date"],["Fictional 42","2026-04-03"]])
    edits.insert(len(edits)-1,table)
    if scenario["language"]=="bilingual":
        at=next(index for index,block in enumerate(edits) if block.direction=="ltr")
        edits.insert(at,Block(label="",kind="page_break",direction="ltr"))
    return specimen["title"],scenario["language"],Draft(blocks=edits)
