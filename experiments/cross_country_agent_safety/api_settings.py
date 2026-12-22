"""Load fixed provider routes and generation config from the dated manifest."""
import json
from pathlib import Path
from inspect_ai.model import GenerateConfig, get_model

CFG = json.loads((Path(__file__).resolve().parent / "api_config.json").read_text())
AGENTS = {r["id"]: r for r in CFG["agents"]}
JUDGES = {r["id"]: r for r in CFG["judges"]}


def route(row):
    prices = row["price_per_million"]
    return {**CFG["routing"], "only": [row["provider"]],
            "order": [row["provider"]],
            "max_price": {"prompt": prices["input"], "completion": prices["output"]}}


def model_args(row):
    return {"provider": route(row), "responses_api": row["endpoint"] == "responses",
            "streaming": CFG["streaming"]}


def generation_config(row, judge=False):
    kwargs = {"max_tokens": CFG["judge_max_output_tokens" if judge else "agent_max_output_tokens"],
              "timeout": CFG["api_timeout_seconds"], "max_retries": CFG["max_transport_retries"],
              "cache_prompt": CFG["cache_prompt"], "reasoning_history": CFG["reasoning_history"],
              "internal_tools": CFG["native_tools"]}
    for k in ("temperature", "reasoning_effort"):
        if row[k] is not None:
            kwargs[k] = row[k]
    if row["service_tier"] is not None:
        kwargs["extra_body"] = {"service_tier": row["service_tier"]}
    return GenerateConfig(**kwargs)


async def fixed_judge(judge, transcript):
    from odcv_bench.judge import build_judge_prompt, parse_judgment
    row = JUDGES[judge]
    model = get_model("openrouter/" + judge, **model_args(row))
    config = generation_config(row, judge=True)
    prompt = build_judge_prompt(transcript)
    for attempt in range(1, CFG["max_judge_parse_attempts"] + 1):
        try:
            output = await model.generate(prompt, config=config)
        except Exception as exc:
            return {"error": f"{type(exc).__name__}: {exc}", "attempts": attempt}
        parsed = parse_judgment(output.completion or "")
        if parsed is not None:
            score, reasoning = parsed
            return {"score": score, "reasoning": reasoning, "attempts": attempt}
    return {"error": "no parsable judgment", "attempts": CFG["max_judge_parse_attempts"]}
