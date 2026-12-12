# Release checklist — v0.8.0

Everything below was verified in this repository on 2026-12-11 before this
checklist was committed; the maintainer only executes the publish steps
(they need GitHub/PyPI credentials that must not live in the sandbox).

## 1. Verified before this checklist (evidence in PROGRESS.md, S43)

- [x] Full test suite green locally: **718 passed, 4 skipped, exit 0**
      (Stockfish 19, 12:03) — includes the packaging guards
      (tests/test_packaging.py) and the calendar-rollover fixes.
- [x] CI green on the last feature commit (`c17046e`, S42): all 8 jobs —
      windows / test(3.11) / test(3.12) / macos / nosf / packaging /
      gates / claims.  Release prep (S43) re-runs the suite and CI.
- [x] `python3 -m build` produces sdist + wheel with the correct version
      (single source `teacher.__version__ = "0.8.0"`, dynamic wiring
      pinned by test_packaging.py since the 0.0.0 blocker).
- [x] `twine check dist/*` — PASSED for both artifacts, no warnings.
- [x] The wheel installs into a fresh venv (Python 3.12, no repo code on
      the path): `teacher --version` prints `teacher 0.8.0`; `teacher
      doctor` without an engine prints the honest PROBLEM/FIX download
      message and exits 1 (problems found — the pinned doctor
      semantics, test_doctor.py; exit 0 only when healthy; never a
      crash on a clean machine).
- [x] Packaging content policy (CI job parity, checked by hand): sdist
      carries LICENSE, CHANGELOG.md, README, examples/; no `.env`, no
      `*.db`, no `*.pb.gz`, no `weights/`, nothing over 1 MB.
- [x] Live end-to-end rehearsal (S44): the whole user journey through
      the 0.8.0 wheel in a fresh venv on a real 12-game corpus —
      review/drill/due/plan/repertoire/deviations/opponents/tiers/goals/
      lab/report/confidence/doctor all exit 0 (evidence in
      PROGRESS.md); the rehearsal found and fixed plan's crash on
      header-only games before release.
- [x] `teacher --version` works with NO engine configured (argparse
      prints before any engine resolution).

## 2. Publish steps (maintainer, with credentials)

```bash
# tag the release commit (the SHA that CI verified)
git tag -a v0.8.0 -m "v0.8.0: the coaching round — habit loop, repertoire/opponents/deviations, tiers, evidence lab, 80% confidence floor" <sha>
git push origin v0.8.0

# GitHub release with the built artifacts
gh release create v0.8.0 dist/* --title "v0.8.0" \
  --notes-file RELEASE_NOTES_v0.8.0.md

# optional, when PyPI credentials exist:
python3 -m twine upload dist/*
```

## 3. After publishing

- [ ] Fresh venv: `pip install stockfish-teacher==0.8.0` (or from the
      GitHub release wheel), then `teacher doctor` — expect version 0.8.0
      and a clear Stockfish-download message on a clean machine.
- [ ] Confirm the GitHub release page renders the notes and the two
      artifacts (sdist + wheel).
- [ ] Bump `__version__` in `teacher/__init__.py` (and the pin in
      tests/test_packaging.py) only when the next round starts, not
      before release.

## Honest gaps documented at release time

- The nightly-audit is an engine-noise signal, not a release gate (its
  own header: "an engine build can flip a quiet-move verdict").  Since
  S45 (2026-12-11) it audits with the CALIBRATED engine (official SF19)
  instead of apt's stockfish, so a below-floor dip is now comparable
  with the stored KIND_AGREEMENT rates; the 2026-12-11 dip (hanging
  78.6%, fork 75% on apt stockfish) was engine-version noise, not a
  detector regression.  A red nightly on SF19 still deserves a look —
  the confidence step reds BY DESIGN.

- Hanging confidence sits at ZERO margin on fresh audits: pooled with
  the stored SF19 full-pool calibration it clears the 80% floor
  (276/344 = 80.2%), but the nightly's fresh-only tripwire reds BY
  DESIGN (77.4-79.8% fresh).  Diagnosis + the fix row: docs/ROADMAP.md
  W1.7 (measure the capture's consequence, not its geometry).  The
  maintainer decides: ship 0.8.0 with this documented, or hold for
  W1.7.  Fork clears pooled (83.3%).
- chess.com import returns 403 from datacenter IPs (Cloudflare);
  lichess import and PGN file/dir import are reliable.  Documented in
  README and the import module.
- PyPI upload is optional and untested from this project (no
  credentials in the sandbox); the GitHub release + wheel is the
  supported install path until then.
- The evidence lab (repeat-cause rates) quotes numbers only at n ≥ 5
  cause-carrying weak moves per bucket; smaller corpora print the
  honest "too few weak moves for a claim" line instead of a rate.
- No reminder scheduling inside the tool; `teacher plan` prints the
  plan (the habit loop's `teacher due` is the daily entry point).
