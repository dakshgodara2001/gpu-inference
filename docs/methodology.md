# Methodology — reproducing the study end to end

Everything here was run on a single rented H100 in an afternoon. Total GPU spend was a few dollars.

## 0. Rent a GPU and serve a model

Any GPU cloud with an H100 works (RunPod, Lambda, Vast.ai, etc.). On the pod, serve an
OpenAI-compatible endpoint with vLLM:

```bash
vllm serve Qwen/Qwen2.5-7B-Instruct \
  --host 0.0.0.0 --port 8000 \
  --dtype bfloat16 \
  --gpu-memory-utilization 0.95 \
  --api-key sk-YOUR-KEY
```

Qwen 2.5 7B is ungated (no HuggingFace token needed). Confirm it's live:

```bash
curl http://localhost:8000/v1/models -H "Authorization: Bearer sk-YOUR-KEY"
```

> Tip: run benchmarks **from inside the pod** against `http://localhost:8000` so network/proxy
> latency doesn't pollute the numbers.

## 1. Part 1 — synthetic sweep (the vendor's view)

vLLM ships its own load generator. Sweep concurrency and record the result block from each run:

```bash
for C in 1 8 32 64 128; do
  echo "=== concurrency $C ==="
  vllm bench serve \
    --model Qwen/Qwen2.5-7B-Instruct \
    --base-url http://localhost:8000 \
    --dataset-name random \
    --num-prompts 500 \
    --max-concurrency $C
done
```

Capture `Output token throughput (tok/s)`, `TTFT`, and `TPOT` for each level. Cost per million
tokens is just:

```
cost_per_1m = pod_rate_per_hour * 1e6 / (3600 * output_tok_s)
```

The collected numbers are in [`../results/synthetic_benchmark.csv`](../results/synthetic_benchmark.csv).

## 2. Part 2 — agent fan-out (the customer's view)

This is the interesting part: real agent traffic instead of synthetic shapes.

```bash
pip install openai
python ../harness/hermes_fanout.py \
  --base-url http://localhost:8000/v1 \
  --api-key  sk-YOUR-KEY \
  --concurrency 64
```

Run it across a few concurrency levels (and a bigger watchlist) to find where *your* workload
saturates. The harness repeats the built-in 40-name list if you ask for more via `--limit`, or
edit `DEFAULT_WATCHLIST`. To genuinely saturate the card you need enough requests that the
concurrency cap actually throttles (e.g. 240 requests at `--concurrency 128`).

Collected numbers: [`../results/hermes_fanout.csv`](../results/hermes_fanout.csv).

### Plugging in real data

Two seams in `hermes_fanout.py`:
- `load_market_context()` — return your real `market_context.json` (the shared prefill).
- `fetch_ticker_data()` — return your real per-ticker fundamentals/technicals/flows.

The bigger and more *shared* the market-context prefix, the stronger the prefix-caching effect.

## 3. Build the economics model

```bash
pip install openpyxl matplotlib
cd ../model
python 01_build_model.py      # base per-GPU model + utilization sensitivity
python 02_add_benchmark.py    # adds the synthetic measured data + bridge
python 03_update_model.py     # adds the agent-workload data + $0.13 floor
```

Produces `gpu_unit_economics.xlsx`. Blue cells are inputs you can change; everything else
recalculates.

## Notes on honesty

- Throughput depends heavily on prompt shape; synthetic random prompts and real agent prompts
  saturate differently. Report both.
- "Peak tok/s" headline numbers are not sustainable-at-latency numbers — always separate them.
- All cost figures are GPU rental only.
