"""Generate the optical-proof splice exercise (two aligned contact proofs).

Model (fixed by the exercise statement):
  * One film roll was cut into SEGMENTS segments, printed one segment per ROW
    on the same contact proof, orientation upright (no flipping allowed).
  * Every row carries two equal-size splice thumbnails at its left/right ends
    (6x6 binary ink/paper grids). A join A->B is allowed only when A's tail
    (right) grid matches B's head (left) grid cell-by-cell.
  * The middle of each row carries a unique witness frame number and a
    duplicated grey card (the same grey card image can appear on several rows).
  * A bottom ruler strip records the actual saved splice order.
Two aligned scans are produced:
  proof1 = original contact proof (fully measured support);
  proof2 = repeat contact proof with deliberate discrepancies and a few
           unmeasured (non-native) cells.
"""
from __future__ import annotations

import json
import zipfile
from pathlib import Path

import numpy as np
from PIL import Image

# ---- fixed exercise constants ------------------------------------------------
SEGMENTS = 6
WIDTH, HEIGHT = 560, 392
INK_RGB = np.array([60, 60, 60], dtype=np.float64)        # linear luma ~0.045
PAPER_RGB = np.array([240, 240, 238], dtype=np.float64)   # linear luma ~0.85
INK_THRESHOLD = 0.40                                      # the operator's ink limit
PANEL_CELL = 4
PANEL_GAP = 1
PANEL_STEP = PANEL_CELL + PANEL_GAP                       # 5
PANEL_N = 6
PANEL_SIZE = PANEL_N * PANEL_CELL + (PANEL_N - 1) * PANEL_GAP  # 29
WIT_COLS, WIT_ROWS = 6, 4
WIT_CELL = 5
WIT_GAP = 1
WIT_STEP = WIT_CELL + WIT_GAP
WIT_W = WIT_COLS * WIT_CELL + (WIT_COLS - 1) * WIT_GAP    # 35
WIT_H = WIT_ROWS * WIT_CELL + (WIT_ROWS - 1) * WIT_GAP    # 23
CARD_SIZE = 26
ROW_H = 44
ROW_TOPS = [30 + r * (ROW_H + 2) for r in range(SEGMENTS)]   # 30,76,122,168,214,260
LEFT_PANEL_X, RIGHT_PANEL_X = 20, 510
NAME_X, WIT_X, CARD_X = 66, 250, 470
MID_Y = 8
RULER_TOP = 332
RULER_BLOCK_W, RULER_BLOCK_H = 46, 26
RULER_X0 = 92

