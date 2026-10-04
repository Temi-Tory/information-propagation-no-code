#!/usr/bin/env python3
"""Upload the staged example networks to a running server, mark them as read-only examples,
and run every analysis each one supports (warm-up + tractability check).

    python3 preload.py --api http://127.0.0.1:8080 --staging <build_preload.py out dir> \
                       --uploads-dir <server>/temp_uploads [--only net3,KarlNetwork] \
                       [--no-upload] [--no-analyses] [--timeout 600] [--csv timings.csv]

Upload is idempotent: a network whose name already exists as a protected example is reused.
Marking writes `protected`/`group`/`group_order`/`description` into that session's
session.json directly, so this must run on the server host (no endpoint can set them).

Analyses mirror what the UI sends: /network-structure once, then per scenario folder
/probability-propagation (exact inference + diamonds), /flow-analysis (UI default options),
/critical-path-analysis. Timings include first-call JIT compilation and share one warm
process, so they are a tractability check, not reportable performance numbers.
Standard library only.
"""
import argparse
import csv
import json
import time
import urllib.error
import urllib.request
import uuid
from pathlib import Path

FLOW_OPTIONS = {
    "algorithm": "dinic", "tol": 1e-10, "kFailure": 2, "cutLimit": 1000, "pathLimit": 10000,
    "combinationLimit": 10000, "maxDepth": 64, "targetFlow": None, "degradationScenarios": None,
    "includeNodeCapacities": True,
}


def request(api, method, path, body=None, headers=None, timeout=60):
    req = urllib.request.Request(api + path, data=body, method=method, headers=headers or {})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        try:
            return e.code, json.loads(e.read() or b"{}")
        except ValueError:
            return e.code, {}


def post_json(api, path, payload, timeout):
    return request(api, "POST", path, json.dumps(payload).encode(),
                   {"Content-Type": "application/json"}, timeout)


def wait_healthy(api, max_wait=600):
    deadline = time.time() + max_wait
    while time.time() < deadline:
        try:
            if request(api, "GET", "/health", timeout=5)[0] == 200:
                return True
        except OSError:
            pass
        time.sleep(5)
    return False


def upload(api, net_dir: Path):
    boundary = uuid.uuid4().hex
    parts = []
    for f in sorted(p for p in net_dir.rglob("*") if p.is_file()):
        name = f"{net_dir.name}/{f.relative_to(net_dir).as_posix()}"
        parts.append(
            f'--{boundary}\r\nContent-Disposition: form-data; name="files"; filename="{name}"\r\n'
            f"Content-Type: application/octet-stream\r\n\r\n".encode() + f.read_bytes() + b"\r\n"
        )
    body = b"".join(parts) + f"--{boundary}--\r\n".encode()
    status, resp = request(api, "POST", "/upload", body,
                           {"Content-Type": f"multipart/form-data; boundary={boundary}"}, timeout=300)
    if status != 200 or not resp.get("success"):
        raise RuntimeError(f"upload of {net_dir.name} failed: {status} {resp.get('message')}")
    return resp["upload_id"], resp["network_path"]


def mark(uploads_dir: Path, session_id, entry):
    path = uploads_dir / session_id / "session.json"
    meta = json.loads(path.read_text(encoding="utf-8"))
    meta.update(protected=True, group=entry["group"], group_order=entry["group_order"],
                description=entry["description"], network_name=entry["folder"])
    path.write_text(json.dumps(meta), encoding="utf-8")


def scenarios(net_dir: Path):
    """{scenario folder (relative, '' for root): {role: relative file path}}"""
    out = {}
    for f in sorted(net_dir.rglob("*.json")):
        n = f.name.lower()
        role = ("nodepriors" if "nodeprior" in n else "linkprobs" if "linkprob" in n
                else "capacities" if "capacit" in n else "cpm" if "cpm" in n else None)
        if role:
            rel = f.relative_to(net_dir)
            out.setdefault(rel.parent.as_posix().strip("."), {})[role] = rel.as_posix()
    return out


