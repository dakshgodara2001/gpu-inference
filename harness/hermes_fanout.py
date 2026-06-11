#!/usr/bin/env python3
"""
Hermes fan-out: research an entire NSE watchlist concurrently against a
self-hosted vLLM endpoint, and measure what real agentic traffic does to the GPU.

This is the "customer" side of the GPUaaS experiment. Unlike `vllm bench serve`
(clean synthetic 1024->128 token shapes), this fires Hermes-shaped prompts:
a fat market_context prefill + per-ticker data + a long, variable research answer.
You'll see the saturation curve behave very differently from the synthetic one.

Run it at a few --concurrency levels (8, 32, 64) and compare the effective
tokens/sec and cost/1M to the numbers in your unit-economics model.

    pip install openai
    python hermes_fanout.py \
        --base-url https://YOUR-POD-ID-8000.proxy.runpod.net/v1 \
        --api-key  sk-YOUR-KEY \
        --model    Qwen/Qwen2.5-7B-Instruct \
        --concurrency 32

Plug real Hermes data in at the two TODO seams (load_market_context, fetch_ticker_data).
Out of the box it runs on placeholder data so you can test concurrency immediately.
"""

import argparse, asyncio, csv, json, os, statistics, time
from pathlib import Path
from openai import AsyncOpenAI

# A liquid-ish default NSE watchlist so the script runs immediately. Swap in yours.
DEFAULT_WATCHLIST = [
    "RELIANCE", "TCS", "HDFCBANK", "INFY", "ICICIBANK", "HINDUNILVR", "SBIN",
    "BHARTIARTL", "ITC", "KOTAKBANK", "LT", "AXISBANK", "BAJFINANCE", "ASIANPAINT",
    "MARUTI", "HCLTECH", "SUNPHARMA", "TITAN", "ULTRACEMCO", "WIPRO", "NESTLEIND",
    "ONGC", "TATAMOTORS", "POWERGRID", "NTPC", "JSWSTEEL", "TATASTEEL", "ADANIENT",
    "COALINDIA", "GRASIM", "HINDALCO", "BAJAJFINSV", "TECHM", "DRREDDY", "CIPLA",
    "BRITANNIA", "EICHERMOT", "HEROMOTOCO", "DIVISLAB", "INDUSINDBK",
]


def load_market_context(path: str = "market_context.json") -> dict:
    """TODO(Hermes): this is your real market_context.json, prepended to every prompt.
    The whole point: it's a big shared prefill. Keep it realistic in size."""
    p = Path(path)
    if p.exists():
        return json.loads(p.read_text())
    return {
        "as_of": "2026-06-11",
        "nifty_50": {"level": 24850, "day_change_pct": -0.4, "trend": "range-bound"},
        "india_vix": 13.8,
        "fii_flow_cr": -1240,   # net FII (₹ cr), negative = selling
        "dii_flow_cr": 1610,    # net DII (₹ cr)
        "usd_inr": 86.4,
        "10y_gsec_yield": 6.92,
        "macro_note": "RBI on hold; monsoon onset normal; crude soft.",
    }


def fetch_ticker_data(ticker: str) -> dict:
    """TODO(Hermes): replace with your 5-layer fetch (yfinance+ta, FMP/Screener,
    jugaad-data delivery + FII/DII). Returning placeholders so concurrency is testable now."""
    return {
        "symbol": ticker,
        "fundamentals": {"pe": 28.4, "roe_pct": 17.2, "debt_to_equity": 0.5, "rev_growth_yoy_pct": 11.3},
        "technicals": {"price": 1234.5, "rsi_14": 58, "above_200dma": True, "atr_pct": 1.8},
        "delivery": {"delivery_pct": 47.5, "vol_vs_20d_avg": 1.3},
        "flows": {"fii_holding_pct": 22.1, "qoq_change_pp": -0.4},
        "qualitative": "Recent management commentary cautiously optimistic on demand.",
    }


def build_messages(ticker: str, tdata: dict, market_context: dict) -> list:
    system = (
        "You are Hermes, a disciplined equity-research analyst for Indian markets (NSE/BSE). "
        "You reason across five layers: fundamentals, qualitative factors, technicals, "
        "quantitative/flow factors, and macro context. Be concise, specific, and avoid hedging. "
        "End with a clear verdict."
    )
    user = (
        f"MARKET CONTEXT:\n{json.dumps(market_context, indent=2)}\n\n"
        f"TICKER DATA — {ticker}:\n{json.dumps(tdata, indent=2)}\n\n"
        "Produce a research brief:\n"
        "1) One-line thesis.\n"
        "2) What the fundamentals + flows say.\n"
        "3) What the technicals + delivery data say.\n"
        "4) Key risk given the current macro backdrop.\n"
        "5) Verdict: BUY / HOLD / AVOID, with a one-line justification.\n"
    )
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