# ---- compact 5x7 bitmap font -------------------------------------------------
FONT = {
    "0": ["01110", "10001", "10011", "10101", "11001", "10001", "01110"],
    "1": ["00100", "01100", "00100", "00100", "00100", "00100", "01110"],
    "2": ["01110", "10001", "00001", "00010", "00100", "01000", "11111"],
    "3": ["11110", "00001", "00001", "01110", "00001", "00001", "11110"],
    "4": ["00010", "00110", "01010", "10010", "11111", "00010", "00010"],
    "5": ["11111", "10000", "11110", "00001", "00001", "10001", "01110"],
    "6": ["00110", "01000", "10000", "11110", "10001", "10001", "01110"],
    "7": ["11111", "00001", "00010", "00100", "01000", "01000", "01000"],
    "8": ["01110", "10001", "10001", "01110", "10001", "10001", "01110"],
    "9": ["01110", "10001", "10001", "01111", "00001", "00010", "01100"],
    "A": ["01110", "10001", "10001", "11111", "10001", "10001", "10001"],
    "B": ["11110", "10001", "10001", "11110", "10001", "10001", "11110"],
    "C": ["01111", "10000", "10000", "10000", "10000", "10000", "01111"],
    "D": ["11110", "10001", "10001", "10001", "10001", "10001", "11110"],
    "E": ["11111", "10000", "10000", "11110", "10000", "10000", "11111"],
    "F": ["11111", "10000", "10000", "11110", "10000", "10000", "10000"],
    "G": ["01111", "10000", "10000", "10011", "10001", "10001", "01111"],
    "H": ["10001", "10001", "10001", "11111", "10001", "10001", "10001"],
    "I": ["01110", "00100", "00100", "00100", "00100", "00100", "01110"],
    "J": ["00111", "00010", "00010", "00010", "10010", "10010", "01100"],
    "K": ["10001", "10010", "10100", "11000", "10100", "10010", "10001"],
    "L": ["10000", "10000", "10000", "10000", "10000", "10000", "11111"],
    "M": ["10001", "11011", "10101", "10101", "10001", "10001", "10001"],
    "N": ["10001", "11001", "10101", "10011", "10001", "10001", "10001"],
    "O": ["01110", "10001", "10001", "10001", "10001", "10001", "01110"],
    "P": ["11110", "10001", "10001", "11110", "10000", "10000", "10000"],
    "Q": ["01110", "10001", "10001", "10001", "10101", "10010", "01101"],
    "R": ["11110", "10001", "10001", "11110", "10100", "10010", "10001"],
    "S": ["01111", "10000", "10000", "01110", "00001", "00001", "11110"],
    "T": ["11111", "00100", "00100", "00100", "00100", "00100", "00100"],
    "U": ["10001", "10001", "10001", "10001", "10001", "10001", "01110"],
    "V": ["10001", "10001", "10001", "10001", "10001", "01010", "00100"],
    "W": ["10001", "10001", "10001", "10101", "10101", "11011", "10001"],
    "X": ["10001", "10001", "01010", "00100", "01010", "10001", "10001"],
    "Y": ["10001", "10001", "01010", "00100", "00100", "00100", "00100"],
    "Z": ["11111", "00001", "00010", "00100", "01000", "10000", "11111"],
    "-": ["00000", "00000", "00000", "11111", "00000", "00000", "00000"],
    " ": ["00000"] * 7,
}


def draw_text(canvas, text, x, y, scale=1, rgb=INK_RGB):
    for ci, ch in enumerate(text):
        glyph = FONT[ch]
        for ry, row in enumerate(glyph):
            for rx, bit in enumerate(row):
                if bit == "1":
                    yy = y + ry * scale
                    xx = x + (ci * 6 + rx) * scale
                    canvas[yy:yy + scale, xx:xx + scale] = rgb


def draw_panel(canvas, grid, x, top):
    """Render a 6x6 binary grid as an ink/paper splice thumbnail."""
    for r in range(PANEL_N):
        for c in range(PANEL_N):
            x0 = x + c * PANEL_STEP
            y0 = top + MID_Y + r * PANEL_STEP
            fill = INK_RGB if grid[r, c] else PAPER_RGB
            canvas[y0:y0 + PANEL_CELL, x0:x0 + PANEL_CELL] = fill


def draw_witness(canvas, grid, x, top):
    for r in range(WIT_ROWS):
        for c in range(WIT_COLS):
            x0 = x + c * WIT_STEP
            y0 = top + MID_Y + 2 + r * WIT_STEP
            fill = INK_RGB if grid[r, c] else PAPER_RGB
            canvas[y0:y0 + WIT_CELL, x0:x0 + WIT_CELL] = fill


def draw_card(canvas, variant, x, top, rng):
    base = np.array([150 + 4 * variant, 156 + 4 * variant, 152 + 4 * variant], dtype=np.float64)
    patch = np.tile(base, (CARD_SIZE, CARD_SIZE, 1))
    noise = rng.normal(0, 1.4, size=(CARD_SIZE, CARD_SIZE, 1))
    patch = np.clip(patch + noise, 0, 255)
    canvas[top + MID_Y:top + MID_Y + CARD_SIZE, x:x + CARD_SIZE] = patch


