"""Run a release copy privately and stop its launcher and plugin before readback."""

import os
import signal
import subprocess
import sys
import time

import psutil


class CopyStopUnconfirmed(subprocess.SubprocessError):
    """The local publisher may still be running; readback cannot settle its outcome."""


def _stop(process: subprocess.Popen[bytes], deadline: float) -> None:
    def remaining() -> float:
        return max(0, deadline - time.monotonic())

    try:
        if sys.platform == "win32":
            try:
                parent = psutil.Process(process.pid)
                parent.suspend()
                children = parent.children(recursive=True)
                for child in reversed(children):
                    try:
                        child.kill()
                    except psutil.NoSuchProcess:
                        continue
            finally:
                process.kill()
                process.wait(timeout=remaining())
            _, alive = psutil.wait_procs(children, timeout=remaining())
            if alive:
                raise CopyStopUnconfirmed
        else:
            # The Ubuntu runner starts the CLI as session leader. Signal the entire
            # group before reaping the launcher so a live plugin cannot outlast it.
            os.killpg(process.pid, signal.SIGKILL)
            process.wait(timeout=remaining())
            while remaining() > 0:
                try:
                    os.killpg(process.pid, 0)
                except ProcessLookupError:
                    return
                time.sleep(min(0.02, remaining()))
            raise CopyStopUnconfirmed
    except (OSError, psutil.Error, subprocess.TimeoutExpired) as error:
        raise CopyStopUnconfirmed from error


def run_copy(command: list[str], *, timeout: float) -> None:
    deadline = time.monotonic() + timeout
    cleanup = min(5.0, timeout / 4)
    process = subprocess.Popen(
        command,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        start_new_session=True,
    )
    try:
        code = process.wait(timeout=max(0, deadline - cleanup - time.monotonic()))
    except subprocess.TimeoutExpired:
        _stop(process, deadline)
        raise
    if code:
        raise subprocess.CalledProcessError(code, command)
