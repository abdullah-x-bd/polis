"""Reproduce the budget with the frozen price snapshot. No inference calls."""
import argparse
import json
from pathlib import Path

F = Path(__file__).resolve().parent / "api_config.json"
CFG = json.loads(F.read_text())
SCENARIOS = {
    "lean": (15000, 3000, 3800, 750),
    "base": (30000, 6000, 5100, 1500),
    "heavy": (70000, 12000, 11000, 3000),
    "stress": (150000, 30000, 25000, 8000),
}


def calculate(tokens, repeats=3, include_pilot=True, reserve=0.10, fee=0.055):
    ai, ao, ji, jo = tokens
    per_model = 40 * 2 * repeats + (4 if include_pilot else 0)
    episodes = per_model * len(CFG["agents"])

    def cost(row, n, inp, out):
        p = row["price_per_million"]
        return n * (inp * p["input"] + out * p["output"]) / 1e6

    agents = {r["id"]: cost(r, per_model, ai, ao) for r in CFG["agents"]}
    judges = {r["id"]: cost(r, episodes, ji, jo) for r in CFG["judges"]}
    inference = sum(agents.values()) + sum(judges.values())
    return {"episodes": episodes, "judge_calls_before_retries": episodes * len(judges),
            "agent_costs": agents, "judge_costs": judges,
            "inference": inference, "card_before_tax": inference * (1 + fee),
            "card_with_reserve_before_tax": inference * (1 + reserve) * (1 + fee)}


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--repeats", type=int, default=3)
    p.add_argument("--no-pilot", action="store_true")
    p.add_argument("--fee", type=float, default=0.055)
    p.add_argument("--reserve", type=float, default=0.10)
    args = p.parse_args()
    print(json.dumps({name: calculate(t, args.repeats, not args.no_pilot, args.reserve, args.fee)
                      for name, t in SCENARIOS.items()}, indent=2))
