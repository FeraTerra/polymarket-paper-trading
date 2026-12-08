# Polymarket Paper-Trading & L3 FIFO Backtest Starter

[![Polymarket L3 FIFO Backtest CI](https://github.com/FeraTerra/polymarket-paper-trading/actions/workflows/ci.yml/badge.svg)](https://github.com/FeraTerra/polymarket-paper-trading/actions/workflows/ci.yml)
[![PyPI - feraterra](https://img.shields.io/pypi/v/feraterra.svg)](https://pypi.org/project/feraterra/)
[![License: MIT](https://img.shields.io/badge/License-MIT-emerald.svg)](LICENSE)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/FeraTerra/polymarket-paper-trading/blob/main/polymarket_fifo_backtest.ipynb)

Minimal, reproducible Python starter for **Polymarket paper trading** and **deterministic L3 FIFO order-book backtesting** powered by [`feraterra`](https://pypi.org/project/feraterra/) ([feraterra.app](https://feraterra.app)).

## Why Naive Polymarket Paper-Trading Scripts Overstate PnL

Most DIY Polymarket paper-trading loops mark resting limit orders as filled whenever `best_bid` or `best_ask` touches the order price. On Polymarket binary outcome tokens (`$0.001` tick grid bounded in `($0.00, $1.00)`), that assumption breaks down for three structural reasons:

1. **Dense `$0.001` FIFO Queues:** Liquid election, Fed-rate, and sports contracts routinely hold `5,000–25,000` shares ahead of a newly posted quote. Small noise trades print at your price without clearing the queue ahead of you.
2. **Cancel-Window Sniping:** When macro news breaks, fast takers sweep stale quotes during your `80–200ms` cancel round-trip — guaranteeing `100%` fill rates on toxic moves and near-zero fill rates on benign ticks.
3. **CTF Collateral Splits:** Selling `YES` without holding `YES` inventory requires splitting `$1.00` USDC into `1 YES + 1 NO` via the Conditional Token Framework (CTF).

---

## 30-Second Quickstart (Free Local Hobby Tier — No API Keys Required)

```bash
git clone https://github.com/FeraTerra/polymarket-paper-trading.git
cd polymarket-paper-trading
pip install -r requirements.txt

# Verify local C++23 matching engine & run built-in News Shock starter pack (free on Hobby):
feraterra doctor
feraterra benchmark --pack polymarket_news_shock --bot bots/polymarket_mm_bot.py --cancel-latency-ms 140
python run_paper_backtest.py
```

`run_paper_backtest.py` replays `traces/polymarket_fed_cut_shock.trace.jsonl` (`FED-CUT-YES` `$0.001`-tick book + breaking macro news sweep) against `bots/polymarket_mm_bot.py` inside Fera Terra's local C++23 price-time (FIFO) matching engine and outputs:
- Side-by-side **Naive Paper PnL** vs. **C++23 L3 FIFO PnL** (`backtest_illusion_gap_usd`)
- **Queue-blocked non-fills** (price touched, queue ahead did not clear)
- **Cancel-latency snipes** (fills suffered after `cancel_order` was sent, before `t + cancel_latency_ms`)
- Self-contained interactive HTML tearsheet (`polymarket_cloud_140ms_report.html`)

---

## Live Polymarket Paper Trading with Official `py-clob-client`

Want to paper-trade **live** Polymarket WebSocket books with your existing `py-clob-client` bot without risking USDC? Start the local Shadow-CLOB proxy on your machine (`127.0.0.1:8085`):

```bash
feraterra up --venue polymarket --auto-top-markets 1
```

Then point `py-clob-client` at `http://127.0.0.1:8085`:

```python
from py_clob_client.client import ClobClient

client = ClobClient(
    host="http://127.0.0.1:8085",  # Local Fera Terra C++23 Shadow-CLOB shim
    chain_id=137,
)
```

All market data comes directly from Polymarket to your own IP, while order placement, queue tracking, and fills execute locally in C++23 with live visual diagnostics on `http://127.0.0.1:8090`.

---

## Import Historical Tardis / CLOB Archives or Record Live Polymarket Markets

Convert historical Tardis / CLOB L2 snapshots or capture any live Polymarket token into a deterministic `.trace.jsonl` tape and replay it offline `100x` while tuning spread and skew logic:

```bash
# Fetch recent Polymarket CLOB 1m history directly (zero Tardis subscription required):
feraterra fetch --venue polymarket --minutes 60 --out traces/pm_1h.trace.jsonl

# Import historical L2 CSV / JSONL snapshots:
feraterra import --input historical_fed_book.jsonl --out traces/fed_hist.trace.jsonl

# Or record live directly from your IP:
feraterra record --venue polymarket --token-id <TOKEN_ID> --duration-sec 300 --out traces/my_market.trace.jsonl
feraterra replay --trace traces/my_market.trace.jsonl --bot bots/polymarket_mm_bot.py --cancel-latency-ms 120 --html-out report.html
```

## Deep-Dive Guides

- [How to Paper-Trade & Backtest Polymarket Bots with Queue Priority](https://feraterra.app/guides/polymarket-paper-trading-backtest)
- [Why Mid-Price Backtests Lie: L3 FIFO Queue Position & Markout Math](https://feraterra.app/guides/orderbook-queue-position-backtesting)
- [Fera Terra Benchmarks & CI Gates](https://github.com/FeraTerra/feraterra-benchmarks)

---

## Live CLOB Opportunity Scanner, Two-Book `YES + NO < $1.00` Arb & `0x` Auto-Tuner (`v1.2.0+`)

Naive Polymarket arbitrage scripts assume both legs fill atomically whenever `ask_YES + ask_NO < $1.00` and ignore `$10` thin-leg mirages. Scan live equal-share binary & exhaustive `negRisk` slates at **[https://feraterra.app/tools/live-market-scanner](https://feraterra.app/tools/live-market-scanner)**, simulate synchronized two-book `YES + NO` L3 FIFO execution at **[https://feraterra.app/tools/arbitrage-legging-calculator](https://feraterra.app/tools/arbitrage-legging-calculator)**, or audit any public Polymarket `0x` proxy wallet at **[https://feraterra.app/audit](https://feraterra.app/audit)**:

```bash
# 0. Scan live Polymarket binary & exhaustive negRisk slates with equal-share CLOB bundle book-walk
feraterra scan --venue polymarket --clip-usd 500

# 1. Compare 2ms vs. 35ms two-book YES+NO complement arbitrage in C++23 (or add --live to pull real CLOB books)
python run_complement_arb_benchmark.py
feraterra arb-sim --scenario polymarket_complement_arb --live --order-latency-ms 35

# 2. Audit any live public Polymarket 0x wallet for fee drag, 60s pick-offs & empirical counterfactuals
feraterra audit 0xYourPolymarketAddress --venue polymarket

# 3. Closed-loop C++23 Auto-Tuner: audit 0x wallet -> pull #1 bleeding CLOB tape -> sweep half-spreads
feraterra tune 0xYourPolymarketAddress --venue polymarket

# 4. Run a local 127.0.0.1:8087 live Polymarket order-book circuit breaker
feraterra guard --venue polymarket --port 8087
```

Unlock C++23 wallet auto-tuning (`feraterra tune`), full 170+ market L2 radar (`feraterra scan --top 100 --watch`), 2,000-fill wallet audits, 24h market sweeps, 7-day continuous live sessions, and `ci-gate` with the **$9 one-time 7-Day Pro Pass** (no auto-renewal) at **[https://feraterra.app/#pricing](https://feraterra.app/#pricing)**.
