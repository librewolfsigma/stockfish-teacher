# Release checklist — v0.1.1

Everything below was verified in this repository before this checklist was
committed; the maintainer only executes the publish steps (they need
GitHub/PyPI credentials that must not live in the sandbox).

## 1. Verified before this checklist (evidence in PROGRESS.md)

- [x] Full test suite green locally, including lc0/Maia tests
      (233 passed, 0 skipped — round 3b).
- [x] CI on the release-commit SHA: windows / test(3.11) / test(3.12) /
      packaging = success. macOS may sit "queued" on GitHub runner
      capacity — that is a runner-availability issue, not a code gate.
- [x] `python3 -m build` produces sdist + wheel; `twine check dist/*`
      passes; the wheel installs into a fresh venv and `teacher --version`
      prints 0.1.1.
- [x] Packaging content policy (CI job): sdist has LICENSE, no `.env`,
      no `*.db`, no `*.pb.gz`, no `weights/`, nothing over 1 MB.
- [x] Live end-to-end: `import` (lichess) → `plan` → `report` on real
      imported games; `doctor` reports a healthy install.

## 2. Publish steps (maintainer, with credentials)

```bash
# tag the release commit (the SHA that CI verified)
git tag -a v0.1.1 -m "v0.1.1: verified explanations, import/plan/report, doctor" <sha>
git push origin v0.1.1

# GitHub release with the built artifacts
gh release create v0.1.1 dist/* --title "v0.1.1" \
  --notes-file RELEASE_NOTES_v0.1.1.md

# optional, when PyPI credentials exist:
python3 -m twine upload dist/*
```

## 3. After publishing

- [ ] Fresh venv: `pip install stockfish-teacher==0.1.1` (or from the
      GitHub release wheel), then `teacher doctor` — expect version 0.1.1
      and a clear Stockfish-download message on a clean machine.
- [ ] Confirm the GitHub release page renders the notes and the two
      artifacts (sdist + wheel).
- [ ] Bump `__version__` in `teacher/__init__.py` on main to 0.1.2.dev
      only when the next round starts (not before release).

## Honest gaps documented at release time

- macOS CI proof pending GitHub runner capacity (never failed — never ran).
  ✅ RESOLVED 2026-12-09: the `macos` CI job now runs green on every push
  (first green run 48322230536 on b3d6070; green again in 48328976359 and
  48343377158) — the capacity problem did not return after the macOS-13
  retirement fix (ROADMAP C1).
- chess.com import returns 403 from datacenter IPs (Cloudflare); lichess
  import is reliable. Documented in README and the import module.
- No reminder scheduling inside the tool; `teacher plan` prints the plan.
