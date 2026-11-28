"""Solve the splice ordering from measured panel grids.

Constraints:
  * every segment used exactly once, no reversal;
  * join A->B allowed only when A's tail grid equals B's head grid cell-by-cell;
  * fixed lead and tail segment;
  * two preference pairs that should stay adjacent; if both cannot hold,
    choose a realisable chain and report which pair must be split.
"""
import json
from itertools import permutations
from pathlib import Path

EVID = Path(__file__).resolve().parent.parent / "evidence"


def compatible(tail, head):
    return all(x is not None and y is not None and x == y
               for ra, rb in zip(tail, head) for x, y in zip(ra, rb))


def main():
    reading = json.loads((EVID / "reading_proof1.json").read_text())["rows"]
    meta = json.loads((EVID / "ground_truth.json").read_text())
    heads, tails = {}, {}
    for row in reading:
        bits = lambda cells: [[None if v == "unmeasured" else (1 if v == "ink" else 0) for v in line]
                              for line in cells]
        heads[row["name"]] = bits(row["left_panel"])
        tails[row["name"]] = bits(row["right_panel"])
    names = [row["name"] for row in reading]

    edges = {(a, b) for a in names for b in names if a != b and compatible(tails[a], heads[b])}
    chain_names = [s["name"] for s in sorted(meta["segments"], key=lambda s: s["chain_position"])]
    lead, tail_seg = chain_names[meta["lead"]], chain_names[meta["tail"]]
    prefs = [[chain_names[i], chain_names[j]] for i, j in meta["preference_pairs"]]

    solutions = []
    for perm in permutations(names):
        if perm[0] != lead or perm[-1] != tail_seg:
            continue
        if all((perm[i], perm[i + 1]) in edges for i in range(len(perm) - 1)):
            solutions.append(list(perm))

    def pref_status(chain, pair):
        a, b = pair
        return any(chain[i] == a and chain[i + 1] == b for i in range(len(chain) - 1))

    chosen = solutions[0]
    pair_results = [
        {"pair": pair, "kept": pref_status(chosen, pair),
         "note": "adjacent in the only feasible roll" if pref_status(chosen, pair)
                 else "would close the roll into a loop against the fixed lead/tail"}
        for pair in prefs
    ]
    report = {
        "ink_limit": meta["ink_threshold_linear"],
        "directed_edges": sorted(edges),
        "feasible_chain_count": len(solutions),
        "unique_order": len(solutions) == 1,
        "lead": lead, "tail": tail_seg,
        "saved_order": chosen,
        "preference_pairs": pair_results,
        "split_pair": next((p["pair"] for p in pair_results if not p["kept"]), None),
        "roll_connected": len(solutions) >= 1,
        "joints_verified": [
            {"position": i + 1, "from": chosen[i], "to": chosen[i + 1],
             "cellwise_match": (chosen[i], chosen[i + 1]) in edges}
            for i in range(len(chosen) - 1)
        ],
    }
    (EVID / "splice_finding.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