async def research_one(client, sem, model, ticker, market_context, max_tokens):
    tdata = fetch_ticker_data(ticker)
    messages = build_messages(ticker, tdata, market_context)
    rec = {"ticker": ticker, "ok": False, "error": "", "ttft_s": None,
           "e2e_s": None, "prompt_tokens": None, "completion_tokens": None, "text": ""}
    async with sem:                       # caps in-flight requests == --concurrency
        start = time.perf_counter()
        first = None
        chunks, usage = [], None
        try:
            stream = await client.chat.completions.create(
                model=model, messages=messages, max_tokens=max_tokens,
                temperature=0.3, stream=True, stream_options={"include_usage": True},
            )
            async for ch in stream:
                if ch.usage:
                    usage = ch.usage
                if ch.choices and ch.choices[0].delta and ch.choices[0].delta.content:
                    if first is None:
                        first = time.perf_counter()
                    chunks.append(ch.choices[0].delta.content)
            end = time.perf_counter()
            rec.update(ok=True, e2e_s=end - start,
                       ttft_s=(first - start) if first else None,
                       text="".join(chunks))
            if usage:
                rec["prompt_tokens"] = usage.prompt_tokens
                rec["completion_tokens"] = usage.completion_tokens
        except Exception as e:
            rec["error"] = f"{type(e).__name__}: {e}"
    return rec


async def run_batch(args):
    client = AsyncOpenAI(base_url=args.base_url, api_key=args.api_key)
    market_context = load_market_context(args.context)
    tickers = DEFAULT_WATCHLIST[: args.limit] if args.limit else DEFAULT_WATCHLIST
    sem = asyncio.Semaphore(args.concurrency)

    print(f"Researching {len(tickers)} tickers at concurrency {args.concurrency} ...")
    t0 = time.perf_counter()
    results = await asyncio.gather(*[
        research_one(client, sem, args.model, t, market_context, args.max_tokens)
        for t in tickers
    ])
    wall = time.perf_counter() - t0

    ok = [r for r in results if r["ok"]]
    fail = [r for r in results if not r["ok"]]
    out_tokens = sum(r["completion_tokens"] or 0 for r in ok)
    in_tokens = sum(r["prompt_tokens"] or 0 for r in ok)
    agg_tps = out_tokens / wall if wall else 0
    e2e = [r["e2e_s"] for r in ok if r["e2e_s"]]
    ttft = [r["ttft_s"] for r in ok if r["ttft_s"]]
    seq_est = sum(e2e)                       # what one-at-a-time would have cost
    rate = args.rate
    cost_per_1m = (rate * 1e6 / (3600 * agg_tps)) if agg_tps else 0
    batch_cost = wall / 3600 * rate

    def pct(xs, p):
        return statistics.quantiles(xs, n=100)[p - 1] if len(xs) > 1 else (xs[0] if xs else 0)

    print("\n================ HERMES FAN-OUT RESULT ================")
    print(f"Concurrency cap          : {args.concurrency}")
    print(f"Tickers ok / failed      : {len(ok)} / {len(fail)}")
    print(f"Wall-clock (parallel)    : {wall:6.1f} s")
    print(f"Sequential estimate      : {seq_est:6.1f} s   (sum of per-request latency)")
    print(f"Effective speedup        : {seq_est/wall:5.1f}x" if wall else "")
    print(f"Input / output tokens    : {in_tokens:,} / {out_tokens:,}")
    print(f"Aggregate output tok/s   : {agg_tps:7.1f}")
    print(f"Cost / 1M tokens (@${rate}/hr) : ${cost_per_1m:5.2f}")
    print(f"Cost for this whole batch     : ${batch_cost:5.3f}")
    if e2e:
        print(f"Per-ticker latency  p50/p95   : {pct(e2e,50):5.1f}s / {pct(e2e,95):5.1f}s")
    if ttft:
        print(f"TTFT (first token)  p50/p95   : {pct(ttft,50)*1000:5.0f}ms / {pct(ttft,95)*1000:5.0f}ms")
    if fail:
        print(f"\n!! {len(fail)} failed. First error: {fail[0]['error']}")
    print("=======================================================\n")

    # per-ticker CSV
    with open(args.out, "w", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ticker", "ok", "ttft_s", "e2e_s", "prompt_tokens", "completion_tokens", "error"])
        for r in results:
            w.writerow([r["ticker"], r["ok"],
                        f"{r['ttft_s']:.3f}" if r["ttft_s"] else "",
                        f"{r['e2e_s']:.3f}" if r["e2e_s"] else "",
                        r["prompt_tokens"] or "", r["completion_tokens"] or "", r["error"]])
    print(f"Per-ticker rows -> {args.out}")

    if args.dump:
        Path(args.dump).write_text(json.dumps(
            [{"ticker": r["ticker"], "brief": r["text"]} for r in ok], indent=2))
        print(f"Research briefs -> {args.dump}")


def main():
    ap = argparse.ArgumentParser(description="Fan out Hermes research across an NSE watchlist.")
    ap.add_argument("--base-url", required=True, help="vLLM endpoint, must end in /v1")
    ap.add_argument("--api-key", required=True)
    ap.add_argument("--model", default="Qwen/Qwen2.5-7B-Instruct")
    ap.add_argument("--concurrency", type=int, default=32, help="max in-flight requests")
    ap.add_argument("--max-tokens", type=int, default=512)
    ap.add_argument("--limit", type=int, default=0, help="research only first N tickers (0 = all)")
    ap.add_argument("--rate", type=float, default=3.20, help="pod $/hr, for cost math")
    ap.add_argument("--context", default="market_context.json")
    ap.add_argument("--out", default="hermes_fanout_results.csv")
    ap.add_argument("--dump", default="", help="optional path to dump the research briefs as JSON")
    args = ap.parse_args()
    asyncio.run(run_batch(args))


if __name__ == "__main__":
    main()
