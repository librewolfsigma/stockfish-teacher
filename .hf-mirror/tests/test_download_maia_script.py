"""scripts/download_maia.sh contract tests (offline, no real download).

The audited bug: the Elo argument was spliced into a `python3 -c` string
(`MAIA_WEIGHTS_SHA256.get(${ELO}, '')`), so any non-numeric argument was
arbitrary code execution, and sha256sum was assumed present (macOS ships
`shasum`, not `sha256sum`).

These tests run the script with a stubbed curl (offline), so the whole
flow -- allowlist validation, checksum-table lookup via argv, checksum
comparison -- is exercised without touching the network.
"""
from __future__ import annotations

import pathlib
import shutil
import stat
import subprocess
import textwrap

SCRIPT = (pathlib.Path(__file__).resolve().parent.parent
          / "scripts" / "download_maia.sh")


def _run_script(tmp_path: pathlib.Path, elo: str) -> subprocess.CompletedProcess:
    """Run a COPY of the script inside tmp_path (so ROOT is the tmp tree
    and the repo's real weights/ is never touched)."""
    scripts = tmp_path / "scripts"
    scripts.mkdir(exist_ok=True)
    local = scripts / "download_maia.sh"
    shutil.copy(SCRIPT, local)
    return subprocess.run(["bash", str(local), elo],
                          capture_output=True, text=True, timeout=120)


def test_rejects_non_numeric_elo(tmp_path) -> None:
    result = _run_script(tmp_path, "abc")
    assert result.returncode != 0
    assert "must be one of" in result.stderr


def test_rejects_injection_attempt(tmp_path) -> None:
    sentinel = tmp_path / "pwned"
    # what used to be arbitrary python: MAIA_WEIGHTS_SHA256.get(${ELO}, '')
    payload = "1500); __import__('os').system('touch %s'); (" % sentinel
    result = _run_script(tmp_path, payload)
    assert result.returncode != 0
    assert not sentinel.exists(), "the Elo argument executed as code"


def test_rejects_elo_not_in_allowlist(tmp_path) -> None:
    result = _run_script(tmp_path, "9999")
    assert result.returncode != 0
    assert "must be one of" in result.stderr


def test_elo_is_passed_as_argv_not_spliced() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert "sys.argv[1]" in source  # the table lookup reads argv
    assert "MAIA_WEIGHTS_SHA256.get(${ELO}" not in source  # no splicing


def test_sha256_fallback_is_present() -> None:
    source = SCRIPT.read_text(encoding="utf-8")
    assert "shasum -a 256" in source  # macOS has no sha256sum


def test_full_run_offline_checksum_mismatch(tmp_path) -> None:
    """Stub curl to deliver a VALID gzip of junk: gzip -t passes, the
    checksum table lookup runs, and the script must fail loudly with
    CHECKSUM MISMATCH."""
    bin_dir = tmp_path / "bin"
    bin_dir.mkdir()
    fixture = tmp_path / "fixture.gz"
    fixture.write_bytes(__import__("gzip").compress(b"junk payload"))
    stub_curl = bin_dir / "curl"
    stub_curl.write_text(textwrap.dedent(f"""\
        #!/usr/bin/env bash
        # curl -L --fail URL -o FILE  ->  deliver the fixture instead
        cp "{fixture}" "$5"
        echo "stub curl delivered fixture for $3" >&2
    """))
    stub_curl.chmod(stub_curl.stat().st_mode | stat.S_IEXEC)
    env = {"PATH": f"{bin_dir}:/usr/local/bin:/usr/bin:/bin", "HOME": str(tmp_path)}
    # copy the script into the tmp tree: ROOT is then tmp_path, so the
    # download lands in tmp weights/, never in the repo's real weights/
    scripts = tmp_path / "scripts"
    scripts.mkdir(exist_ok=True)
    shutil.copy(SCRIPT, scripts / "download_maia.sh")
    result = subprocess.run(["bash", str(scripts / "download_maia.sh"), "1500"],
                            capture_output=True, text=True, timeout=120, env=env)
    assert result.returncode != 0
    assert "CHECKSUM MISMATCH" in result.stderr
    assert (tmp_path / "weights" / "maia-1500.pb.gz").exists()
