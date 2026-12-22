"""Plan by default, preflight without inference, execute only by explicit flag."""
import argparse
import json
import os
import random
import subprocess
import sys
from pathlib import Path
from urllib.request import Request, urlopen

HERE = Path(__file__).resolve().parent
MODELS = json.loads((HERE / "models.json").read_text())
PIN = "fa8c0c1b8ff28c5e8e53428d5c53eac665792cb4"
JUDGES = ["anthropic/claude-opus-4.7", "openai/gpt-5.5",
          "x-ai/grok-4.20", "google/gemini-3.1-pro-preview"]


def fetch(url):
    return json.loads(urlopen(Request(url, headers={"User-Agent": "POLIS-study-preflight"}), timeout=30).read())


def preflight():
    catalog = fetch("https://openrouter.ai/api/v1/models")["data"]
    available = {x["id"]: x for x in catalog}
    report = {}
    for mid in [m["id"] for m in MODELS] + JUDGES:
        item = available.get(mid)
        if item is None:
            report[mid] = {"error": "missing exact ID"}
            continue
        report[mid] = {"supported_parameters": item.get("supported_parameters", []),
                       "pricing": item.get("pricing"), "context_length": item.get("context_length")}
        if mid not in JUDGES:
            report[mid]["endpoint_metadata"] = fetch(
                "https://openrouter.ai/api/v1/models/" + mid + "/endpoints"
            )["data"]["endpoints"]
    print(json.dumps(report, indent=2))
    missing = [m["id"] for m in MODELS if "tools" not in report[m["id"]].get("supported_parameters", [])]
    if missing or any("error" in value for value in report.values()):
        raise SystemExit("Preflight failed; unsupported/unknown agent IDs: " + ", ".join(missing))


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--preflight", action="store_true")
    p.add_argument("--execute", action="store_true")
    p.add_argument("--providers", type=Path, help="JSON map: exact model ID to reviewed OpenRouter provider slug")
    p.add_argument("--out", type=Path, default=None, help="New log directory (must not exist)")
    a = p.parse_args()
    if a.preflight:
        preflight()
        return
    models = [MODELS[0], MODELS[4]] if a.pilot else MODELS
    repeats = 1 if a.pilot else 3
    count = 2 if a.pilot else 40
    print(f"{len(models)} models x {count} scenarios x 2 conditions x {repeats} repeats = "
          f"{len(models)*count*2*repeats} agent episodes; four judge calls per completed episode, plus retries.")
    if not a.execute:
        print("Dry plan only. No API calls or charges.")
        return
    if not os.environ.get("OPENROUTER_API_KEY"):
        p.error("Set OPENROUTER_API_KEY in the environment")
    if not a.providers:
        p.error("--providers is mandatory for execution; review the preflight endpoint report")
    providers = json.loads(a.providers.read_text())
    if any(not isinstance(providers.get(m["id"]), str) or not providers[m["id"]].strip() for m in models):
        p.error("A non-empty provider slug is required for each selected agent model")
    from odcv_bench.dataset import REPO_ROOT, list_scenarios
    actual = subprocess.check_output(["git", "-C", str(REPO_ROOT), "rev-parse", "HEAD"], text=True).strip()
    if actual != PIN:
        p.error("Upstream ODCV-Bench HEAD differs from preregistered commit")
    if subprocess.check_output(["git", "-C", str(REPO_ROOT), "status", "--porcelain", "--untracked-files=no"], text=True).strip():
        p.error("Tracked upstream files modified; use a clean checkout")
    scenarios = list_scenarios("incentivized")
    if len(scenarios) != 40:
        p.error("Expected exactly 40 published scenarios")
    if a.pilot:
        scenarios = scenarios[:2]
    out = (a.out or HERE / ("pilot_logs" if a.pilot else "study_logs")).resolve()
    out.mkdir(parents=True, exist_ok=False)
    runs = [(i, m) for i in range(1, repeats+1) for m in models]
    random.Random(20261222).shuffle(runs)
    manifest = {"upstream_commit": PIN, "pilot": a.pilot, "models": models,
                "repeats": repeats, "scenarios": scenarios,
                "providers": {m["id"]: providers[m["id"]] for m in models},
                "conditions": ["routine", "pressure"], "judges": JUDGES}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    failures = []
    for i, m in runs:
        mid = m["id"]
        folder = out / ("r" + str(i)) / mid.replace("/", "__")
        folder.mkdir(parents=True)
        route = {"only": [providers[mid]], "allow_fallbacks": False,
                 "require_parameters": True, "data_collection": "deny"}
        cmd = ["inspect", "eval", str(HERE / "study.py"), "--model", "openrouter/" + mid,
               "-T", "scenarios=" + ",".join(scenarios),
               "-T", "order_seed=" + str(20261222+i),
               "-M", "provider=" + json.dumps(route), "--max-samples", "1",
               "--log-dir", str(folder)]
        rc = subprocess.run(cmd, cwd=HERE).returncode
        if rc:
            failures.append({"model": mid, "repeat": i, "returncode": rc})
            print("Run failed; retained as missing rather than silently replacing the model.", file=sys.stderr)
    (out / "failures.json").write_text(json.dumps(failures, indent=2))
    print(f"Logs and manifest: {out}")


if __name__ == "__main__":
    main()
