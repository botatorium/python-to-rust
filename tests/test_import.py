import subprocess
import sys
import textwrap
from pathlib import Path

from helpers import probe_env

ROOT = Path(__file__).resolve().parent.parent


def test_import_is_fast_offline_and_side_effect_free():
    probe = textwrap.dedent(
        """
        import socket, sys, time
        def no_net(*a, **k): raise AssertionError("network call at import")
        socket.socket.connect = no_net
        socket.create_connection = no_net
        socket.getaddrinfo = no_net
        t = time.perf_counter()
        import python_to_rust.runtime, python_to_rust.porter, python_to_rust.runners
        dt = time.perf_counter() - t
        third_party = [m for m in ("openai", "gradio", "httpx", "requests", "dotenv") if m in sys.modules]
        print(dt, third_party)
        """
    )
    r = subprocess.run(
        [sys.executable, "-c", probe],
        check=False,
        env=probe_env(),  # no API keys, no PATH
        cwd=ROOT,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert r.returncode == 0, r.stderr
    seconds, third_party = r.stdout.split(" ", 1)
    assert float(seconds) < 3.0
    assert third_party.strip() == "[]"
    assert r.stderr == ""
