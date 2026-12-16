import json
import os
import queue
import subprocess
import sys
import threading
import time


class OwnedWorker:
    def __init__(self, lightweight=False):
        self.process = None
        self.lightweight = lightweight

    def _read(self, timeout=10):
        messages = queue.Queue(maxsize=1)
        threading.Thread(target=lambda: messages.put(self.process.stdout.readline()), daemon=True).start()
        try:
            line = messages.get(timeout=timeout)
        except queue.Empty:
            self.stop()
            raise TimeoutError("Owned worker handshake timed out") from None
        if not line:
            raise RuntimeError("Owned worker exited before handshake")
        return json.loads(line)

    def start(self):
        if self.process and self.process.poll() is None:
            raise ValueError("Owned worker already running")
        arguments = [sys.executable, "-m", "llm.fault_tolerance.worker_fixture"]
        if self.lightweight:
            arguments.append("--lightweight")
        env = {
            key: value
            for key, value in os.environ.items()
            if key.upper() in {"SYSTEMROOT", "WINDIR", "PATH", "TEMP", "TMP", "PYTHONPATH"}
        }
        env.update(OMP_NUM_THREADS="1", MKL_NUM_THREADS="1", PYTHONIOENCODING="utf-8")
        self.process = subprocess.Popen(
            arguments,
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            encoding="utf-8",
            env=env,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        try:
            return self._read(timeout=30)
        except BaseException:
            self.stop()
            raise

    def health(self):
        if not self.process or self.process.poll() is not None:
            return False
        self.process.stdin.write("PING\n")
        self.process.stdin.flush()
        return self._read()["status"] == "HEALTHY"

    def stop(self, graceful=False):
        if self.process and self.process.poll() is None:
            if graceful:
                self.process.stdin.write("STOP\n")
                self.process.stdin.flush()
            else:
                self.process.terminate()
            try:
                self.process.wait(timeout=3)
            except subprocess.TimeoutExpired:
                self.process.kill()
                self.process.wait(timeout=3)
        if self.process:
            for stream in (self.process.stdin, self.process.stdout):
                if stream:
                    stream.close()


def termination_experiment(lightweight=False):
    if not lightweight:
        import psutil

        if psutil.virtual_memory().available < 768 * 1024 * 1024:
            return {
                "status": "BLOCKED",
                "reason": "At least 768 MiB available RAM required before spawning a second PyTorch process",
            }
    worker = OwnedWorker(lightweight)
    try:
        first = worker.start()
        healthy = worker.health()
        started = time.perf_counter()
        worker.stop()
        detected = time.perf_counter() - started
        restarted = time.perf_counter()
        second = worker.start()
        return {
            "status": "VERIFIED",
            "first_mode": first["mode"],
            "restart_mode": second["mode"],
            "health_verified": healthy,
            "detection_s": detected,
            "recovery_s": time.perf_counter() - restarted,
            "recovered": worker.health(),
            "scope": "only the subprocess handle created by this lab",
        }
    finally:
        worker.stop(graceful=True)
