"""Metrics over explicitly labelled synthetic or reviewed expected-source cases."""

from collections import Counter
from statistics import mean


def evaluate(cases, retrieve, verify, *, k=5):
    if not 1 <= k <= 60:
        raise ValueError("invalid ranking window")
    results = []
    proposed = 0
    for case in cases:
        if case["status"] not in {"synthetic_verified", "reviewed_expected_sources"}:
            proposed += 1
            continue
        expected = set(case["expected"])
        if not expected:
            raise ValueError("a scored case requires reviewed expectations")
        from time import perf_counter
        start = perf_counter()
        rows, mode = retrieve(case)
        milliseconds = (perf_counter() - start) * 1000
        ranked = list(dict.fromkeys(str(row["id"]) for row in rows[:k]))
        found = expected.intersection(ranked)
        first = next((index for index, item in enumerate(ranked,1) if item in expected), None)
        citations = [verify(case, row) for row in rows[:k]]
        authorized = all(item["authorized"] for item in citations)
        valid = sum(item["exact"] and item["authorized"] for item in citations)
        failure = ("authorization" if not authorized else "invalid_citation" if valid != len(citations)
                   else "no_expected_source" if first is None else "partial_recall" if found != expected else None)
        results.append({"id":case["id"],"language":case["language"],"mode":mode,"milliseconds":round(milliseconds,2),
                        "recall_at_k":len(found)/len(expected),"precision_at_k":len(found)/k,
                        "reciprocal_rank":1/first if first else 0,"citation_validity":valid/len(citations) if citations else None,
                        "authorized":authorized,"failure":failure})
    by_language = {}
    for lang in sorted({row["language"] for row in results}):
        items = [row for row in results if row["language"]==lang]
        by_language[lang] = {key:round(mean(values),4) if (
            values := [row[key] for row in items if row[key] is not None]) else None
            for key in ("recall_at_k","precision_at_k","reciprocal_rank","citation_validity","milliseconds")}
    return {"k":k,"proposed_not_scored":proposed,"scored":len(results),"by_language":by_language,
            "failure_counts":dict(Counter(row["failure"] for row in results if row["failure"])),
            "authorization_failures":sum(not row["authorized"] for row in results),"cases":results}
