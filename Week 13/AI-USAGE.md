# AI Usage
AI was used to create charts. I asked Claude 5.5 Opus (High effort) to generate script for creating charts.

## Prompt
Write a script that generates charts based on CSV data. Also I am sending a sample CSV file for reference

## AI Response
```python
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

from make_table import THINK_S, mean_service_time, read_rows

HERE = Path(__file__).resolve().parent
OUT = HERE / "Screenshots"

BLUE, ORANGE, AQUA = "#257de0", "#f47230", "#00b894"
TEXT, TEXT_2, GRID, REF = "#191919", "#666666", "#e6e6e6", "#8c8c8c"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 10, "text.color": TEXT,
    "axes.edgecolor": GRID, "axes.labelcolor": TEXT_2, "axes.titlesize": 11,
    "axes.titleweight": "bold", "axes.titlelocation": "left", "axes.grid": True,
    "grid.color": GRID, "grid.linewidth": 0.8, "xtick.color": TEXT_2, "ytick.color": TEXT_2,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "figure.dpi": 150, "savefig.bbox": "tight", "savefig.facecolor": "white",
})
LINE = {"linewidth": 2, "markersize": 6, "markeredgecolor": "white", "markeredgewidth": 1.2}


def load(variant):
    vdir = HERE / "results" / variant
    cfg = json.loads((vdir / "config.json").read_text(encoding="utf-8"))
    rows = []
    for users, _ in cfg["levels"]:
        stats = read_rows(vdir / f"u{users}_stats.csv")
        rows.append((users, stats))
    return cfg, rows


def series(rows, col, name="Aggregated"):
    return [float(r[name][col]) for _, r in rows]


def label_end(ax, x, y, text, dy=0):
    ax.annotate(text, (x, y), xytext=(6, dy), textcoords="offset points",
                va="center", fontsize=9, color=TEXT)


def chart_throughput():
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    for ax, v in zip(axes, ["A", "B"]):
        cfg, rows = load(v)
        users = [u for u, _ in rows]
        s_mean = mean_service_time(cfg)
        capacity = int(cfg["target_env"]["WORKERS"]) / s_mean
        offered = [u / (THINK_S + s_mean) for u in users]
        x = series(rows, "Requests/s")
        ax.plot(users, offered, color=REF, linestyle="--", linewidth=1.5, label="Offered load  N / (Z + S)")
        ax.axhline(capacity, color=REF, linestyle=":", linewidth=1.5, label="Theoretical capacity  c / S")
        ax.plot(users, x, color=BLUE, marker="o", label="Measured throughput", **LINE)
        label_end(ax, users[-1], offered[-1], f"offered {offered[-1]:.0f}")
        label_end(ax, users[-1], x[-1], f"measured {x[-1]:.1f}", dy=-9)
        ax.annotate(f"capacity {capacity:.1f}", (users[0], capacity), xytext=(0, 5),
                    textcoords="offset points", fontsize=9, color=TEXT_2)
        per_user = x[0] / users[0]
        knee = max(x) / per_user
        ax.axvline(knee, color=TEXT_2, linewidth=0.8)
        ax.annotate(f"knee ≈ {knee:.0f} users", (knee, 8), xytext=(4, 0), textcoords="offset points",
                    fontsize=9, color=TEXT_2)
        ax.set_title(f"Variant {v}: " + ("class baseline" if v == "A" else "with slow /search"))
        ax.set_xlabel("Concurrent users (N)")
        ax.set_xticks(users)
        ax.set_xlim(0, 235)
        ax.set_ylim(0, 205)
    axes[0].set_ylabel("Requests per second")
    axes[0].legend(loc="upper left", fontsize=9)
    fig.suptitle("Throughput stops following the offered load at the knee", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.text(0.01, -0.03, "Source: results/<variant>/u<N>_stats.csv, Aggregated row, 90 s window per level. "
             "Knee = measured plateau ÷ (throughput / users at 20 users).", fontsize=8, color=TEXT_2)
    fig.savefig(OUT / "chart-throughput.png")
    plt.close(fig)


def chart_latency():
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    specs = [("50%", "p50", BLUE, "o"), ("95%", "p95", ORANGE, "s"), ("99%", "p99", AQUA, "^")]
    for ax, v in zip(axes, ["A", "B"]):
        _, rows = load(v)
        users = [u for u, _ in rows]
        if v == "B":
            ax.axvline(80, color=GRID, linewidth=10, zorder=0)
            ax.plot([62, 98], [300, 300], color=ORANGE, linestyle="--", linewidth=1.2)
            ax.plot([62, 98], [500, 500], color=AQUA, linestyle="--", linewidth=1.2)
            ax.annotate("requirement @ 80 users:\np95 < 300, p99 < 500 ms", (80, 500), xytext=(-85, 40),
                        textcoords="offset points", fontsize=8.5, color=TEXT_2)
        ends = {}
        for col, name, color, marker in specs:
            y = series(rows, col)
            ax.plot(users, y, color=color, marker=marker, label=name, **LINE)
            ends[name] = y[-1]
        if ends["p95"] == ends["p99"]:
            label_end(ax, users[-1], ends["p99"], f"p95 = p99 {ends['p99']:.0f}", dy=6)
            label_end(ax, users[-1], ends["p50"], f"p50 {ends['p50']:.0f}", dy=-6)
        else:
            for name, dy in (("p50", -8), ("p95", 0), ("p99", 8)):
                label_end(ax, users[-1], ends[name], f"{name} {ends[name]:.0f}", dy=dy)
        ax.set_title(f"Variant {v}: " + ("class baseline" if v == "A" else "with slow /search"))
        ax.set_xlabel("Concurrent users (N)")
        ax.set_xticks(users)
        ax.set_xlim(0, 240)
        ax.set_ylim(0, 1900)
    axes[0].set_ylabel("Response time, ms (all requests)")
    axes[0].legend(loc="upper left", fontsize=9)
    fig.suptitle("Above the knee, response time grows linearly with users", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.text(0.01, -0.03, "Percentiles copied from the Aggregated row of each level's stats CSV (not averaged). "
             "Locust rounds values above 100 ms to 2 significant digits.", fontsize=8, color=TEXT_2)
    fig.savefig(OUT / "chart-latency-percentiles.png")
    plt.close(fig)


def chart_endpoints():
    _, rows = load("B")
    users = [u for u, _ in rows]
    fig, axes = plt.subplots(1, 2, figsize=(11, 4.2), sharey=True)
    eps = [("GET /items", "/items (50 ms)", BLUE, "o"), ("GET /items/[id]", "/items/[id] (30 ms)", ORANGE, "s"),
           ("GET /search", "/search (200 ms)", AQUA, "^")]
    for ax, (col, title) in zip(axes, [("50%", "p50"), ("95%", "p95")]):
        for name, label, color, marker in eps:
            y = series(rows, col, name)
            ax.plot(users, y, color=color, marker=marker, label=label, **LINE)
            label_end(ax, users[-1], y[-1], label.split(" ")[0],
                      dy={"/items": -2, "/items/[id]": -11, "/search": 9}[label.split(" ")[0]])
        ax.set_title(f"Variant B, {title} per endpoint")
        ax.set_xlabel("Concurrent users (N)")
        ax.set_xticks(users)
        ax.set_xlim(0, 245)
    axes[0].set_ylabel("Response time, ms")
    axes[0].legend(loc="upper left", fontsize=9)
    fig.suptitle("One shared pool: the fast endpoints queue behind /search", x=0.01, ha="left",
                 fontsize=12, fontweight="bold")
    fig.text(0.01, -0.03, "Each line is one endpoint's own row in results/B/u<N>_stats.csv.",
             fontsize=8, color=TEXT_2)
    fig.savefig(OUT / "chart-B-endpoints.png")
    plt.close(fig)


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    chart_throughput()
    chart_latency()
    chart_endpoints()
    print("written:", *sorted(p.name for p in OUT.glob("chart-*.png")))
```

## What I Changed
I did not make any changes to the generated code because the charts produced by the script met my requirements and were suitable for the report.