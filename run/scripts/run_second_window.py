"""Save the second paper window ledger and its repeat (covers pending cells)."""
import json
import urllib.request
from pathlib import Path

BASE = "http://127.0.0.1:8227"
EVID = Path(__file__).resolve().parent.parent / "evidence"


def call(method, url, payload=None):
    data = json.dumps(payload).encode() if payload is not None else None
    req = urllib.request.Request(BASE + url, data=data, method=method,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req) as resp:
            return json.loads(resp.read())
    except urllib.error.HTTPError as exc:
        print(exc.code, exc.read().decode())
        raise


def main():
    ids = json.loads((EVID / "api_ids.json").read_text())
    ws, original, repeat = ids["workspace"], ids["original"], ids["repeat"]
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
    points = [[w0["bounds_xyxy"][0], w0["bounds_xyxy"][1]], [w0["bounds_xyxy"][2], w0["bounds_xyxy"][3]],
              [w1["bounds_xyxy"][0], w1["bounds_xyxy"][1]], [w1["bounds_xyxy"][2], w1["bounds_xyxy"][3]]]
    params = {"proof_window": "second", "points": points, "subjects": subjects,
              "saved_splice_order": finding["saved_order"],
              "split_preference_pair": finding["split_pair"], "ink_maximum": meta["ink_threshold_linear"]}
    ledger2 = call("POST", f"/api/workspaces/{ws}/measure",
                   {"operation": "proof-crop", "captures": [original], "params": params, "save": True})
    print("second ledger:", ledger2["id"], ledger2["report"]["statistics"])
    guide2 = ledger2["report"]["guidance"]
    rep2 = call("POST", f"/api/workspaces/{ws}/measure", {
        "operation": "proof-repeat", "captures": [repeat],
        "params": {"proof_finding": guide2}, "save": True})
    print("second-window repeat:", rep2["id"], rep2["report"]["statistics"])
    ids["ledger2_result"] = ledger2["id"]
    ids["repeat2_result"] = rep2["id"]
    (EVID / "api_ids.json").write_text(json.dumps(ids, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
