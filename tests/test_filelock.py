"""The portable file lock (meme_trader/filelock.py): the engine imported fcntl directly and so could not start
on Windows. The lock must still exclude a second holder and be re-takeable after release."""
import subprocess
import sys

import pytest

from meme_trader.filelock import lock_exclusive, unlock

_TRY_LOCK = (
    "import sys\nfrom meme_trader.filelock import lock_exclusive\n"
    "f = open(sys.argv[1], 'a+')\n"
    "try:\n    lock_exclusive(f, blocking=False)\nexcept OSError:\n    sys.exit(3)\n"
)


def _other_process_can_lock(path) -> bool:
    r = subprocess.run([sys.executable, "-c", _TRY_LOCK, str(path)], capture_output=True, timeout=30)
    assert r.returncode in (0, 3), r.stderr
    return r.returncode == 0


def test_second_process_is_refused_while_locked_and_allowed_after_unlock(tmp_path):
    path = tmp_path / "x.lock"
    with path.open("a+") as f:
        lock_exclusive(f, blocking=False)
        assert not _other_process_can_lock(path)
        unlock(f)
        assert _other_process_can_lock(path)


def test_lock_works_on_append_file_and_writes_still_append(tmp_path):
    path = tmp_path / "ledger.jsonl"
    path.write_text("a\n")
    with path.open("a") as f:
        lock_exclusive(f)
        f.write("b\n")
        unlock(f)
    assert path.read_text() == "a\nb\n"


def test_calls_ledger_appends_on_this_platform(tmp_path):
    from meme_trader.sniper.calls import CallLedger

    led = CallLedger(tmp_path / "calls.jsonl")
    rec = led.call("So11111111111111111111111111111111111111112", "SOL", "me", 1000.0, 1e-6, 150.0)
    assert rec["n"] == 1
    assert CallLedger(tmp_path / "calls.jsonl").records[-1]["hash"] == rec["hash"]


@pytest.mark.parametrize("blocking", [True, False])
def test_lock_can_be_taken_again_after_release(tmp_path, blocking):
    path = tmp_path / "y.lock"
    with path.open("a+") as f:
        lock_exclusive(f, blocking=blocking)
        unlock(f)
        lock_exclusive(f, blocking=blocking)
        unlock(f)


def test_holder_can_still_read_the_file_through_another_handle(tmp_path):
    path = tmp_path / "calls.jsonl"
    path.write_text("x\n")
    with path.open("a") as f:
        lock_exclusive(f)
        assert path.read_text() == "x\n"          # CallLedger re-reads the file while holding the lock
        unlock(f)
