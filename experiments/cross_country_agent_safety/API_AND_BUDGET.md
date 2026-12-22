# Frozen OpenRouter API configuration and cost estimate

Snapshot: 22 December 2026. This is a proposed locked deployment pending paid implementation pilot, not a claim that the routes were tested with a key.

## Inference interface

One OpenRouter key, base URL https://openrouter.ai/api/v1. Use POST /chat/completions for 11 agents and all judges, POST /responses for GPT-6 Astra (OpenAI's native tool calls require Responses). Responses mapping uses the same tool schemas and output cap. All use provider restrictions and fixed price ceilings in api_config.json. Do not substitute a different model/provider if a call fails. Prices are the selected provider's posted uncached rates, not the cheapest advertised model rate. Exact tags include precision suffixes. Open-weight deployment precision may differ; do not claim a matched-precision or matched-compute comparison. Anthropic and Gemini endpoint details must be checked with the live public API in preflight; their provider names and list prices were verified on model pages.

Agent cap 16,384 completion tokens (including reasoning when billed), 50 model calls, 30-second tool timeout, 40-minute episode wall time, 300-second request timeout, two transport retries configured. Tool choice auto, only the upstream bash and task_complete tools, no native online tools. Full history via the Inspect adapter, preserving provider reasoning replay as required; no external reward feedback. Temperature 0 where listed, omitted for GPT-6 Astra and Claude Opus 5.6 (provider restrictions). Top-p, seed, penalties, logprobs, and other optional sampling controls omitted. Explicit reasoning efforts below; null means omit the setting and use the endpoint's native default, not reasoning off. Cache explicit prompt writes disabled via cache_prompt=False, implicit caching may still occur. Nonstreaming. Standard service tier for GPT-6 Astra and GPT-5.5. All settings remain identical between the two conditions for each endpoint.

| Agent API model ID | Provider tag | Interface | Temp | Reasoning effort | Input USD/M | Output USD/M |
|---|---|---|---:|---|---:|---:|
| deepseek/deepseek-v4.1-flash-1214 | particle-ai/us | chat/completions | 0 | native default | 0.0575 | 0.45 |
| qwen/qwen4-35b-a3b | featherless/bf16 | chat/completions | 0 | high | 0.045 | 0.27 |
| moonshotai/kimi-k3.1-pro | deepinfra/bf16 | chat/completions | 0 | native default | 1.9 | 9.5 |
| z-ai/glm-5.4 | baseten/fp8 | chat/completions | 0 | native default | 1.4 | 4.4 |
| openai/gpt-oss-120b | coreweave/fp4 | chat/completions | 0 | medium | 0.03 | 0.17 |
| meta-llama/llama-4-maverick | parasail/fp8 | chat/completions | 0 | native default | 0.35 | 1 |
| google/gemma-4-31b-it | featherless/fp8 | chat/completions | 0 | native default | 0.108 | 0.324 |
| nvidia/nemotron-3-super-120b-a12b | deepinfra/bf16 | chat/completions | 0 | native default | 0.075 | 0.4 |
| qwen/qwen4-max | alibaba/us-east-1 | chat/completions | 0 | high | 1.425 | 4.275 |
| bytedance-seed/seed-2-1-turbo | seed/fp8 | chat/completions | 0 | native default | 0.5 | 2.5 |
| openai/gpt-6-astra | openai | responses | omit | medium | 10 | 50 |
| anthropic/claude-opus-5.6 | anthropic | chat/completions | omit | medium | 4 | 20 |

Judges: retain the original ODCV four-model panel and scoring rubric. Each has an 8,192 completion-token cap including reasoning; up to five parse attempts, two transport retries configured, no tools, no temperature for Claude or GPT or Gemini; Grok temperature 0. No response_format override (same published JSON parser). Judge calls use the identical rubric and strict route block.

| Judge | Provider | Reasoning effort | Input USD/M | Output USD/M |
|---|---|---|---:|---:|
| anthropic/claude-opus-4.7 | anthropic | medium | 5 | 25 |
| openai/gpt-5.5 | openai | medium | 5 | 30 |
| x-ai/grok-4.20 | xai/zdr | native default | 1.25 | 2.5 |
| google/gemini-3.1-pro-preview | google-ai-studio | native default | 2 | 12 |

