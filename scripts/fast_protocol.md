# The "fast" protocol — revival spec and manual fallback

The owner asked for a never-stop fast development loop on this repo
("Never stop fast").  A scheduled task named `fast` existed in an earlier
session; the scheduler tool has since been unavailable in every recheck
(rounds 5-6 recorded the verdict, and the S12 round reconfirmed it with
the exact runtime error `No such tool available: cron`).  Nothing about
the loop's content failed — the runtime dropped the tool.  This file
keeps the loop's specification so it can be revived byte-identically the
moment the tool returns, and defines the manual fallback until then.

## Scheduled-task spec (revival)

- **Name**: `fast`
- **Schedule**: hourly cron, expression `0 0 * * * ?` (6-field:
  sec min hour day month week).  The original schedule is not recorded
  anywhere that survived the recycles; hourly is the standing assumption
  — change it here first if the owner asks for a different cadence.
- **Payload** (sent to the agent verbatim on each firing):

  > Fast round on /home/z/my-project (stockfish-teacher).  Read
  > PROGRESS.md tail + docs/ROADMAP.md; pick the highest-value
  > documented item that fits in one round (feature, gap from
  > docs/competitive-analysis.md, or a docs/KNOWN_LIMITS.md item with an
  > owner-approved remedy).  Implement with tests, run the full suite
  > with STOCKFISH_PATH=/tmp/my-project/bin/stockfish, browser-verify
  > any viewer change at 375px and desktop, commit with a gates-compliant
  > subject, then: if a GH token exists in .env, push main + any new tag
  > and dispatch publish-release for it; if not, refresh
  > download/delivery/ via scripts/refresh_delivery.sh and say so.
  > Release a new version only when meaningful changes exist.  Never
  > fabricate results; never push without credentials; stop the round
  > cleanly with a short English report.

- **Revival**: when the scheduler tool is available again, create the
  task with exactly the name/schedule/payload above (one `cron` create
  call) and delete this file's TODO block.

## Manual fallback (current state)

Every owner message counts as one fast round; the standing instruction
"continue the big update and release the latest version" is fulfilled
per the payload above.  The pending release rides along automatically:
the round attempts the push, and when credentials are missing it
refreshes download/delivery/ (bundle + patches + APPLY.md with the
exact push/publish commands) so the owner can complete the release from
any machine.

## Status log

- 2026-12-07 (S12 round): scheduler recheck — `No such tool available:
  cron` (6th consecutive verdict across rounds 5, 6 and S12).  Protocol
  documented; manual fallback in force; v0.2.2 release pending push.
- 2026-12-07 (S13 round): v0.2.2 push + publish completed (see PROGRESS
  S13); manual fallback remains in force, scheduler tool still absent.
