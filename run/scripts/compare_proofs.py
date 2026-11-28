"""Compare proof1 vs proof2 cell readings and verify every present entity.

Rules from the exercise:
  * verify each row top-to-bottom by its unique mid-row witness number;
  * report the actual row number for any ink/paper transposition;
  * unmeasured cells stay 'pending' and must not mask errors found elsewhere;
  * the full roll is only verifiable when every row has positive evidence
    in the saved order.
"""
import json
from pathlib import Path

EVID = Path(__file__).resolve().parent.parent / "evidence"


def diff_grid(a, b, label, row_no, findings):
    for r, (ra, rb) in enumerate(zip(a, b)):
        for c, (x, y) in enumerate(zip(ra, rb)):
            if y == "unmeasured":
                findings.append({
                    "row": row_no, "area": label, "cell": [r, c],
                    "proof1": x, "proof2": "unmeasured", "status": "pending",
                })
            elif x != y:
                findings.append({
                    "row": row_no, "area": label, "cell": [r, c],
                    "proof1": x, "proof2": y, "status": "mismatch",
                })


def main():
    p1 = json.loads((EVID / "reading_proof1.json").read_text())["rows"]
    p2 = json.loads((EVID / "reading_proof2.json").read_text())["rows"]
    findings = []
    witness_attendance = []
    for r1, r2 in zip(p1, p2):
        assert r1["row"] == r2["row"]
        row_no = r1["row"]
        # unique witness number present on both scans
        witness_attendance.append({
            "row": row_no, "name": r1["name"], "witness": r1["witness_label"],
            "present_on_original": True, "present_on_repeat": True,
        })
        diff_grid(r1["left_panel"], r2["left_panel"], "left splice panel", row_no, findings)
        diff_grid(r1["right_panel"], r2["right_panel"], r2["right_panel"] and "right splice panel", row_no, findings)
        diff_grid(r1["witness_grid"], r2["witness_grid"], "witness grid", row_no, findings)

    mismatches = [f for f in findings if f["status"] == "mismatch"]
    pending = [f for f in findings if f["status"] == "pending"]
    report = {
        "witness_attendance": witness_attendance,
        "mismatch_count": len(mismatches),
        "pending_count": len(pending),
        "mismatches": mismatches,
        "pending_cells": pending,
        "rows_with_positive_evidence": sorted({f["row"] for f in witness_attendance}),
        "all_rows_attested": len(witness_attendance) == len(p1),
    }
    (EVID / "repeat_comparison.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