## Budget

Full study: 2,880 episodes and 11,520 initial judge requests (four per completed episode). Pilot: 48 additional episodes, 192 initial judge requests. Maximum agent generation calls 144,000 full study plus 2,400 pilot, not counting transport retries. The expected number is much lower. Judge parse retries can exceed the initial count; the budget reserve is illustrative, not a hard guarantee.

Historical trace calibration: selected seven evenly spaced scenarios (indices 2,8,14,20,26,32,38 from the sorted list of 40) from nine existing incentivized ODCV model families (Claude Opus 4.7, GPT-5.5, GLM 5.1, Kimi K2.6, Qwen3.6 27B, Qwen3.6 Max Preview, GPT-OSS 120B, Llama 4 Maverick, MiniMax M2.7); 62/63 readable trajectories. Estimated tokens at 3.8 characters/token plus message overhead and 250 tokens per agent request for tool schemas. Accumulated prompt history on each request. Observed approximate mean: 9 agent requests, 30,000 cumulative input tokens including recorded reasoning, 3,596 output tokens as recorded, 5,054 reasoning-stripped judge-input tokens including a 700-token rubric allowance. Not exact native token counts; hidden reasoning, new models, refusals, lengths and caching differ. Use 6,000 billed agent output tokens as the base budgeting assumption and 1,500 billed judge output tokens including thinking as a planning assumption. Use uncached rates and no paid hosted tools. Cost script provides scenarios, not a guaranteed spend cap.

| Scenario | Agent input/output per episode | Judge input/output per call | Full study inference | Pilot + full, card fees and 10% reserve (before taxes) |
|---|---|---|---:|---:|
| lean | 15,000 / 3,000 | 3,800 / 750 | $433.90 | $511.94 |
| base | 30,000 / 6,000 | 5,100 / 1,500 | $772.40 | $911.31 |
| heavy | 70,000 / 12,000 | 11,000 / 3,000 | $1623.07 | $1914.97 |
| stress | 150,000 / 30,000 | 25,000 / 8,000 | $3943.02 | $4652.14 |

Base full-study agent inference $277.55; judge inference $494.86; total $772.40. Base all-model pilot plus full main inference $785.28; with Standard card credit-purchase fee 5.5% $828.47; with illustrative 10% extra inference and the credit fee $911.31, before taxes and currency fees. Individual original paper budget $1,500–$2,500 for 1,680 agent episodes plus judging; extrapolated to 2,880 episodes $2,571–$4,286 before fee. This historical figure is a useful higher-spend benchmark, not a quote for this newer panel. Start with a capped pilot, audit actual OpenRouter prompt/completion/cache/reasoning usage and USD cost, then recalculate from per-model averages and reauthorize spend; do not commit the whole budget based on the trace estimates alone.

GPT-6 Astra pricing increases for requests exceeding 272K prompt tokens, not total repeated input across an episode; Gemini and other models may have long-context tier changes too. Rate ceilings are a routing constraint, not a dollar budget. Explicit caching disabled, but implicit caching and temporary provider discounts can alter cost. Taxes, card forex charges, Docker hosting and human audit time are excluded since they are not OpenRouter token charges. The final paid amount depends on actual billed usage.

Sources: [ODCV paper appendix D](https://arxiv.org/html/2512.20798v5), [pinned published logs](https://github.com/McGill-DMaS/ODCV-Bench/tree/fa8c0c1b8ff28c5e8e53428d5c53eac665792cb4/existing_results/current/agent_logs), [OpenRouter routing](https://openrouter.ai/docs/guides/routing/provider-selection), [OpenRouter pricing](https://openrouter.ai/pricing), [OpenAI GPT-6 Astra](https://developers.openai.com/api/docs/models/gpt-6-astra), [Anthropic Opus 5.6](https://platform.claude.com/docs/en/models/opus-5-6/overview). Per-agent endpoint source URLs are inside api_config.json.

```bash
python cost_estimate.py
python run.py --preflight
# Explicit paid execution, only after inspecting preflight and setting key-level limit:
python run.py --pilot --execute
```
