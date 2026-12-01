"""Measure deterministic contract annotations and date/financial arithmetic on fictional records."""
import argparse
from datetime import date
from pathlib import Path
import json
from uuid import UUID

from clause_intelligence import AnalysisRequest, Document, analyze
from clm.domain import CalendarRule, Financial, Passage, calculate_date, financial_amount
from clm.fixtures import FIXTURES


def evaluate():
    results=[]
    for key,split,language,text,risk in FIXTURES:
        original="SYNTHETIC FIXTURE — NO LEGAL AUTHORITY\n"+text
        report=analyze(AnalysisRequest(Document(key,original,"fixture-v1"),document_type=key,language=language))
        spans=[record["evidence"] for group in ("dates","financial_terms","obligations","parties","clauses")
               for record in report[group] if "evidence" in record]
        spans.extend(record["span"] for record in report["clauses"])
        matches=sum(original[span["start"]:span["end"]]==span["quote"] for span in spans)
        assert len(spans)==matches
        assert report["human_review_status"]=="pending" and report["signature_approval"]=="not_provided"
        results.append({"scenario":key,"split":split,"language":language,"risk_label":risk,"anchored_records":len(spans),
          "exact":matches,"obligation_candidates":len(report["obligations"]),"candidate_dates":len(report["dates"]),
          "financial_candidates":len(report["financial_terms"]),"legal_validation":"NOT_RUN"})
    anchor=Passage(version=UUID(int=1),section="1",quote="Fictional terms",method="text_original")
    cases=[
      ("fixed","AED","1000.10",None,"0",3,"3000.30"),
      ("commission","KWD","12345.678","2.5","10",2,"648.148"),
      ("rent","USD","999.99",None,"2.50",3,"3075.59"),
    ]
    finances=[]
    for key,currency,basis,percentage,escalation,periods,expected in cases:
        actual=financial_amount(Financial(source=anchor,kind=key,currency=currency,basis=basis,
                          percentage=percentage,escalation=escalation,periods=periods))
        finances.append({"case":key,"expected":expected,"actual":actual,"passed":actual["nominal"]==expected})
    deadlines=[]
    for key,params,expected in [
      ("month_end",{"trigger_date":date(2024,1,31),"units":"months","offset":1,"end_of_month":True},"2024-02-29"),
      ("calendar_notice",{"trigger_date":date(2026,12,31),"units":"calendar_days","offset":-30},"2026-12-01"),
      ("business_with_holiday",{"trigger_date":date(2026,1,2),"units":"business_days","offset":2,
         "calendar_confirmed":True,"weekend":[5,6],"holidays":[date(2026,1,5)]},"2026-01-07"),
      ("ambiguous",{"trigger_date":date(2026,1,2),"units":"business_days","offset":2},None),
    ]:
        result=calculate_date(CalendarRule(trigger_event="fictional source",**params))
        deadlines.append({"case":key,"expected":expected,"actual":result,
                          "passed":(result.get("date")==expected if expected else result["status"]=="requires_clarification")})
    assert all(row["passed"] for row in finances+deadlines), (finances,deadlines)
    return {"fixture_only":True,"scenarios":results,"financial":finances,"deadlines":deadlines}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",required=True,type=Path)
    args=parser.parse_args()
    args.output.write_text(json.dumps(evaluate(),ensure_ascii=False,indent=2)+"\n")
