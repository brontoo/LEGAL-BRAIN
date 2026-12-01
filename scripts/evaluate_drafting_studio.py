"""Deterministic Phase 3D evaluation with held-out fictional assignment fixtures."""

import argparse
from datetime import date
import json
from pathlib import Path
from time import perf_counter

from studio.domain import Draft, Intake, candidate_events, comparison, draft_checks
from studio.fixtures import SCENARIOS
from studio.templates import assemble


def evaluate():
    started = perf_counter()
    rows = []
    for scenario in SCENARIOS:
        intake = Intake(represented=scenario["represented"],opponent=scenario["opponent"],
                        amount=scenario["amount"],facts=scenario["fact"],objective="Fictional evaluation")
        draft=assemble(scenario["type"],scenario["language"],intake)
        restored=Draft.model_validate_json(draft.model_dump_json())
        blocks=list(restored.blocks)
        blocks[0]=blocks[0].model_copy(update={"text":"Fictional selected paragraph replacement."})
        change=comparison(restored.blocks,blocks)
        match=scenario["fact"].split()[0]
        try:
            date.fromisoformat(match)
            valid=True
        except ValueError:
            valid=False
        events=candidate_events(restored.intake)
        rows.append({"scenario":scenario["id"],"split":scenario["split"],"type":scenario["type"],
                     "language":scenario["language"],"risk_label":scenario["risk"],"canonical_fact_preserved":
                     restored.intake.facts==scenario["fact"],"represented_party_preserved":
                     restored.intake.represented==scenario["represented"],"opposing_party_preserved":
                     restored.intake.opponent==scenario["opponent"],"amount_preserved":restored.intake.amount==scenario["amount"],
                     "date_candidate_correct":bool(events)==valid,"revision_only_selected_section":
                     [item["block"] for item in change["changes"]]==[restored.blocks[0].id],
                     "unreferenced_text_flagged":any(item["code"]=="support_not_mapped" for item in
                       draft_checks(restored.model_copy(update={"blocks":blocks}),[]))})
    checks=[key for key,value in rows[0].items() if isinstance(value,bool)]
    counts={key:sum(row[key] for row in rows) for key in checks}
    assert all(value==len(rows) for value in counts.values()),counts
    return {"fictional":True,"count":len(rows),"development":3,"held_out":7,"measures":counts,"cases":rows,
            "elapsed_ms":round((perf_counter()-started)*1000,2),"model_calls":0,"legal_validation":"NOT_RUN"}


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("--output",type=Path,required=True)
    args=parser.parse_args()
    args.output.write_text(json.dumps(evaluate(),ensure_ascii=False,indent=2)+"\n",encoding="utf-8")
