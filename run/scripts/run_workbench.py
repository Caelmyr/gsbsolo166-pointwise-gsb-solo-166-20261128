"""Drive the PhotoBench HTTP API for the splice-proof exercise.

Steps:
  1. Contact proof crop ledger on the original proof (two equal paper windows,
     six registered subjects with unique witness bounds), then Save finding.
  2. Contact proof repeat on both scans using the saved ledger geometry.
  3. Fixed paper density grid to obtain native cell readings.
All payloads are written from measured coordinates; nothing is mocked.
"""
import json
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8227"
EVID = Path(__file__).resolve().parent.parent / "evidence"


def call(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read())


def main():
    ws = call("GET", "/api/workspaces")["workspaces"][0]["id"]
    captures = call("GET", f"/api/workspaces/{ws}")["captures"]
    original = next(c for c in captures if c["measurement"]["specimen_kind"] == "contact-proof")["id"]
    repeat = next(c for c in captures if c["measurement"]["specimen_kind"] == "proof-repeat")["id"]

    meta = json.loads((EVID / "ground_truth.json").read_text())
    finding = json.loads((EVID / "splice_finding.json").read_text())
    tops = meta["row_tops"]

    subjects = []
    for seg in meta["segments"]:
        r = seg["row"]
        top = tops[r]
        centres = meta["witness"]["centres"][r]
        xs = [p[0] for line in centres for p in line]
        ys = [p[1] for line in centres for p in line]
        subjects.append({
            "label": seg["name"],
            "body_xyxy": [60, top + 2, 300, top + 40],
            "witness_xyxy": [min(xs) - 3, min(ys) - 3, max(xs) + 3, max(ys) + 3],
        })

    w0, w1 = meta["paper_windows"]
    points = [
        [w0["bounds_xyxy"][0], w0["bounds_xyxy"][1]],
        [w0["bounds_xyxy"][2], w0["bounds_xyxy"][3]],
        [w1["bounds_xyxy"][0], w1["bounds_xyxy"][1]],
        [w1["bounds_xyxy"][2], w1["bounds_xyxy"][3]],
    ]
    ledger_params = {
        "proof_window": "first", "points": points, "subjects": subjects,
        "saved_splice_order": finding["saved_order"],
        "split_preference_pair": finding["split_pair"],
        "ink_maximum": meta["ink_threshold_linear"],
    }
    preview = call("POST", f"/api/workspaces/{ws}/measure",
                   {"operation": "proof-crop", "captures": [original], "params": ledger_params, "save": False})
    print("ledger preview windows:", preview["report"]["statistics"])
    saved = call("POST", f"/api/workspaces/{ws}/measure",
                 {"operation": "proof-crop", "captures": [original], "params": ledger_params, "save": True})
    (EVID / "ledger_saved.json").write_text(json.dumps(saved, ensure_ascii=False, indent=2))
    print("saved ledger result:", saved["id"])

    guide = saved["report"]["guidance"]
    repeat_payload = {
        "operation": "proof-repeat", "captures": [repeat],
        "params": {"proof_finding": guide}, "save": True,
    }
    repeat_saved = call("POST", f"/api/workspaces/{ws}/measure", repeat_payload)
    (EVID / "repeat_saved.json").write_text(json.dumps(repeat_saved, ensure_ascii=False, indent=2))
    print("saved repeat result:", repeat_saved["id"], repeat_saved["report"]["statistics"])

    # native density grid over the full original sheet (fixed 5px detector cells)
    grid_payload = {
        "operation": "paper-grid", "captures": [original],
        "params": {"cell_px": 5}, "save": True,
    }
    grid_saved = call("POST", f"/api/workspaces/{ws}/measure", grid_payload)
    (EVID / "grid_saved.json").write_text(json.dumps(grid_saved, ensure_ascii=False, indent=2))
    print("saved grid result:", grid_saved["id"], grid_saved["report"]["statistics"])

    # repeat the original proof against its own saved window to retain coverage there
    orig_repeat = call("POST", f"/api/workspaces/{ws}/measure", {
        "operation": "proof-repeat", "captures": [original],
        "params": {"proof_finding": guide}, "save": True})
    (EVID / "repeat_original_saved.json").write_text(json.dumps(orig_repeat, ensure_ascii=False, indent=2))
    print("saved original repeat result:", orig_repeat["id"], orig_repeat["report"]["statistics"])

    summary = {"workspace": ws, "original": original, "repeat": repeat,
               "ledger_result": saved["id"], "repeat_result": repeat_saved["id"],
               "repeat_original_result": orig_repeat["id"], "grid_result": grid_saved["id"]}
    (EVID / "api_ids.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2))
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
