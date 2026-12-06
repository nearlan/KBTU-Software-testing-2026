import argparse
import json
import os
import platform
import socket
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

import psutil

HERE = Path(__file__).resolve().parent
RESULTS = HERE / "results"
HOST, PORT = "127.0.0.1", 8000
WARMUP_S = int(os.environ.get("WARMUP_S", 15))
MEASURE_S = int(os.environ.get("MEASURE_S", 90))

VARIANTS = {
    "A": {
        "desc": "class baseline: 5 workers, 50 ms everywhere, mix 70/30/0",
        "target_env": {"WORKERS": "5", "WORK_LIST": "0.05", "WORK_VIEW": "0.05", "WORK_SEARCH": "0.20"},
        "mix": "7,3,0",
        "levels": [(20, 5), (50, 10), (100, 20), (150, 25), (200, 50)],
    },
    "B": {
        "desc": "modified: 5 workers, list 50 ms / view 30 ms / search 200 ms, mix 60/30/10",
        "target_env": {"WORKERS": "5", "WORK_LIST": "0.05", "WORK_VIEW": "0.03", "WORK_SEARCH": "0.20"},
        "mix": "6,3,1",
        "levels": [(20, 5), (50, 10), (80, 20), (100, 20), (150, 25), (200, 50)],
    },
}


def cpu_model():
    if sys.platform == "win32":
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0")
        return winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    return platform.processor() or platform.machine()


def write_env():
    import locust
    lines = [
        f"date:       {datetime.now().astimezone().isoformat(timespec='seconds')}",
        f"cpu:        {cpu_model()} ({psutil.cpu_count(False)} cores / {psutil.cpu_count(True)} threads)",
        f"ram:        {psutil.virtual_memory().total / 2**30:.1f} GiB",
        f"os:         {platform.platform()}",
        f"python:     {platform.python_version()}",
        f"locust:     {locust.__version__}",
        "topology:   target and Locust on the same machine, 127.0.0.1, single Locust process",
        f"window:     spawn, then {WARMUP_S}s warm-up (discarded), then {MEASURE_S}s measured",
        "think time: uniform 0.5-1.5 s (mean 1.0 s)",
        "data:       in-memory, fixed JSON body (~40 bytes), no database",
    ]
    text = "\n".join(lines)
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / "env.txt").write_text(text + "\n", encoding="utf-8")
    print(text)


def write_config(out, cfg):
    config = {
        "desc": cfg["desc"],
        "target_env": cfg["target_env"],
        "mix": cfg["mix"],
        "levels": cfg["levels"],
        "warmup_s": WARMUP_S,
        "measure_s": MEASURE_S,
    }
    (out / "config.json").write_text(json.dumps(config, indent=1), encoding="utf-8")


def wait_port(timeout=10):
    end = time.time() + timeout
    while time.time() < end:
        try:
            with socket.create_connection((HOST, PORT), timeout=0.5):
                return
        except OSError:
            time.sleep(0.1)
    raise RuntimeError("target did not start")


def port_free():
    with socket.socket() as s:
        return s.connect_ex((HOST, PORT)) != 0


class TreeCPU:

    def __init__(self, pid):
        self.root = psutil.Process(pid)
        self.tracked = {}

    def sample(self):
        try:
            procs = [self.root] + self.root.children(recursive=True)
        except psutil.NoSuchProcess:
            return 0.0
        total = 0.0
        for p in procs:
            if p.pid not in self.tracked:
                self.tracked[p.pid] = p
                p.cpu_percent(None)
                continue
            try:
                total += self.tracked[p.pid].cpu_percent(None)
            except psutil.NoSuchProcess:
                pass
        return total


def start_target(cfg):
    return subprocess.Popen(
        [sys.executable, str(HERE / "target.py")],
        env={**os.environ, **cfg["target_env"], "PORT": str(PORT)},
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    )


def start_locust(cfg, users, rate, run_time, prefix, log):
    return subprocess.Popen(
        [sys.executable, "-m", "locust", "-f", str(HERE / "locustfile.py"),
         "--host", f"http://{HOST}:{PORT}", "--headless",
         "--users", str(users), "--spawn-rate", str(rate),
         "--run-time", f"{run_time}s", "--csv", str(prefix), "--csv-full-history",
         "--only-summary"],
        env={**os.environ, "MIX": cfg["mix"], "WARMUP_S": str(WARMUP_S)},
        stdout=log, stderr=subprocess.STDOUT,
    )


def sample_cpu_until_exit(target, locust_proc):
    target_cpu = TreeCPU(target.pid)
    locust_cpu = TreeCPU(locust_proc.pid)
    target_cpu.sample()
    locust_cpu.sample()
    psutil.cpu_percent(None)
    t0 = time.time()
    samples = []
    while locust_proc.poll() is None:
        time.sleep(1)
        samples.append({
            "t": round(time.time() - t0, 1),
            "target": round(target_cpu.sample(), 1),
            "locust": round(locust_cpu.sample(), 1),
            "system": psutil.cpu_percent(None),
        })
    return samples


def mean_max(window, key):
    values = [s[key] for s in window] or [0.0]
    return {"mean": round(sum(values) / len(values), 1), "max": round(max(values), 1)}


def cpu_report(samples, window_start):
    window = [s for s in samples if s["t"] > window_start]
    return {
        "note": "process % is of ONE logical CPU (100 = one core busy); system % is of the whole machine",
        "window_start_s": window_start,
        "target": mean_max(window, "target"),
        "locust": mean_max(window, "locust"),
        "system": mean_max(window, "system"),
        "samples": samples,
    }


def run_level(variant, cfg, users, rate, out):
    spawn_s = users / rate
    window_start = spawn_s + WARMUP_S
    run_time = int(window_start + MEASURE_S + 1)
    prefix = out / f"u{users}"

    if not port_free():
        raise RuntimeError(f"port {PORT} is busy: stop the other server first")

    target = start_target(cfg)
    try:
        wait_port()
        with open(f"{prefix}_locust.log", "w", encoding="utf-8") as log:
            locust_proc = start_locust(cfg, users, rate, run_time, prefix, log)
            samples = sample_cpu_until_exit(target, locust_proc)
    finally:
        target.terminate()
        target.wait(10)

    cpu = cpu_report(samples, window_start)
    Path(f"{prefix}_cpu.json").write_text(json.dumps(cpu, indent=1), encoding="utf-8")
    print(f"  {variant} u{users}: done, locust CPU mean {cpu['locust']['mean']}%, "
          f"target CPU mean {cpu['target']['mean']}%")


def main(variants, levels=None, out_name=None):
    write_env()
    for v in variants:
        cfg = dict(VARIANTS[v])
        if levels:
            cfg["levels"] = [(users, rate) for users, rate in cfg["levels"] if users in levels]
        out = RESULTS / (out_name or v)
        out.mkdir(parents=True, exist_ok=True)
        write_config(out, cfg)
        print(f"\n== variant {v}: {cfg['desc']}")
        for users, rate in cfg["levels"]:
            run_level(v, cfg, users, rate, out)
            time.sleep(3)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("variants", nargs="*", default=["A", "B"], type=str.upper, choices=list(VARIANTS))
    parser.add_argument("--levels", type=int, nargs="+", help="only these user counts")
    parser.add_argument("--out", help="results sub-folder (default: the variant name)")
    args = parser.parse_args()
    if args.out and len(args.variants) != 1:
        sys.exit("--out needs exactly one variant")
    main(args.variants, args.levels, args.out)
