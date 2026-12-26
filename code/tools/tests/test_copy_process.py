"""Offline regression for a Docker-like launcher and a late-writing plugin."""

import subprocess
import sys
import time
from pathlib import Path

import psutil
import pytest


def test_copy_timeout_stops_child_before_readback(tmp_path, monkeypatch):
    monkeypatch.syspath_prepend(str(Path(__file__).resolve().parents[1] / "scripts"))
    from copy_process import run_copy

    child = """
import os, pathlib, signal, time
signal.signal(signal.SIGTERM, signal.SIG_IGN)
pathlib.Path('ready').write_text(str(os.getpid()))
for _ in range(500):
    if pathlib.Path('readback').exists():
        pathlib.Path('late-write').touch()
        break
    time.sleep(0.01)
"""
    launcher = """
import subprocess, sys, time
subprocess.Popen([sys.executable, '-I', '-S', '-c', sys.argv[1]],
                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
time.sleep(30)
"""
    monkeypatch.chdir(tmp_path)
    wait = subprocess.Popen.wait

    def wait_for_plugin(process, timeout=None):
        if not (tmp_path / "ready").exists() and timeout is not None:
            deadline = time.monotonic() + min(15, timeout)
            while not (tmp_path / "ready").exists() and time.monotonic() < deadline:
                time.sleep(0.01)
            timeout = 0.1
        return wait(process, timeout=timeout)

    monkeypatch.setattr(subprocess.Popen, "wait", wait_for_plugin)
    with pytest.raises(subprocess.TimeoutExpired):
        run_copy([sys.executable, "-I", "-S", "-c", launcher, child], timeout=20)
    pid = int((tmp_path / "ready").read_text())
    (tmp_path / "readback").touch()
    time.sleep(0.15)
    assert not (tmp_path / "late-write").exists()
    assert not psutil.pid_exists(pid) or psutil.Process(pid).status() == psutil.STATUS_ZOMBIE
