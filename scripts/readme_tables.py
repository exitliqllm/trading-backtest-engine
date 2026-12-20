#!/usr/bin/env python3
"""Print the README's walk-forward tables from the committed summary."""
import json
from pathlib import Path

SUMMARY = Path(__file__).resolve().parents[1] / "research/results/walkforward_summary.json"


def metrics(result):
    """Use the README's precision, signed totals and Unicode minus sign."""
    return (
        f"{result['total_return_pct']:+,.2f}%".replace("-", "−"),
        f"{result['cagr_pct']:.2f}%".replace("-", "−"),
        f"{result['sharpe']:.3f}".replace("-", "−"),
        f"{result['max_drawdown_pct']:.2f}%".replace("-", "−"),
    )


def table(name, universe):
    label = "India" if name == "INDIA" else name
    total, cagr, sharpe, drawdown = metrics(universe["benchmarks"]["buy_hold_ew"])
    lines = [
        f"### {label}: benchmark buy-and-hold {total} "
        f"(CAGR {cagr}, Sharpe {sharpe}, maxDD {drawdown})",
        "",
        "| Strategy | Total | CAGR | Sharpe | maxDD | Folds > bench |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    folds = len(universe["fold_years"])
    for strategy, result in universe["strategies"].items():
        values = " | ".join(metrics(result["headline_10bps"]))
        wins = result["folds_beating_benchmark"]
        lines.append(f"| {strategy} | {values} | {wins}/{folds} |")
    return "\n".join(lines)


if __name__ == "__main__":
    summary = json.loads(SUMMARY.read_text(encoding="utf-8"))
    print("\n\n".join(table(name, data) for name, data in summary["universes"].items()))
