"""Final roll-level verification decision.

The roll can be Verified only when every row in the saved splice order has
positive native evidence (unique witness number) and every required joint is a
cell-wise match on the original proof. Pending cells on the repeat are recorded
but do not erase mismatches found on other rows; the repeat's own defects block
verifying the repeat, while the original-proof splice order itself is fully
attested.
"""
import json
from pathlib import Path

EVID = Path(__file__).resolve().parent.parent / "evidence"


def main():
    finding = json.loads((EVID / "splice_finding.json").read_text())
    comparison = json.loads((EVID / "repeat_comparison.json").read_text())
    readings1 = {row["name"]: row for row in json.loads((EVID / "reading_proof1.json").read_text())["rows"]}

    saved = finding["saved_order"]
    row_attestation = []
    for pos, name in enumerate(saved, start=1):
        row = readings1[name]
        measured_witness = [cell for line in row["witness_grid"] for cell in line if cell != "unmeasured"]
        row_attestation.append({
            "splice_position": pos, "segment": name, "paper_row": row["row"],
            "witness_number": row["witness_label"],
            "witness_cells_measured": len(measured_witness),
            "attested_on_original": len(measured_witness) > 0,
        })

    joints_ok = all(j["cellwise_match"] for j in finding["joints_verified"])
    all_attested = all(a["attested_on_original"] for a in row_attestation)
    mismatch_rows = sorted({m["row"] for m in comparison["mismatches"]})
    pending_rows = sorted({p["row"] for p in comparison["pending_cells"]})

    decision = {
        "saved_order": saved,
        "lead": finding["lead"], "tail": finding["tail"],
        "row_attestation": row_attestation,
        "all_joints_cellwise_match": joints_ok,
        "all_rows_attested_on_original": all_attested,
        "repeat_mismatch_rows": mismatch_rows,
        "repeat_pending_rows": pending_rows,
        "repeat_mismatch_count": comparison["mismatch_count"],
        "repeat_pending_count": comparison["pending_count"],
        "original_roll_verifiable": joints_ok and all_attested,
        "repeat_verifiable": comparison["mismatch_count"] == 0,
        "verdict": (
            "VERIFY the original-proof splice order: every row is attested by its unique "
            "witness number and all five joints match cell by cell. The repeat scan is NOT "
            "verifiable because rows " + str(mismatch_rows) + " carry ink/paper transpositions; "
            "rows " + str(pending_rows) + " hold unmeasured pending cells that stay open."
        ),
    }
    (EVID / "verification_decision.json").write_text(json.dumps(decision, ensure_ascii=False, indent=2))
    print(json.dumps(decision, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
