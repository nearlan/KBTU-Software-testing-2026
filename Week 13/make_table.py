import csv
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent
THINK_S = 1.0
WORK_KEYS = ("WORK_LIST", "WORK_VIEW", "WORK_SEARCH")

NOTES = ["", "Notes: offered load = `users / (Z + S_mean)`, the request rate the users would generate "
         "if nothing queued. Little column = `throughput × (mean W + Z)`; it should come back close to "
         "the user count. Locust rounds response times above 100 ms to 2 significant digits when it "
         "builds percentiles (e.g. 1234 ms is stored as 1200), so percentiles are approximate. CPU % is "
         "of one logical core (100 % = one core busy)."]


def mean_service_time(cfg):
    weights = [int(x) for x in cfg["mix"].split(",")]
    service_times = [float(cfg["target_env"][key]) for key in WORK_KEYS]
    return sum(w * s for w, s in zip(weights, service_times)) / sum(weights)


def read_rows(path):
    with open(path, newline="", encoding="utf-8") as f:
        return {r["Name"]: r for r in csv.DictReader(f)}


def read_json(path):
    return json.loads(path.read_text(encoding="utf-8"))


def fmt_ms(x):
    return f"{float(x):.0f}"


def summary_line(users, agg, cpu, s_mean):
    n = int(agg["Request Count"])
    fails = int(agg["Failure Count"])
    throughput = float(agg["Requests/s"])
    w_mean = float(agg["Average Response Time"]) / 1000
    offered = users / (THINK_S + s_mean)
    little = throughput * (w_mean + THINK_S)
    return (f"| {users} | {offered:.1f} | {throughput:.1f} | {n} | {agg['50%']} | {agg['95%']} | {agg['99%']} "
            f"| {w_mean * 1000:.0f} | {fails / n:.2%} ({fails}) | {little:.1f} "
            f"| {cpu['locust']['mean']:.0f}% / {cpu['locust']['max']:.0f}% | {cpu['target']['mean']:.0f}% |")


def endpoint_lines(users, rows):
    return [f"| {users} | {name} | {r['Request Count']} | {r['50%']} | {r['95%']} | {r['99%']} "
            f"| {fmt_ms(r['Average Response Time'])} | {r['Failure Count']} |"
            for name, r in rows.items() if name != "Aggregated"]


def variant_tables(vdir):
    cfg = read_json(vdir / "config.json")
    workers = int(cfg["target_env"]["WORKERS"])
    s_mean = mean_service_time(cfg)
    capacity = workers / s_mean

    summary = [f"### Variant {vdir.name}: {cfg['desc']}", "",
               f"Theoretical capacity `{workers} / {s_mean * 1000:.1f} ms` = **{capacity:.1f} req/s**. "
               f"Measured window per level: {cfg['measure_s']} s after {cfg['warmup_s']} s warm-up.", "",
               "| Users | Offered load (req/s) | Throughput (req/s) | n requests | p50 (ms) | p95 (ms) | p99 (ms) "
               "| mean (ms) | Error rate | Little: X·(W+Z) | Locust CPU mean / max | Target CPU mean |",
               "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    endpoints = ["", "Per endpoint (each value copied from that endpoint's own row):", "",
                 "| Users | Endpoint | n | p50 (ms) | p95 (ms) | p99 (ms) | mean (ms) | failures |",
                 "|---|---|---|---|---|---|---|---|"]

    for users, _rate in cfg["levels"]:
        stats_path = vdir / f"u{users}_stats.csv"
        if not stats_path.exists():
            continue
        rows = read_rows(stats_path)
        cpu = read_json(vdir / f"u{users}_cpu.json")
        summary.append(summary_line(users, rows["Aggregated"], cpu, s_mean))
        endpoints += endpoint_lines(users, rows)

    return "\n".join(summary + endpoints + NOTES) + "\n"


def main():
    for vdir in sorted(p for p in (HERE / "results").iterdir() if p.is_dir()):
        text = variant_tables(vdir)
        (vdir / "table.md").write_text(text, encoding="utf-8")
        print(text)


if __name__ == "__main__":
    main()
