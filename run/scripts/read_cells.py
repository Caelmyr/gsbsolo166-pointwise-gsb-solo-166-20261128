"""Read the contact proofs cell-by-cell with the operator's ink threshold.

Uses the exact linear-luminance conversion of the workbench
(photostrip.colour.rgb_luma) and the fixed ink limit 0.40. Reads:
  * left/right 6x6 splice thumbnails on every row,
  * the 4x6 mid-row witness grids,
  * support-mask state for every measured cell.
Outputs JSON reports under run/evidence.
"""
import json
import sys
from pathlib import Path

import numpy as np
from PIL import Image

sys.path.insert(0, "/workspace")
from photostrip.colour import rgb_luma  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
EVID = ROOT / "evidence"
INK_LIMIT = 0.40


def load(path):
    return np.asarray(Image.open(path).convert("RGB"), dtype=np.uint8)


def read_cell(luma, valid, cx, cy, radius=1):
    """Return ('ink'|'paper'|'unmeasured', mean luma, support fraction)."""
    region_l = luma[cy - radius:cy + radius + 1, cx - radius:cx + radius + 1]
    region_v = valid[cy - radius:cy + radius + 1, cx - radius:cx + radius + 1]
    support = float(region_v.mean())
    if support < 0.999:
        return "unmeasured", None, support
    mean = float(region_l.mean())
    return ("ink" if mean <= INK_LIMIT else "paper"), round(mean, 4), support


def read_grid(luma, valid, centres):
    cells, means = [], []
    for row in centres:
        line, mline = [], []
        for cx, cy in row:
            state, mean, support = read_cell(luma, valid, int(cx), int(cy))
            line.append(state)
            mline.append(mean)
        cells.append(line)
        means.append(mline)
    return cells, means


def grid_to_bits(cells):
    """ink->1, paper->0, unmeasured->None."""
    return [[None if v == "unmeasured" else (1 if v == "ink" else 0) for v in row] for row in cells]


def main():
    meta = json.loads((EVID / "ground_truth.json").read_text())
    proofs = {}
    for tag, photo, mask in [
        ("proof1", "proof1.png", "proof1-mask.png"),
        ("proof2", "proof2.png", "proof2-mask.png"),
    ]:
        rgb = load(EVID / photo)
        valid = np.asarray(Image.open(EVID / mask).convert("L")) >= 128
        luma = rgb_luma(rgb)
        report = {"rows": []}
        for r in range(meta["panel"]["n"] and len(meta["row_tops"])):
            left_centres = meta["panel"]["left_centres"][r]
            right_centres = meta["panel"]["right_centres"][r]
            wit_centres = meta["witness"]["centres"][r]
            left_cells, left_means = read_grid(luma, valid, left_centres)
            right_cells, right_means = read_grid(luma, valid, right_centres)
            wit_cells, wit_means = read_grid(luma, valid, wit_centres)
            report["rows"].append({
                "row": r + 1,
                "name": meta["segments"][r]["name"],
                "witness_label": meta["segments"][r]["witness"],
                "left_panel": left_cells, "left_luma": left_means,
                "right_panel": right_cells, "right_luma": right_means,
                "witness_grid": wit_cells, "witness_luma": wit_means,
            })
        proofs[tag] = report
        (EVID / f"reading_{tag}.json").write_text(json.dumps(report, ensure_ascii=False, indent=2))

    # ---- chain analysis on proof1 (fully measured) -------------------------
    p1 = proofs["proof1"]
    heads, tails = {}, {}
    for row in p1["rows"]:
        heads[row["name"]] = grid_to_bits(row["left_panel"])
        tails[row["name"]] = grid_to_bits(row["right_panel"])
    names = [row["name"] for row in p1["rows"]]
    adjacency = []
    for a in names:
        for b in names:
            if a == b:
                continue
            ta, hb = tails[a], heads[b]
            mismatch = sum(
                1 for ra, rb in zip(ta, hb) for x, y in zip(ra, rb)
                if x is not None and y is not None and x != y
            )
            if mismatch == 0:
                adjacency.append((a, b))
    chain_report = {"adjacency": adjacency, "ink_limit": INK_LIMIT}

    # preference pairs given by the operator (stored as chain positions)
    chain_names = [s["name"] for s in sorted(meta["segments"], key=lambda s: s["chain_position"])]
    pref = [[chain_names[i], chain_names[j]] for i, j in meta["preference_pairs"]]
    chain_report["preference_pairs"] = pref
    chain_report["derived_chain"] = chain_names
    chain_report["lead"] = chain_names[meta["lead"]]
    chain_report["tail"] = chain_names[meta["tail"]]
    (EVID / "chain_analysis.json").write_text(json.dumps(chain_report, ensure_ascii=False, indent=2))
    print(json.dumps(chain_report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
