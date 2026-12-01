"""Run fixed synthetic development and held-out text, date, and arithmetic checks."""
import json

from litigation.domain import Deadline, candidates, deadline_result, finance_totals

# All labels are fixture expectations, not opinions or statements of law.
DEVELOPMENT = [
    ("commercial_payment", "en", "Fictional claimant alleges non-payment.", ("claim",)),
    ("labour_dispute", "ar", "يطالب العامل الاصطناعي بمبلغ متنازع عليه.", ("claim",)),
    ("brokerage_commission", "en", "The fictional broker seeks a commission.", ("claim",)),
    ("rental_eviction", "ar", "يدفع المستأجر الاصطناعي بعدم القبول.", ("defence",)),
    ("contract_termination", "bilingual", "The fictional buyer disputes termination. يطلب المدعي تعويضاً.", ("defence","claim")),
]
HELD_OUT = [
    ("debt_recovery", "en", "Fictional creditor seeks repayment. Synthetic ledger sample only.", ("claim",)),
    ("corporate_dispute", "ar", "يدعي الشريك الاصطناعي وجود إخلال. سجل داخلي اصطناعي.", ("claim",)),
    ("expert_accounting", "bilingual", "The fictional court ordered an accounting report. هذا مثال تقني.", ("procedure",)),
    ("partial_judgment", "en", "The fictional court ordered partial delivery. Balance remained unresolved.", ("procedure",)),
    ("dismissal_to_appeal", "en", "The fictional court dismissed the application. An appeal followed.", ("procedure","procedure")),
    ("cassation_and_remand", "ar", "تضمن حكم افتراضي إعادة النظر في الطلب.", ("procedure",)),
    ("execution", "bilingual", "The fictional authority ordered an administrative step. مجرد مثال اصطناعي.", ("procedure",)),
    ("execution_objection", "ar", "يدفع الطرف بعدم قبول الطلب الاصطناعي.", ("defence",)),
    ("partial_recovery", "en", "Receipt of part of the balance was observed in this synthetic example.", ()),
    ("settlement_schedule", "ar", "اتفق الطرفان الافتراضيان على جدول سداد اصطناعي.", ()),
]

CALENDARS = [
    ("leap_month", {"trigger_date":"2024-01-31","units":"months","offset":1}, {}, "2024-02-29"),
    ("positive_inclusive", {"trigger_date":"2026-01-05","units":"calendar_days","offset":2}, {"include_trigger":True}, "2026-01-06"),
    ("holidays", {"trigger_date":"2026-01-02","units":"business_days","offset":2,"calendar_confirmed":True,
                  "weekend":[5,6],"holidays":["2026-01-05"]}, {}, "2026-01-07"),
    ("missing_trigger", {"units":"calendar_days","offset":2}, {}, None),
    ("conditional", {"trigger_date":"2026-01-02","units":"calendar_days","offset":2,"conditional":True}, {}, None),
    ("suspended", {"trigger_date":"2026-01-02","units":"calendar_days","offset":2}, {"suspended":True}, None),
    ("unapproved_calendar", {"trigger_date":"2026-01-02","units":"business_days","offset":2}, {}, None),
]


def run():
    evaluations = []
    for split, group in (("development", DEVELOPMENT), ("held_out", HELD_OUT)):
        for name, language, source, expected in group:
            results = candidates(source)
            actual = tuple(label for item in results for label in item["labels"])
            matched = sum(source[item["offset"]:item["offset"]+len(item["text"])]==item["text"] for item in results)
            evaluations.append({"name":name,"split":split,"language":language,"expected_markers":list(expected),
                                "actual_markers":list(actual),"exact_passages":matched,"emitted":len(results),
                                "matched_labels":actual==expected})
    deadlines=[]
    for title, rule, overrides, expected in CALENDARS:
        value=Deadline(title=title,jurisdiction="Synthetic",rule_version="fixture-v1",calendar_version="fixture-v1",
            purpose="other",interpretation="synthetic",rule={**rule,"trigger_event":"synthetic notice"},**overrides)
        actual=deadline_result(value).get("date")
        deadlines.append({"name":title,"expected":expected,"actual":actual,"passed":actual==expected})
    rows=[{"kind":"recovery","status":state,"payload":{"amount":amount,"currency":currency,"basis":"received",
           "component":"principal","direction":"receivable"}} for amount,currency,state in (
             ("25.25","AED","confirmed"),("15.10","AED","confirmed"),("6.95","USD","confirmed"),("1000","AED","candidate"))]
    expected={"AED":{"recovery.received.receivable.principal":"40.35"},
              "USD":{"recovery.received.receivable.principal":"6.95"}}
    actual=finance_totals(rows)
    return {"scenarios":evaluations,"deadline_cases":deadlines,
            "financial_cases":[{"name":"separate_cash_by_currency_and_confirmation",
                                "expected":expected,"actual":actual,"passed":actual==expected}],
            "model_calls":0,"independent_legal_validation":"NOT_RUN"}


if __name__ == "__main__":
    print(json.dumps(run(),ensure_ascii=False,indent=2))