def is_pbox(net_dir: Path, rel_path: str) -> bool:
    """True if a prior file is p-box valued: by its own data_type ("pbox",
    "ProbabilityBoundsAnalysis.pbox"), whatever its folder is called."""
    try:
        dtype = str(json.loads((net_dir / rel_path).read_text(encoding="utf-8")).get("data_type", ""))
    except (OSError, ValueError):
        dtype = ""
    return "pbox" in dtype.lower().replace("-", "")


def run_analyses(api, net_dir: Path, network_path, timeout, writer, skip_pbox=False):
    edges = next(net_dir.glob("*.[Ee][Dd][Gg][Ee][Ss]")).name
    base = {"networkPath": network_path, "edgesFilePath": edges}
    jobs = [("", "structure", "/network-structure", dict(base))]
    for scen, files in scenarios(net_dir).items():
        if "nodepriors" in files and "linkprobs" in files:
            if skip_pbox and is_pbox(net_dir, files["nodepriors"]):
                writer.writerow([net_dir.name, scen or "(root)", "reliability", "skipped: p-box", 0])
                print(f"  {'reliability':11} {scen or '(root)':32}      -    skipped (p-box)", flush=True)
                continue
            jobs.append((scen, "reliability", "/probability-propagation", {
                **base, "nodepriorsPath": files["nodepriors"], "linkprobsPath": files["linkprobs"],
                "includeExactInference": True, "includeDiamondAnalysis": True}))
        if "capacities" in files:
            jobs.append((scen, "flow", "/flow-analysis", {
                **base, "capacitiesPath": files["capacities"], "analysisOptions": FLOW_OPTIONS}))
        if "cpm" in files:
            jobs.append((scen, "schedule", "/critical-path-analysis", {**base, "cpmPath": files["cpm"]}))

    worst = "ok"
    for scen, kind, path, payload in jobs:
        t0 = time.time()
        try:
            status, resp = post_json(api, path, payload, timeout)
            result = "ok" if status == 200 and resp.get("success", True) else f"error {status}: {resp.get('error') or resp.get('message')}"
        except (TimeoutError, OSError) as e:
            result = f"failed: {type(e).__name__} {e}"
        secs = round(time.time() - t0, 2)
        writer.writerow([net_dir.name, scen or "(root)", kind, result, secs])
        print(f"  {kind:11} {scen or '(root)':32} {secs:8.2f}s  {result[:90]}", flush=True)
        if result != "ok":
            worst = result
            if not wait_healthy(api):
                raise RuntimeError("server did not come back")
    return worst


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--api", required=True)
    ap.add_argument("--staging", required=True, type=Path)
    ap.add_argument("--uploads-dir", type=Path)
    ap.add_argument("--only", default="")
    ap.add_argument("--no-upload", action="store_true")
    ap.add_argument("--no-analyses", action="store_true")
    ap.add_argument("--timeout", type=int, default=600)
    ap.add_argument("--skip-pbox", action="store_true",
                    help="don't run p-box reliability scenarios (minutes each); they're cached when first run on the site")
    ap.add_argument("--csv", type=Path, default=Path("preload_timings.csv"))
    a = ap.parse_args()

    manifest = json.loads((a.staging / "manifest.json").read_text(encoding="utf-8"))
    only = {s for s in a.only.split(",") if s}
    if not wait_healthy(a.api):
        raise SystemExit("server not reachable")

    _, listing = request(a.api, "GET", "/sessions")
    existing = {s["network_name"]: s for s in listing.get("sessions", []) if s.get("protected")}

    with a.csv.open("w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["network", "scenario", "analysis", "result", "seconds"])
        for entry in manifest:
            name = entry["folder"]
            if only and name not in only:
                continue
            net_dir = a.staging / name
            print(f"{name}", flush=True)
            if name in existing:
                sid, network_path = existing[name]["session_id"], existing[name]["network_path"]
            elif a.no_upload:
                print("  not uploaded, skipping")
                continue
            else:
                sid, network_path = upload(a.api, net_dir)
                if a.uploads_dir:
                    mark(a.uploads_dir, sid, entry)
            if not a.no_analyses:
                run_analyses(a.api, net_dir, network_path, a.timeout, writer, skip_pbox=a.skip_pbox)
                fh.flush()
    print(f"timings: {a.csv}")


if __name__ == "__main__":
    main()
