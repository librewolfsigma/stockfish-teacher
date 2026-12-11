#!/usr/bin/env python3
"""S43 release prep (mechanical edits): bump to 0.8.0, cut the CHANGELOG
release section, fix the README's stale release sentence."""
from __future__ import annotations

import pathlib

ROOT = pathlib.Path("/home/z/my-project")

# 1. the single version source + its packaging pin (idempotent)
init_p = ROOT / "teacher" / "__init__.py"
t = init_p.read_text()
if '__version__ = "0.8.0"' not in t:
    assert '__version__ = "0.7.1"' in t
    init_p.write_text(t.replace('__version__ = "0.7.1"', '__version__ = "0.8.0"', 1))

pack_p = ROOT / "tests" / "test_packaging.py"
t = pack_p.read_text()
if 'teacher.__version__ == "0.8.0"' not in t:
    assert 'teacher.__version__ == "0.7.1"' in t
    pack_p.write_text(t.replace('teacher.__version__ == "0.7.1"',
                                'teacher.__version__ == "0.8.0"', 1))

# 2. CHANGELOG: cut [0.8.0], re-file the case fallback under Fixed, merge
#    the stray second Added block into the first (all scoped to the
#    [0.8.0] section: earlier releases have their own Added/Fixed headers)
cl_p = ROOT / "CHANGELOG.md"
t = cl_p.read_text()
if "## [0.8.0] - 2026-12-11" not in t:
    old_head = "## [Unreleased]\n"
    assert old_head in t
    t = t.replace(old_head,
                  "## [Unreleased]\n\nNothing yet.\n\n## [0.8.0] - 2026-12-11\n", 1)

rel_start = t.index("## [0.8.0] - 2026-12-11\n")
rel_end = t.index("## [0.7.1]", rel_start)
head, section, tail = t[:rel_start], t[rel_start:rel_end], t[rel_end:]

case_bullet = """- **find_stockfish case fallback**: a `STOCKFISH_PATH` spelled with
  the wrong case (Windows `Stockfish.EXE` on a case-sensitive
  filesystem) now resolves the real binary instead of dying; no match
  still raises honestly.
"""
assert case_bullet in section
section = section.replace(case_bullet, "", 1)
fixed_anchor = "  fork 7/8 = **87.5%** — floor cleared, `teacher confidence` exits 0.\n"
assert fixed_anchor in section
section = section.replace(fixed_anchor,
                          fixed_anchor + "\n" + case_bullet.rstrip("\n") + "\n", 1)
# the confidence system: its own ### Added header after Fixed -> move the
# bullet into the first Added section (end of it, before ### Changed)
conf_start = section.index("### Added\n", section.index("### Fixed\n"))
conf_bullet_start = section.index("- **The confidence system", conf_start)
conf_block = section[conf_bullet_start:].rstrip("\n") + "\n"
section = section[:conf_bullet_start].rstrip("\n") + "\n\n"
changed_anchor = section.index("### Changed\n")
section = section[:changed_anchor] + conf_block + "\n" + section[changed_anchor:]

t = head + section + tail
cl_p.write_text(t)
print("version + changelog done")

# 3. README: the stale v0.1.1 release sentence
rd_p = ROOT / "README.md"
t = rd_p.read_text()
old = """Release-ready: the v0.1.1 sdist + wheel build with the correct version
(0.0.0 packaging blocker fixed), pass `twine check` with no warnings, and
install cleanly into a fresh venv — publish steps in
[`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md)."""
assert old in t
rd_p.write_text(t.replace(old, """Release-ready: the 0.8.0 sdist + wheel build with the correct version,
pass `twine check` with no warnings, and install cleanly into a fresh venv —
publish steps in [`docs/RELEASE_CHECKLIST.md`](docs/RELEASE_CHECKLIST.md).""", 1))
print("README done")
