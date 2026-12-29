#!/usr/bin/env python3
"""Shared process wall-time, peak-RSS and disk-delta monitor for M1 benchmarks."""
from __future__ import annotations

import json
import shutil
import subprocess
import threading
import time
from pathlib import Path

import psutil


class Monitor:
    def __init__(self, interval: float = 0.02):
        self.interval = interval
        self.peak_rss_bytes = 0
        self.samples = 0
        self._stop = threading.Event()
        self._thread: threading.Thread | None = None

    @staticmethod
    def _rss_tree(proc: psutil.Process) -> int:
        try:
            procs = [proc] + proc.children(recursive=True)
            total = 0
            for p in procs:
                try:
                    total += p.memory_info().rss
                except Exception:  # noqa: BLE001
                    continue
            return total
        except Exception:  # noqa: BLE001
            return 0

    def start(self, proc: psutil.Process) -> None:
        self._stop.clear()
        self._thread = threading.Thread(target=self._loop, args=(proc,), daemon=True)
        self._thread.start()

    def _loop(self, proc: psutil.Process) -> None:
        while not self._stop.is_set():
            rss = self._rss_tree(proc)
            self.peak_rss_bytes = max(self.peak_rss_bytes, rss)
            self.samples += 1
            time.sleep(self.interval)

    def stop(self) -> int:
        self._stop.set()
        if self._thread:
            self._thread.join(timeout=1)
        return self.peak_rss_bytes


def run_measured(cmd: list[str] | str, timeout: int = 1800, shell: bool = False,
                 cwd: Path | None = None, env: dict | None = None) -> dict:
    t0 = time.perf_counter()
    disk0 = shutil.disk_usage("C:\\").free
    p = subprocess.Popen(cmd, shell=shell, cwd=str(cwd) if cwd else None, env=env,
                         stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                         encoding="utf-8", errors="replace")
    mon = Monitor()
    mon.start(psutil.Process(p.pid))
    stdout, stderr = p.communicate(timeout=timeout)
    peak = mon.stop()
    elapsed = time.perf_counter() - t0
    disk1 = shutil.disk_usage("C:\\").free
    return {
        "command": cmd if isinstance(cmd, str) else " ".join(cmd),
        "returncode": p.returncode,
        "elapsed_s": round(elapsed, 3),
        "peak_rss_mb": round(peak / 1024**2, 1),
        "disk_delta_mb": round((disk0 - disk1) / 1024**2, 2),
        "stdout": stdout,
        "stderr": stderr,
    }
