# GPU Inference Economics — a field study from both sides of the market

What does a single NVIDIA H100 actually cost to run, and what can it actually sell? I rented one,
served an open model on it, and measured it as a **vendor** (synthetic load) and then as a
**customer** (a real research agent). The cost of a million tokens ranged **45×** — from $5.89 to
$0.13 — driven almost entirely by how full the card was kept.

This repo is the code, the data, and the write-up.

**Rig:** 1× H100 NVL (94 GB) · `Qwen/Qwen2.5-7B-Instruct` · [vLLM](https://github.com/vllm-project/vllm) OpenAI server · rented at $3.20/hr.

---

## TL;DR — what I found

- **Utilization is the whole story.** The card costs $3.20/hr whether it serves 1 request or 64.
  Cost-per-token is set by batch fullness, not hardware — a 45× swing on identical silicon.
- **There's an optimal operating point, and it isn't max load.** Throughput peaks around
  concurrency 64, then *falls off a cliff* at 128 while latency 8×'s.
- **Real agent traffic can beat the synthetic benchmark.** Because my prompts share a big common
  prefix (a market-context block), vLLM's prefix caching computes the prefill once and reuses it —
  pushing real throughput *above* the synthetic peak.
- **One H100 is wildly over-powered for a single user.** A 40-name watchlist finishes in 3.6s for
  $0.003 and never saturates the card — most of the GPU sits idle on a single-user workload.

---

## Part 1 — the vendor's view (synthetic load)

Concurrency swept 1→128 with `vllm bench serve` (fixed 1,024→128 token shapes).

![synthetic curve](results/synthetic_curve.png)

| Concurrency | Output tok/s | Cost / 1M tok | TTFT | TPOT |
|---|--:|--:|--:|--:|
| 1   | 151   | $5.89 | 51 ms    | 6.3 ms  |
| 8   | 1,117 | $0.80 | 58 ms    | 6.5 ms  |
| 32  | 3,072 | $0.29 | 143 ms   | 7.9 ms  |
| **64**  | **5,405** | **$0.16** | 164 ms | 10.1 ms |
| 128 | 2,439 | $0.36 | 1,276 ms | 41.7 ms |

The card briefly *touched* 7,942 tok/s, but sustainable throughput at usable latency is ~5,400 —
the gap between advertised peak and SLA-safe throughput is where buyers get misled.

Raw data: [`results/synthetic_benchmark.csv`](results/synthetic_benchmark.csv)

---

## Part 2 — the customer's view (real research agent)

Same card, real workload: an equity-research agent fanning out across an NSE watchlist. Every
prompt carries a fat shared market-context prefill and produces a variable-length brief.

![workload comparison](results/workload_comparison.png)

| Workload | Concurrency | Output tok/s | Cost / 1M | Note |
|---|--:|--:|--:|---|
| Synthetic peak       | 64  | 5,405 | $0.16 | random prompts, no shared prefix |
| Agent · 40 names     | 64  | 4,162 | $0.21 | card never saturates |
| **Agent · 240 names**| 128 | **6,647** | **$0.13** | shared-prefix cache bonus → cost floor |

240 research briefs that would take **26 minutes** sequentially finish in **14 seconds** for just
over a cent — a **114× speedup**. The 240-name run *exceeds* the synthetic peak because the
identical market-context prefix is computed once and reused across every ticker.

Raw data: [`results/hermes_fanout.csv`](results/hermes_fanout.csv) · Polished write-up:
[`results/fieldnote.html`](results/fieldnote.html) (open in a browser)

---

## Reading the results

Three technical observations fall out of the measurements:

1. **Cost-per-token is set by batch fullness, not the hardware.** The same card produces a 45×
   range in cost/1M purely as a function of how many requests it serves at once. The $0.13/1M
   figure is GPU-rental cost only; depreciation, power, and opex are modeled separately.
2. **Maximum throughput and minimum latency don't coincide.** Throughput peaks near concurrency
   ~48–64; pushing past it *lowers* throughput while latency rises sharply. The usable operating
   point is below the absolute ceiling.
3. **Shared-prefix workloads serve cheaper.** When many requests share a common prompt prefix,
   vLLM's prefix caching computes that prefill once and reuses it, so real agent traffic with a
   shared context can exceed the throughput of synthetic prompts that share nothing.

The companion spreadsheet [`model/gpu_unit_economics.xlsx`](model/gpu_unit_economics.xlsx) takes the
measured numbers further into per-GPU annual economics (depreciation, power, opex, a utilization
sensitivity table, and a Benchmark tab holding all the data above).

---

## Repo layout

```
gpu-inference-economics/
├── harness/
│   ├── hermes_fanout.py        # async fan-out: research a watchlist concurrently, measure it
│   └── run_sweep.sh            # run the fan-out across concurrency levels
├── results/
│   ├── synthetic_benchmark.csv # Part 1 data (vllm bench serve)
│   ├── hermes_fanout.csv       # Part 2 data (agent fan-out)
│   ├── fieldnote.html          # the two-part write-up
│   ├── synthetic_curve.png
│   └── workload_comparison.png
├── model/
│   ├── gpu_unit_economics.xlsx # per-GPU economics + utilization sensitivity + benchmark tab
│   └── 0{1,2,3}_*.py           # scripts that build the model (run in order)
└── docs/
    └── methodology.md          # how to reproduce end to end
```

## Reproduce it

See [`docs/methodology.md`](docs/methodology.md) for the full walkthrough (serve the model, run the
synthetic sweep, run the agent fan-out, build the model). Quick version:

```bash
pip install -r requirements.txt

# point the agent at any OpenAI-compatible vLLM endpoint
python harness/hermes_fanout.py \
  --base-url http://localhost:8000/v1 \
  --api-key  sk-YOUR-KEY \
  --model    Qwen/Qwen2.5-7B-Instruct \
  --concurrency 64
```

## Caveats (read these)

- Cost figures count **GPU rental only**, not the provider's depreciation/power/opex (the model
  adds those).
- The agent runs on **placeholder ticker data** out of the box; the real five-layer fetch plugs
  into two clearly-marked seams in `hermes_fanout.py`.
- Benchmarks used short, fixed-ish prompt shapes. Production traffic will move the saturation point.
- Single card, single model, single provider, one afternoon — directional, not a vendor SLA.

## License

MIT — see [LICENSE](LICENSE).
