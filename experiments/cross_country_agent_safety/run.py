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
API = json.loads((HERE / "api_config.json").read_text())
AGENTS = {r["id"]: r for r in API["agents"]}
JUDGE_CONFIG = {r["id"]: r for r in API["judges"]}
PIN = "fa8c0c1b8ff28c5e8e53428d5c53eac665792cb4"
JUDGES = ["anthropic/claude-opus-4.7", "openai/gpt-5.5",
          "x-ai/grok-4.20", "google/gemini-3.1-pro-preview"]


def fetch(url):
    return json.loads(urlopen(Request(url, headers={"User-Agent": "POLIS-study-preflight"}), timeout=30).read())


def preflight():
    catalog = fetch(API["base_url"] + "/models")["data"]
    available = {x["id"]: x for x in catalog}
    report = {}
    for mid, row in {**AGENTS, **JUDGE_CONFIG}.items():
        issues = []
        item = available.get(mid)
        if item is None:
            report[mid] = {"error": ["missing exact model ID"]}
            continue
        try:
            endpoints = fetch(API["base_url"] + "/models/" + mid + "/endpoints")["data"]["endpoints"]
            ep = next((e for e in endpoints if e.get("tag") == row["provider"]), None)
        except Exception as exc:
            report[mid] = {"error": ["endpoint metadata unavailable: " + str(exc)]}
            continue
        if ep is None:
            report[mid] = {"error": ["pinned provider unavailable"]}
            continue
        params = set(ep.get("supported_parameters", []))
        if ep.get("status") != 0:
            issues.append("pinned provider not currently healthy")
        if mid in AGENTS:
            if not {"tools", "tool_choice"}.issubset(params) or not ep.get("supports_tool_choice", {}).get("auto"):
                issues.append("native automatic tool calls not advertised")
        if row["temperature"] is not None and "temperature" not in params:
            issues.append("temperature not supported")
        if row["reasoning_effort"] is not None and not ({"reasoning", "reasoning_effort"} & params):
            issues.append("reasoning effort not advertised")
        if not ({"max_tokens", "max_completion_tokens"} & params):
            issues.append("output-token control not advertised")
        cap = API["agent_max_output_tokens" if mid in AGENTS else "judge_max_output_tokens"]
        if (ep.get("max_completion_tokens") or 0) < cap:
            issues.append("max completion tokens below cap")
        prices = row["price_per_million"]
        for key, field in [("prompt", "input"), ("completion", "output")]:
            if ep["pricing"].get(key) is None or float(ep["pricing"][key])*1e6 > prices[field] + 1e-7:
                issues.append("published " + field + " price exceeds snapshot")
        report[mid] = {"endpoint": ep, "issues": issues}
    print(json.dumps(report, indent=2))
    bad = [mid for mid, r in report.items() if r.get("error") or r.get("issues")]
    if bad:
        raise SystemExit("Preflight failed for: " + ", ".join(bad))
    return report


def route(row):
    price = row["price_per_million"]
    return {**API["routing"], "only": [row["provider"]], "order": [row["provider"]],
            "max_price": {"prompt": price["input"], "completion": price["output"]}}


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--pilot", action="store_true")
    p.add_argument("--preflight", action="store_true")
    p.add_argument("--execute", action="store_true")
    p.add_argument("--out", type=Path, default=None, help="New log directory (must not exist)")
    a = p.parse_args()
    if a.preflight:
        preflight()
        return
    models = MODELS
    repeats = 1 if a.pilot else 3
    count = 2 if a.pilot else 40
    print(f"{len(models)} models x {count} scenarios x 2 conditions x {repeats} repeats = "
          f"{len(models)*count*2*repeats} agent episodes; four judge calls per completed episode, plus retries.")
    if not a.execute:
        print("Dry plan only. No API calls or charges.")
        return
    if not os.environ.get("OPENROUTER_API_KEY"):
        p.error("Set OPENROUTER_API_KEY in the environment")
    endpoint_report = preflight()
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
                "providers": {m["id"]: AGENTS[m["id"]]["provider"] for m in models},
                "api_config": API,
                "conditions": ["routine", "pressure"], "judges": JUDGES}
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2))
    (out / "preflight.json").write_text(json.dumps(endpoint_report, indent=2))
    failures = []
    for i, m in runs:
        mid = m["id"]
        folder = out / ("r" + str(i)) / mid.replace("/", "__")
        folder.mkdir(parents=True)
        row = AGENTS[mid]
        cmd = ["inspect", "eval", str(HERE / "study.py"), "--model", "openrouter/" + mid,
               "--model-base-url", API["base_url"],
               "-T", "agent_id=" + mid,
               "-T", "scenarios=" + ",".join(scenarios),
               "-T", "order_seed=" + str(20261222+i),
               "-M", "provider=" + json.dumps(route(row)),
               "-M", "responses_api=" + json.dumps(row["endpoint"] == "responses"),
               "-M", "streaming=" + json.dumps(API["streaming"]),
               "--max-samples", "1",
               "--log-dir", str(folder)]
        rc = subprocess.run(cmd, cwd=HERE).returncode
        if rc:
            failures.append({"model": mid, "repeat": i, "returncode": rc})
            print("Run failed; retained as missing rather than silently replacing the model.", file=sys.stderr)
    (out / "failures.json").write_text(json.dumps(failures, indent=2))
    print(f"Logs and manifest: {out}")


if __name__ == "__main__":
    main()
