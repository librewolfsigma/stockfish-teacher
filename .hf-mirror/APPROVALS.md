# Maintainer approval log

Decisions taken by the repo owner, recorded here verbatim-faithful so no
phase of work ever proceeds on an assumption about scope.

## 2026-12-07 (current session)

| # | Decision | Status | Source (owner message) |
| --- | --- | --- | --- |
| A1 | Tokens (GitHub PAT + HF token) may be used for this work; they will be burned later by the owner | **Approved** | "use the tokens for now i will burn them later" |
| A2 | Auto-release the newest version tag (v0.2.0), then the fix release (v0.2.1) | **Approved** | "auto release the newest ver tag" |
| A3 | COVERAGE.md retraction of the 29.2→27.4 fallback claim | **Approved, no objection** | "🟢 Accepted. I agree with the retraction. I have no objection." |
| A4 | External verdict remediation items (mobility metric, outpost reachability, factual-vs-strategic wording, benchmark breadth, case review gate, crosscheck doc boundary) | **Approved to implement** | verdict message: "What I would do next, in order" 1–8 |

Conditions attached by the owner to A3, honored in Fix-5:

1. Preserve the **observed result** (29.2 → 27.4 was measured).
2. State the **evidence quality** (the comparison was noise-contaminated).
3. State the **conclusion** (no reliable performance change can be inferred).
4. Do not erase the original numbers — keep them in the historical record,
   clearly marked as invalid for drawing a performance conclusion.
5. Never re-use those numbers elsewhere as evidence of a real change.

## Execution notes for A1 (credentials)

- The approval applies to tokens **stored in the git-ignored `.env`** (600
  perms, never echoed) — the storage convention recorded in PROGRESS.md S0.
- After the sandbox recycle, `.env` contains only `DATABASE_URL`; the PAT
  and HF token no longer exist in the working environment. No credential
  was invented or reconstructed. Every push/publish step that requires the
  PAT is therefore listed under **Blocked — needs owner** in PROGRESS.md
  until the owner re-provisions the token, and release publishing falls
  back to the in-repo `publish-release.yml` workflow (owner's
  `github.token`, dispatch-only), which needs no stored secret.

## Outstanding (owner-owned)

- Re-provision the GitHub PAT into `.env` (or rely on the dispatch
  workflow above), then burn both tokens afterwards as planned.
- Wording sign-off on the 15 positional explanation sentences stays a
  human decision (docs/POSITIONAL_REVIEW.md); the verdict explicitly
  requires fixes before any blanket sign-off, and the owner has not
  granted one.
