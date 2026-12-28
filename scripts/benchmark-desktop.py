#!/usr/bin/env python3
"""Read-only desktop baseline: measure idle memory and CPU, and report systemd boot time."""
import argparse
import json
import os
from pathlib import Path
import platform
import statistics
import subprocess
import time


def mem_available(proc):
    values = {}
    for line in (proc / "meminfo").read_text().splitlines():
        key, sep, data = line.partition(":")
        if sep and key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            values[key] = int(data.split()[0]) * 1024
    if not all(key in values for key in ("MemTotal", "MemAvailable")):
        raise ValueError("Memory telemetry unavailable")
    return max(0, values["MemTotal"] - values["MemAvailable"]), values["MemTotal"]


def cpu_times(proc):
    fields = (proc / "stat").read_text().splitlines()[0].split()
    if fields[0] != "cpu" or len(fields) < 5:
        raise ValueError("CPU telemetry unavailable")
    # Guest ticks are already counted in user/nice; avoid counting them twice.
    values = [int(x) for x in fields[1:9]]
    return sum(values), sum(values[3:5])


def cpu_busy(before, after):
    total = after[0] - before[0]
    idle = after[1] - before[1]
    if total <= 0 or idle < 0 or idle > total:
        return None
    return round(100 * (total - idle) / total, 2)


def boot_time():
    try:
        result = subprocess.run(["systemd-analyze", "time"], capture_output=True, text=True,
                                timeout=4, check=False, env={**os.environ, "LC_ALL": "C"})
        return result.stdout.strip() if result.returncode == 0 else None
    except (OSError, subprocess.TimeoutExpired):
        return None


def collect(samples, interval, proc=Path("/proc"), sleep=time.sleep):
    memories, cpu = [], []
    old = cpu_times(proc)
    total = 0
    for _ in range(samples):
        sleep(interval)
        used, total = mem_available(proc)
        memories.append(used)
        new = cpu_times(proc)
        busy = cpu_busy(old, new)
        if busy is not None:
            cpu.append(busy)
        old = new
    mib = 1024 ** 2
    return {"memory_total_mib": round(total / mib, 1),
            "idle_used_memory_median_mib": round(statistics.median(memories) / mib, 1),
            "idle_used_memory_max_mib": round(max(memories) / mib, 1),
            "idle_cpu_median_percent": round(statistics.median(cpu), 2) if cpu else None,
            "valid_cpu_samples": len(cpu), "samples": samples, "interval_seconds": interval}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--samples", type=int, default=10)
    parser.add_argument("--interval", type=float, default=1.0)
    parser.add_argument("--label", default="Paksa OS")
    args = parser.parse_args()
    if not 2 <= args.samples <= 120 or not 0.25 <= args.interval <= 10:
        parser.error("Use 2–120 samples and a 0.25–10 second interval.")
    try:
        result = collect(args.samples, args.interval)
    except (OSError, ValueError, IndexError) as error:
        parser.exit(1, f"Telemetry unavailable: {error}\n")
    result.update(label=args.label[:80], kernel=platform.release(), logical_cpus=os.cpu_count(),
                  systemd_boot_time=boot_time(),
                  note="Measure on an idle desktop after settling. systemd boot time is not login-to-interactive-desktop time.")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