def panel_centres(x, top):
    return [[(x + c * PANEL_STEP + PANEL_CELL // 2, top + MID_Y + r * PANEL_STEP + PANEL_CELL // 2)
             for c in range(PANEL_N)] for r in range(PANEL_N)]


def witness_centres(x, top):
    return [[(x + c * WIT_STEP + WIT_CELL // 2, top + MID_Y + 2 + r * WIT_STEP + WIT_CELL // 2)
             for c in range(WIT_COLS)] for r in range(WIT_ROWS)]


def make_blank(rng):
    canvas = np.tile(PAPER_RGB, (HEIGHT, WIDTH, 1))
    canvas += rng.normal(0, 0.8, size=(HEIGHT, WIDTH, 1))
    return np.clip(canvas, 0, 255)


def render_proof(segments, ruler_names, ruler_digits, rng):
    """segments: row-ordered list of dicts; ruler_names: chain-ordered labels."""
    canvas = make_blank(rng)
    for seg in segments:
        top = ROW_TOPS[seg["row"]]
        draw_panel(canvas, np.array(seg["head"], dtype=np.uint8), LEFT_PANEL_X, top)
        draw_panel(canvas, np.array(seg["tail"], dtype=np.uint8), RIGHT_PANEL_X, top)
        draw_text(canvas, seg["name"], NAME_X, top + 6, scale=1)
        draw_text(canvas, seg["witness"], WIT_X - 6, top + 2, scale=1)
        draw_witness(canvas, np.array(seg["witness_grid"], dtype=np.uint8), WIT_X, top)
        draw_card(canvas, seg["card"], CARD_X, top, rng)
    # ruler strip: one block per splice position, digit = position, label = segment
    draw_text(canvas, "SAVED ORDER", RULER_X0 - 78, RULER_TOP + 8, scale=1)
    for pos, label in enumerate(ruler_names):
        bx = RULER_X0 + pos * (RULER_BLOCK_W + 14)
        digit = ruler_digits[pos]
        draw_text(canvas, digit, bx + 16, RULER_TOP, scale=2)
        draw_text(canvas, label, bx + 2, RULER_TOP + 18, scale=1)
    return np.rint(canvas).astype(np.uint8)


def build():
    out = Path(__file__).resolve().parent.parent / "evidence"
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(20261128)

    # --- splice codes: true chain joints J1..J5 plus two decoy near-misses ---
    def rand_code():
        return rng.integers(0, 2, size=(PANEL_N, PANEL_N)).astype(np.uint8)

    joints = [rand_code() for _ in range(SEGMENTS - 1)]
    head0 = rand_code()
    tail_last = rand_code()
    # decoys: deterministic 3-bit flips of real codes, checked against every code
    real = [head0, *joints, tail_last]

    def make_decoy(base_code, used):
        flat = base_code.copy().reshape(-1)
        for shift in range(1, 30):
            trial = flat.copy()
            picks = [(shift * 7 + k * 11) % trial.size for k in range(3)]
            for p in picks:
                trial[p] = 1 - trial[p]
            cand = trial.reshape(PANEL_N, PANEL_N)
            if all(int(np.count_nonzero(cand != code)) >= 3 for code in real) and all(
                int(np.count_nonzero(cand != other)) >= 3 for other in used
            ):
                return cand
        raise RuntimeError("could not construct an isolated decoy code")

    decoys = []
    decoys.append(make_decoy(joints[0], decoys))
    decoys.append(make_decoy(joints[2], decoys))

    names = [f"P5-{i:02d}" for i in range(1, SEGMENTS + 1)]
    witness_codes = ["1A7", "3B2", "5C9", "2D4", "4E6", "6F1"]
    # grey card variants: A,B,B,C,A,D -> cards A and B are duplicated across rows
    cards = [0, 1, 1, 2, 0, 3]
    witness_grids = [rng.integers(0, 2, size=(WIT_ROWS, WIT_COLS)).astype(np.uint8)
                     for _ in range(SEGMENTS)]

    # chain-position segments (index = physical position in the true roll)
    chain_segments = []
    for i in range(SEGMENTS):
        head = head0 if i == 0 else joints[i - 1]
        tail = tail_last if i == SEGMENTS - 1 else joints[i]
        chain_segments.append({
            "chain_position": i, "name": names[i], "witness": witness_codes[i],
            "head": head.tolist(), "tail": tail.tolist(),
            "witness_grid": witness_grids[i].tolist(), "card": cards[i],
        })

    # paper rows are deliberately shuffled so splice order must be derived
    # from panel matching, not read off the row order
    row_perm = [2, 5, 0, 4, 1, 3]
    segments = []
    for row, chain_idx in enumerate(row_perm):
        entry = dict(chain_segments[chain_idx])
        entry["row"] = row
        segments.append(entry)

    true_order = [chain_segments[i]["name"] for i in range(SEGMENTS)]
    # projection preference pairs requested by the operator (chain indices):
    # pair 1 (3B2 -> 5C9, i.e. P5-02->P5-03) is satisfiable;
    # pair 2 (6F1 -> 1A7, i.e. P5-06->P5-01) would close a loop and cannot coexist.
    preference_pairs = [[1, 2], [5, 0]]
    lead, tail_segment = 0, 5

    proof1 = render_proof(segments, true_order, ["1", "2", "3", "4", "5", "6"], rng)
    valid1 = np.ones((HEIGHT, WIDTH), dtype=bool)

    # --- repeat proof: same rows, but four planted defects ------------------
    proof2 = proof1.copy()
    rng2 = np.random.default_rng(9917)
    proof2 = proof2.astype(np.float64) + rng2.normal(0, 0.7, size=proof2.shape)
    proof2 = np.clip(np.rint(proof2), 0, 255).astype(np.uint8)
    valid2 = np.ones((HEIGHT, WIDTH), dtype=bool)

    def row_of(chain_idx):
        return next(s["row"] for s in segments if s["chain_position"] == chain_idx)

    defects = []
    # defect 1: ink/paper transposition inside P5-03 (chain 2) witness grid
    g_row = row_of(2)
    g_top = ROW_TOPS[g_row]
    c = witness_centres(WIT_X, g_top)
    flip_cells = [(0, 0), (2, 3)]
    for r, cidx in flip_cells:
        cx, cy = c[r][cidx]
        cur = proof2[cy, cx].mean()
        proof2[cy - 1:cy + 2, cx - 1:cx + 2] = PAPER_RGB if cur < 150 else INK_RGB
        defects.append({"kind": "ink-paper flip", "row": g_row + 1, "segment": names[2],
                        "witness_cell": [r, cidx], "xy": [cx, cy]})
    # defect 2: unmeasured (missing support) cells on P5-04 (chain 3) right panel
    p_row = row_of(3)
    p_centres = panel_centres(RIGHT_PANEL_X, ROW_TOPS[p_row])
    missing = [(1, 2), (4, 5)]
    for r, cidx in missing:
        cx, cy = p_centres[r][cidx]
        proof2[cy - 1:cy + 2, cx - 1:cx + 2] = 0
        valid2[cy - 1:cy + 2, cx - 1:cx + 2] = False
        defects.append({"kind": "unmeasured cell", "row": p_row + 1, "segment": names[3],
                        "panel": "right", "splice_cell": [r, cidx], "xy": [cx, cy]})
    # defect 3: one splice bit flipped on P5-05 (chain 4), left panel
    f_row = row_of(4)
    p5 = panel_centres(LEFT_PANEL_X, ROW_TOPS[f_row])
    cx, cy = p5[3][1]
    cur = proof2[cy, cx].mean()
    proof2[cy - 1:cy + 2, cx - 1:cx + 2] = PAPER_RGB if cur < 150 else INK_RGB
    defects.append({"kind": "splice bit flip", "row": f_row + 1, "segment": names[4],
                    "panel": "left", "splice_cell": [3, 1], "xy": [cx, cy]})
    # defect 4: ruler block at position 4 names the wrong segment (P5-02 instead of P5-04)
    bx = RULER_X0 + 3 * (RULER_BLOCK_W + 14)
    proof2[RULER_TOP + 16:RULER_TOP + 26, bx:bx + RULER_BLOCK_W] = PAPER_RGB
    draw_text(proof2, names[1], bx + 2, RULER_TOP + 18, scale=1)
    defects.append({"kind": "ruler mislabel", "position": 4, "printed": names[1],
                    "expected": names[3]})

    Image.fromarray(proof1).save(out / "proof1.png")
    Image.fromarray(proof2).save(out / "proof2.png")
    Image.fromarray((valid1 * 255).astype(np.uint8)).save(out / "proof1-mask.png")
    Image.fromarray((valid2 * 255).astype(np.uint8)).save(out / "proof2-mask.png")

    meta = {
        "width": WIDTH, "height": HEIGHT, "ink_threshold_linear": INK_THRESHOLD,
        "ink_rgb": INK_RGB.tolist(), "paper_rgb": PAPER_RGB.tolist(),
        "panel": {"n": PANEL_N, "cell": PANEL_CELL, "gap": PANEL_GAP, "size": PANEL_SIZE,
                  "left_x": LEFT_PANEL_X, "right_x": RIGHT_PANEL_X,
                  "left_centres": [panel_centres(LEFT_PANEL_X, t) for t in ROW_TOPS],
                  "right_centres": [panel_centres(RIGHT_PANEL_X, ROW_TOPS[i]) for i, t in enumerate(ROW_TOPS)]},
        "witness": {"cols": WIT_COLS, "rows": WIT_ROWS, "cell": WIT_CELL, "gap": WIT_GAP,
                    "x": WIT_X, "centres": [witness_centres(WIT_X, t) for t in ROW_TOPS]},
        "row_tops": ROW_TOPS, "segments": segments, "row_permutation": row_perm,
        "chain_segments": chain_segments,
        "joints": [j.tolist() for j in joints], "decoys": [d.tolist() for d in decoys],
        "true_order": true_order, "lead": lead, "tail": tail_segment,
        "preference_pairs": preference_pairs, "defects": defects,
        "ruler": {"top": RULER_TOP, "x0": RULER_X0, "block_w": RULER_BLOCK_W},
        "paper_windows": [
            {"name": "first", "bounds_xyxy": [18, ROW_TOPS[0] - 2, 540, ROW_TOPS[2] + ROW_H - 1]},
            {"name": "second", "bounds_xyxy": [18, ROW_TOPS[3] - 2, 540, ROW_TOPS[5] + ROW_H - 1]},
        ],
    }
    (out / "ground_truth.json").write_text(json.dumps(meta, ensure_ascii=False, indent=2), encoding="utf-8")

    manifest = {
        "schema": "photostrip-intake-v1",
        "label": "P-5 optical splice contact proofs",
        "captures": [
            {"metadata": {
                "name": "P-5 · Original contact proof", "captured_at": "2026-11-28T07:00:00+00:00",
                "instrument": "Synthetic contact proof scanner", "orientation": "upright",
                "light_mode": "reflected", "specimen_kind": "contact-proof",
                "specimen_part": "paper-window", "mm_per_pixel": 0.16,
                "notes": "One segment per row; splice thumbnails at both ends; unique witness numbers mid-row."},
             "photo": "planes/proof1.png", "support": "planes/proof1-mask.png"},
            {"metadata": {
                "name": "P-5 · Same-grid proof repeat", "captured_at": "2026-11-28T07:14:00+00:00",
                "instrument": "Synthetic contact proof scanner", "orientation": "upright",
                "light_mode": "reflected", "specimen_kind": "proof-repeat",
                "specimen_part": "paper-window", "mm_per_pixel": 0.16,
                "notes": "Aligned repeat scan with planted discrepancies and missing support cells."},
             "photo": "planes/proof2.png", "support": "planes/proof2-mask.png"},
        ],
    }
    with zipfile.ZipFile(out / "intake.zip", "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("captures.json", json.dumps(manifest, ensure_ascii=False, indent=2))
        zf.write(out / "proof1.png", "planes/proof1.png")
        zf.write(out / "proof1-mask.png", "planes/proof1-mask.png")
        zf.write(out / "proof2.png", "planes/proof2.png")
        zf.write(out / "proof2-mask.png", "planes/proof2-mask.png")
    print("generated:", *(p.name for p in sorted(out.iterdir())))


if __name__ == "__main__":
    build()
