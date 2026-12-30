"""Check the running ReturnEase stack. Default checks use no Gemini quota or case writes."""
from datetime import datetime
from pathlib import Path
import argparse
import csv
import json
import os
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

ROOT = Path(__file__).resolve().parent
API = os.getenv("API_URL", "http://127.0.0.1:8000").rstrip("/")


def api(path, data=None):
    req = Request(API + path, None if data is None else json.dumps(data).encode(),
                  headers={"Content-Type": "application/json"})
    try:
        with urlopen(req, timeout=180) as res:
            return json.load(res)
    except HTTPError as err:
        detail = err.read().decode(errors="replace")[:280]
        raise SystemExit(f"FAIL {path} HTTP {err.code} {detail}") from None
    except (URLError, TimeoutError):
        raise SystemExit(f"Cannot reach {path}. Check docker compose ps and backend logs.") from None


def check(condition, message):
    if not condition:
        raise SystemExit("FAIL " + message)


def run(live):
    status = api("/health")
    check(status.get("workflow") == "Haystack", "Old backend running. Rebuild from the project root.")
    check(status.get("mongo") == "ok" and status.get("chroma_passages") == 23, "Database health")
    print("PASS Haystack backend, MongoDB and 23 policy passages")
    if live:
        check(status.get("gemini_configured"), "Gemini configuration missing in root .env")
    mode = "hosted" if live else "local"
    claim = dict(refund_amount_requested_usd=70, days_to_return=2, previous_dispute_count=1,
                 photo_evidence_provided=1, discount_used=0, address_change_before_delivery=0,
                 product_category="Beauty", return_reason="Changed Mind")
    case = dict(question="Investigate this claim and recommend the next step under eBay policy.",
                claim=claim, save=False, mode=mode)
    result = api("/agent", case)
    check("ticket_id" not in result and "create_case" not in result["tools"], "Unexpected save")
    check(result["tools"][:2] == ["predict_api", "policy_search"], "Combined investigation")
    check(result["prediction"]["predicted_class"] == "Legitimate" and len(result["prediction"]["shap"]) == 8,
          "Beauty sample prediction or SHAP")
    print("PASS agent", " > ".join(result["tools"]), "|", result["engine"])
    print("Agent evidence", [d["code"] for d in result["citations"]])
    check(result["citations"], "Agent provided no verifiable sources for the Beauty example")
    if not live:
        only = api("/agent", dict(case, question="Score only"))
        check(only["tools"] == ["predict_api"], "Score-only route")
        print("PASS score only")
    # Keep all previous evaluations untouched, including partial live runs.
    rows = []
    names = ("holdout.csv",) if live else ("questions.csv", "holdout.csv")
    for name in names:
        with (ROOT / name).open(encoding="utf-8-sig", newline="") as f:
            rows.extend(dict(row, dataset=name) for row in csv.DictReader(f))
    folder = ROOT / "results"
    folder.mkdir(exist_ok=True)
    output = folder / ("haystack_" + mode + datetime.now().strftime("_%Y%m%d_%H%M%S_%f.csv"))
    rank1 = top3 = cited = total = rejected = unrelated = 0
    with output.open("x", encoding="utf-8", newline="") as stream:
        columns = ["dataset", "question", "expected", "reference", "top3", "citations", "answer", "engine",
                   "correct", "fully_supported", "review_notes"]
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        print("Output", output, flush=True)
        for i, row in enumerate(rows, 1):
            body = dict(question=row["question"], mode=mode)
            docs = api("/retrieve", body)
            reply = api("/ask", body)
            codes = [d["code"] for d in docs]
            refs = [d["code"] for d in reply["citations"]]
            check(len(codes) == 3 and set(refs) <= set(codes), "Retrieval or citation mismatch")
            expected = row["expected"]
            if expected == "NONE":
                unrelated += 1
                rejected += int(not refs)
            else:
                total += 1
                rank1 += int(expected == codes[0])
                top3 += int(expected in codes)
                cited += int(expected in refs)
            writer.writerow(dict(row, top3=" ".join(codes), citations=" ".join(refs),
                                 answer=reply["answer"], engine=reply["engine"]))
            stream.flush()
            print(f"{i}/{len(rows)} expected {expected}, cited {refs}", flush=True)
    print(f"Hit@1 {rank1}/{total}, Hit@3 {top3}/{total}, expected citation {cited}/{total}, "
          f"uncited out-of-scope responses {rejected}/{unrelated}")
    check(cited == total and rejected == unrelated, "Review citation mismatches in the CSV")
    print("PASS routing and source checks. Review answer content and exceptions separately.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--live", action="store_true", help="Run a Gemini investigation and 8 hosted questions. Uses quota.")
    run(parser.parse_args().live)
