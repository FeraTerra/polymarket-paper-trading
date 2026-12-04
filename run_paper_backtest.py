"""Run a deterministic Polymarket L3 FIFO vs. Naive Paper backtest comparison."""

from __future__ import annotations

import json
import pathlib
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent
TRACE_PATH = ROOT / "traces" / "polymarket_fed_cut_shock.trace.jsonl"
BOT_PATH = ROOT / "bots" / "polymarket_mm_bot.py"


def run_profile(label: str, order_ms: int, cancel_ms: int, slug: str) -> dict:
    json_out = ROOT / f"polymarket_{slug}_report.json"
    html_out = ROOT / f"polymarket_{slug}_report.html"
    cmd = [
        sys.executable,
        "-m",
        "feraterra",
        "replay",
        "--trace",
        str(TRACE_PATH),
        "--bot",
        str(BOT_PATH),
        "--order-latency-ms",
        str(order_ms),
        "--cancel-latency-ms",
        str(cancel_ms),
        "--json-out",
        str(json_out),
        "--html-out",
        str(html_out),
    ]
    subprocess.run(cmd, check=True)
    data = json.loads(json_out.read_text(encoding="utf-8"))
    data["_label"] = label
    return data


def main() -> None:
    profiles = [
        run_profile("Fast VPS (15ms order / 20ms cancel)", 15, 20, "fast_20ms"),
        run_profile("Cloud Bot (35ms order / 140ms cancel)", 35, 140, "cloud_140ms"),
    ]
    print("\n=== Polymarket FED-CUT-YES Backtest: Naive Paper vs. C++23 L3 FIFO ===")
    header = (
        f"{'Latency Profile':<38} | {'Naive PnL':>10} | {'L3 FIFO PnL':>11} | "
        f"{'Illusion Gap':>12} | {'Fills (FIFO/Naive)':>18} | {'Cancel Snipes':>13}"
    )
    print(header)
    print("-" * len(header))
    for row in profiles:
        fills_str = f"{row['real_fifo_fills']}/{row['naive_paper_fills']}"
        print(
            f"{row['_label']:<38} | "
            f"${row['naive_paper_net_pnl_usd']:>9.2f} | "
            f"${row['real_fifo_net_pnl_usd']:>10.2f} | "
            f"${row['backtest_illusion_gap_usd']:>11.2f} | "
            f"{fills_str:>18} | "
            f"{row['cancel_lag_snipes']:>13}"
        )
    print("\nSaved interactive diagnostics HTML -> polymarket_cloud_140ms_report.html")


if __name__ == "__main__":
    main()
