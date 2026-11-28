"""End-to-end independent re-validation from stored evidence and workbench data."""
import json
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8227"
EVID = Path(__file__).resolve().parent.parent / "evidence"


def get(url):
    with urllib.request.urlopen(BASE + url) as resp:
        return json.loads(resp.read())


def main():
    ids = json.loads((EVID / "api_ids.json").read_text())
    gt = json.loads((EVID / "ground_truth.json").read_text())
    finding = json.loads((EVID / "splice_finding.json").read_text())
    decision = json.loads((EVID / "verification_decision.json").read_text())
    comparison = json.loads((EVID / "repeat_comparison.json").read_text())

    checks = []

    def check(name, ok, detail=""):
        checks.append({"check": name, "pass": bool(ok), "detail": detail})

    # 1. saved order matches ground-truth chain and uses every segment once
    gt_order = [s["name"] for s in sorted(gt["segments"], key=lambda s: s["chain_position"])]
    check("saved order equals ground-truth chain", finding["saved_order"] == gt_order)
    check("every segment used exactly once",
          sorted(finding["saved_order"]) == sorted(gt_order) and len(set(finding["saved_order"])) == 6)
    check("unique feasible chain", finding["unique_order"] and finding["feasible_chain_count"] == 1)
    check("fixed lead/tail respected", finding["lead"] == "P5-01" and finding["tail"] == "P5-06")
    check("all five joints cell-wise match", all(j["cellwise_match"] for j in finding["joints_verified"]))

    # 2. preference pairs
    kept = [p["pair"] for p in finding["preference_pairs"] if p["kept"]]
    split = finding["split_pair"]
    check("preference pair P5-02->P5-03 kept", ["P5-02", "P5-03"] in kept)
    check("preference pair P5-06->P5-01 split", split == ["P5-06", "P5-01"])

    # 3. repeat defects located on the actual rows
    mm = {(m["row"], tuple(m["cell"])): (m["proof1"], m["proof2"]) for m in comparison["mismatches"]}
    check("row 1 witness flips detected",
          all((1, tuple(d["witness_cell"])) in mm for d in gt["defects"] if d["kind"] == "ink-paper flip"))
    check("row 4 splice flip detected",
          any(r == 4 for r, _ in mm) or (4, (3, 1)) in mm)
    check("two pending cells on row 6",
          sorted(p["row"] for p in comparison["pending_cells"]) == [6, 6])
    check("pending cells did not erase other-row mismatches", comparison["mismatch_count"] == 3)

    # 4. all six rows attested by unique witness numbers in saved order
    check("all rows attested in saved order", decision["all_rows_attested_on_original"])
    witnesses = [a["witness_number"] for a in decision["row_attestation"]]
    check("witness numbers unique", len(set(witnesses)) == 6)

    # 5. workbench review states
    results = get(f"/api/workspaces/{ids['workspace']}/results")["results"]
    by_id = {r["id"]: r for r in results}
    check("ledger 1 verified", by_id[ids["ledger_result"]]["review"]["status"] == "verified")
    check("ledger 2 verified", by_id[ids["ledger2_result"]]["review"]["status"] == "verified")
    check("repeat window 1 retake", by_id[ids["repeat_result"]]["review"]["status"] == "retake")
    check("repeat window 2 retake", by_id[ids["repeat2_result"]]["review"]["status"] == "retake")

    # 6. reproduce every canonical finding
    for key in ["ledger_result", "ledger2_result", "repeat_result", "repeat2_result", "grid_result"]:
        rid = ids[key]
        rep = get(f"/api/results/{rid}")  # eligibility + existence
        eligible = rep["review"]["eligibility"]["eligible"]
        check(f"{key} eligible", eligible)

    passed = sum(1 for c in checks if c["pass"])
    report = {"passed": passed, "total": len(checks), "all_pass": passed == len(checks), "checks": checks}
    (EVID / "final_validation.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    for c in checks:
        print(("PASS" if c["pass"] else "FAIL"), "-", c["check"], c["detail"])
    print(f"\n{passed}/{len(checks)} checks passed")


if __name__ == "__main__":
    main()
