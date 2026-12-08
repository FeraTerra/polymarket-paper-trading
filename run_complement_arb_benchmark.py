"""Reproducible two-book Polymarket YES + NO complement arbitrage legging-risk benchmark.

Runs two synchronized BoundedClaim order books (`PM-ARB-YES` and `PM-ARB-NO`) inside a single
C++23 `ArenaShadowClob` instance at 2 ms (colocated VPS) vs. 35 ms (retail cloud Python) order
latency against competing 12 ms snipers and Polymarket quadratic taker fees.

Pass `--live` (and optional `--slug <market-slug>`) to pull live Polymarket YES + NO CLOB books.
"""

from __future__ import annotations

import argparse
from arenatwin.arb_simulator import format_arb_terminal, run_arbitrage_simulation


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--live", action="store_true", help="Pull live Polymarket YES + NO CLOB books and 30m price tape")
    ap.add_argument("--slug", default="", help="Optional Polymarket market slug when --live is set")
    ns = ap.parse_args()

    if ns.live:
        live_res = run_arbitrage_simulation(
            scenario="polymarket_complement_arb",
            execution_mode="simultaneous_ioc",
            order_latency_ms=35.0,
            min_edge_bps=100.0,
            live=True,
            slug=ns.slug,
            minutes=30,
        )
        print(format_arb_terminal(live_res))
        return

    fast_2ms = run_arbitrage_simulation(
        scenario="polymarket_complement_arb",
        execution_mode="simultaneous_ioc",
        steps=52,
        order_latency_ms=2.0,
        sniper_latency_ms=12.0,
        min_edge_bps=150.0,
        clip_lots=50,
    )
    slow_35ms = run_arbitrage_simulation(
        scenario="polymarket_complement_arb",
        execution_mode="simultaneous_ioc",
        steps=52,
        order_latency_ms=35.0,
        sniper_latency_ms=12.0,
        min_edge_bps=150.0,
        clip_lots=50,
    )
    print("\n[A] 2ms Low-Latency Bot (beats 12ms competing snipers):")
    print(format_arb_terminal(fast_2ms))
    print("\n[B] 35ms Retail Cloud Python Bot (legged by 12ms competing snipers):")
    print(format_arb_terminal(slow_35ms))
    assert fast_2ms["real_l3_arb_pnl_usd"] > slow_35ms["real_l3_arb_pnl_usd"]
    assert slow_35ms["legged_unhedged_cycles"] > 0


if __name__ == "__main__":
    main()
