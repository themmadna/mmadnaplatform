# UFC Web App — Project Plan
Last updated: 2026-12-05 (ufcstats site move broke all scrapers → fixed + pushed `b86aae8`; Phase 0.5 rewritten as a card reconcile + new `--upcoming` mode and 2-hourly workflow — pushed `b157ef4`. Today's card (Adesanya vs Kopylov) fixed by hand-run of `--upcoming`.)
Next session: **Code review to-do** — `memory/audits/2026-10-26-code-review/TODO.md`, starting with G1 security (S5-5 `record-fight-status` authz → S6b-1 PUBLIC grant → S1-1 sign-out state leak), then G2. S4-3 pairs with **S-P2-21** (fmd PK + UNIQUE), and S6b-1 overlaps with **S-P2-20** (grants sweep), so do those Phase C leftovers alongside. Verify each premise before fixing. Predictions public launch = `predictionsEnabled` → `!!session`, whenever Bastian decides.
Last refreshed: 2026-05-16

---

## ufcstats site move + automated card reconcile — 2026-12-05 (`main`)

**Checkpoint**
- **Goal:** today's replaced main event (Adesanya vs Magomedov → Kopylov) still showed the old bout. Fix it, fix the scraper, and make card changes (new bouts, swaps, cancellations) sync automatically.
- **Constraints:** event day — the poller and live scraper are running against the same rows. Only never-started `upcoming` rows may be touched. Push only with approval.
- **Progress:** [x] Root cause: ufcstats moved to `https://www.ufcstats.com` → PoW POST 301'd into a GET (no cookie) → every ufcstats fetch silently failed; Phase 0.5 was also add-only and only ran post-event. [x] Fix: POST to the post-redirect origin + `target="00"` difficulty; `canon_ufcstats_url()` for the now-relative hrefs; `_iter_round_rows()` for the restructured round tables. Read-only diff vs DB on Prochazka vs Stirling: Phases 1–4, 12 fights / 64 round rows / 0 diffs. **Pushed `b86aae8`** (approved). [x] Poller swap-resolution rewrote the main event row at 15:00Z as designed. [x] Phase 0.5 rewritten as a reconcile (match → swap in place → insert → delete, with guards); new `--upcoming` (+ `--dry-run`) mode; Phase 0.5 also added to `--live`; new `.github/workflows/upcoming-card-sync.yml` (:40 odd hours). Synthetic edge-case tests pass. [x] Ran `--upcoming` on today's card: Spivac vs Pinto removed (0 votes/predictions), Riley vs G. Santos / Rebecki vs Brener / Daniyalbekov vs Bryczek added + ESPN-linked, Duclos → Letho-Duclos; card positions 1–14. Re-dry-run = no changes. [x] Docs: context/scrapers.md, LESSONS.md. [x] Pushed `b157ef4` (approved). [x] `--live` run (local — `gh workflow run` 403s, the CLI token lacks repo admin): Park vs Tulio + Daniyalbekov vs Bryczek → completed, winners, fmd, 10 rfs rows, no duplicates. Park vs Tulio PARTIAL only because ufcstats had posted R1–R2.
- **Decisions:** swap = update in place (Bastian, matches the poller); `espn_competition_id` kept on swap (clearing it mid-event loses tracking); removal cap `min(4, max(1, 34% of card))`; strict single-fighter names for swaps (no last-name fallback).
- **Known:** `ufc_events.event_name` still "Adesanya vs Magomedov" (Phase 0 keys on `event_url`, never renames; fights are keyed on the name — rename is a separate, careful job). Sterling vs Vallejos (2026-11-21) is PARTIAL (R3 missing) — next Phase 4 run fills it.
- **Scheduler fix (same day):** GitHub dropped most scheduled runs (live: 6h gap mid-card). [x] Bastian created a fine-grained PAT (themmadna, mmadnaplatform, Actions RW, expires 2027-12-05) → `.env` `GITHUB_DISPATCH_TOKEN`. [x] `supabase/deploy_workflow_dispatch_crons.py` deployed: token in Vault, 3 pg_cron jobs (`dispatch-live-event-scraper` */25, `dispatch-post-event-scraper` 0 */2, `dispatch-upcoming-card-sync` 40 odd hours) → `workflow_dispatch`; `--test` → GitHub 204, run started; token not in `cron.job.command`. [x] All 3 scraper workflows → shared concurrency group `ufc-scrapers`. [x] `check_data_freshness.py` fails from 21 days before token expiry. [x] First dispatched live run caught up 6 prelims (Rebecki/Brener + Letho-Duclos matched in place, no dupes). [ ] Push workflow/script/docs commit (awaiting approval).
- **NextSteps:** push; after tonight confirm live runs every ~25 min show `event=workflow_dispatch`; check the UFC 334 no-winner fight flagged by the freshness check (likely a draw/NC — verify per LESSONS before touching); then back to the code-review to-do.

---

## Sectioned code review of `main` — 2026-10-26 (`main`)

**Checkpoint**
- **Goal:** a full correctness sweep of `main`, done section by section rather than in one pass.
- **Constraints:** review only, no code changes. `/code-review ultra` is user-triggered/billed, so it wasn't used.
- **Progress:** [x] `/code-review` with path targets across 8 sections (S1 frontend core · S2 scoring UI · S3 other frontend · S4 scrapers · S5 live events + CI · S6a DB structure · S6b RPCs · S7 ML), 10 findings each. [x] Consolidated into `memory/audits/2026-10-26-code-review/findings.md` + a grouped, ordered `TODO.md` (G1 security → G10 smaller issues).
- **Decisions:** review everything before fixing, because the issues cross sections (name matching, time zones, draw/NC semantics) and are better fixed once. Skipped the one-off `migrate_*`/`fix_*` scripts.
- **Known:** all findings are unverified. S6a-1 (fight_ratings trigger vs cascade delete) needs a rolled-back txn test before anyone assumes auto-delete is broken. S7-1 (ratio mirror) means a retrain → `scoring_model.json` changes → needs sign-off.
- **NextSteps:** see Next session line.

---

## Scrapers + CI → Python 3.12 — 2026-10-26 (`main`)

**Checkpoint**
- **Goal:** get off EOL Python 3.9 so the scraper crons don't break again; replace the `ubuntu-24.04` stopgap pin.
- **Constraints:** don't change ML training behaviour (`scoring_model.json` must not shift silently).
- **Progress:** [x] `requirements.txt` → scraper deps only (unchanged pins); `scikit-learn`/`pandas` moved to `scoring_model/requirements.txt` (no scraper or CI script imports them). [x] Deps installed into local Python 3.12.10 (was a bare install). [x] All 48 repo `.py` files compile on 3.12 with `-W error`. [x] Full pipeline on 3.12: all phases 0→6, exit 0, 0 writes (data already current → same output as 3.9). [x] `scrape_mmadecisions.py --start 2026` on 3.12: dedup intact, stops at 10. [x] Workflows: `python-version: '3.12'`, back to `runs-on: ubuntu-latest`. [x] Interpreter path updated in CLAUDE.md, PROJECT.md, context/scrapers.md, post-event + rpc-deploy skills, `.env.example`.
- **Decisions:** 3.12 (supported to 2028-10; available on Ubuntu 24.04 + 26.04 runners). ML pins left as-is → training still runs on local Python 3.9 until someone upgrades them and retrains.
- **Verified:** first scheduled run on `bc52e76` (Post-Event, 22:07Z) green on 3.12 — setup + install OK, then skipped (UFC 333 window expired, already backfilled).
- **Follow-ups (same day):** [x] `python-dateutil` 2.8.2 → 2.9.0.post0 (not 3.0); `check_data_freshness.py` off `utcnow()`; full pipeline rerun on 3.12 exit 0, 0 writes. Remaining 3.12 warnings are supabase-client internals only. [x] `judge_scores_coverage` rewritten to per-fight matching, scope = decisions + Overturned (other stoppages never have mmadecisions cards — 12 of 2,268 had rows, all Overturned). Dry-run then deployed via new `supabase/deploy_judge_scores_coverage.py`: grants unchanged, 3,340 complete · 156 partial · 703 missing · 1 excess; Yan vs Dvalishvili 3 = 30 rows complete. Baselines updated in schema.md, scrapers.md, post-event + scraper-debug skills.
- **Found, not fixed:** Bashi vs Delgado (2026-07-18) has duplicate scorecards — 36 rows under "Jose Delgado vs Austin Bashi" and "Jose Miguel Delgado vs Austin Bashi". Check whether the frontend double-counts before deleting either set.

---

## CI outage + UFC 333 backfill — 2026-10-26 (`main`)

**Checkpoint**
- **Goal:** UFC 333 stats missing and the next event not showing — find why and backfill.
- **Constraints:** push to `main` needs Bastian's OK (Vercel). `gh` account `ZuskiVibeCode` lacks admin, so it can't trigger `workflow_dispatch`.
- **Progress:** [x] Cause: `ubuntu-latest` → Ubuntu 26.04 has no Python 3.9; every scraper and freshness run failed at setup-python from 2026-10-21 19:48Z. [x] `runs-on: ubuntu-24.04` on the 3 Python workflows, pushed `a2c4dcf` (plus the unpushed `4e546b1`). [x] Full pipeline run locally (`--post-event` window had closed): 1 event, 13 new fights, 14 updated, 62 round rows. [x] Audit: UFC 333 14/14 completed + winners + fmd, rfs = 2 × rounds on every bout, no stale `upcoming` rows; UFC FN Moicano vs Nolan (2026-10-31) 13 fights, start_time 21:00Z, all 13 ESPN comp ids linked. [x] Yan vs Dvalishvili 3 had no scorecards — `scrape_mmadecisions.py` skip check was name-only and matched UFC 323's rematch → now name + event date ±1 day; 2026-only rerun added the 30 rows, all other bouts still skipped. [x] Freshness check: UFC 333 ✅. [x] Freshness hint lists "runs failing in setup".
- **Decisions:** pinned the runner instead of bumping Python — the old ML pins likely won't install on 3.11+. Backfilled with a local run instead of waiting for the cron.
- **Known:** freshness check stays red on Allen vs Duncan 11/12 (Gatto vs Kareckaite draw, `winner=''`) until it ages out of the 30-day window ~2026-11-09 — false positive. (`judge_scores_coverage` over-counting: fixed same day, see the Python 3.12 checkpoint.)
- **NextSteps:** see Next session line.

---

## Server-side pick lock — 2026-10-18 (branch `feature-predictions`)

**Checkpoint**
- **Goal:** close the API path that let a signed-in user insert/change/clear a pick after the fight started (lock was client-only).
- **Constraints:** production migration — Bastian approved, Claude ran it. Reveal (`revealed_at`) must keep working after the fight; scratched-bout picks must still orphan via ON DELETE SET NULL.
- **Progress:** [x] `supabase/migrate_prediction_lock.py` — BEFORE INSERT/UPDATE/DELETE trigger, API roles only; locked = started OR ended OR completed. [x] Dry run (trigger + self-test in one rolled-back transaction) 11/11 PASS; applied; trigger present; rows 48 = 48; live self-test 11/11 PASS (fixtures o1=9106 o2=9105 d=9095). [x] `context/schema.md` updated.
- **Decisions:** clearing a pick after the start is blocked too (would let a miss be erased from the record). Locks at the first bell — no walkout timestamp in the DB; the app keeps the walkout lock. Exemption is by `current_user` (RI actions run as table owner). Not exercised for real: an actual fight-row DELETE (simulated as an owner UPDATE to NULL).
- **Merged (same day):** `feature-predictions` → `main` as `afbdc7c` (Bastian approved); local `main` first merged `origin/main` (keepalive commit) — its one unpushed commit 2deaa23 was already on the feature branch.
- **Cleanup (same day):** all 48 test picks deleted (Bastian's call, all his, 4 cards) before the merge; backup at `espn_probe_logs/predictions_backup_20261018.json` (gitignored, local only). Table now empty.
- **NextSteps:** see Next session line.

---

## Final live test — UFC Fight Night: Buckley vs Malott — 2026-10-17/18 (branch `feature-predictions`)

**Checkpoint**
- **Goal:** exercise the walkout lock on a live card (missed on the previous two) and confirm the poller holds for a third card.
- **Constraints:** read-only monitoring (`pick_watcher.py`, `espn_winner_probe.py`); refused pick changes write nothing, so the lock result comes from Bastian's report, not the logs.
- **Progress:** [x] Pre-card: ESPN 13 bouts = DB 13, all matched, no swaps. [x] Poller: 200 on every response (219 `before_start_time`, 339 live polls); one pg_net 5 s timeout at 01:45Z, next minute fine. [x] 13/13 bouts stamped live (21:16Z → 02:43Z); `ufc_events.ended_at` 02:43:00Z with the main event. [x] Winners in DB 0.2–2.0 min after `fight_ended_at` on all 13 (watcher polls every 2 min). [x] 7 pick changes at 23:06Z, all on bouts not yet started (first bell of those 23:40Z) — correctly allowed. [x] **Walkout lock confirmed** (Bastian, screenshot): Leblanc vs Galanti showed "LOCKED AT THE WALKOUT" while upcoming; changes refused at walkout and after first bell. [x] Profile event view 6–7, 13 graded; spoiler "tap to reveal" badge shown on final bouts.
- **Decisions:** no more live cards needed for predictions. The server-side lock is tested in a rolled-back transaction instead.
- **NextSteps:** see Next session line.

---

## Void picks on never-started bouts — 2026-10-17 (branch `feature-predictions`)

**Checkpoint**
- **Goal:** a pick on a bout that never happened (scratch, or a swap the scraper added as a new row) reads void once the card is over, not "pending" until auto-delete ≥34h later.
- **Constraints:** frontend only, no stored data changes; must agree with the event view, which already hides those bouts.
- **Progress:** [x] (a) 9082 Gatto vs Kareckaite: scrape ran, fmd = Decision - Majority / draw, `fights.winner` stays `''`. [x] `src/eventStatus.js` — `isEventConcluded(event, mainEventFight)` (ended_at OR main event ended OR 8h past start_time), moved out of App.js; event view uses it. [x] `getAllPredictions` returns `fight_started_at` + `event_concluded` (reads `ufc_events.ended_at`). [x] `enrichPick`: `scratched` = fight deleted OR (event concluded AND never started AND not ended) → voided; profile row shows "bout cancelled" for both. [x] 53/53 Jest (+3 void cases, +5 eventStatus), build clean (+22 B). [x] Live check: 35 picks, none newly voided (the only scratch, McGhee vs Sopaj, was already auto-deleted → void via SET NULL).
- **Decisions:** "ended" (fight_ended_at OR status completed) wins over "never started", so a bout the poller missed but the scrape completed grades normally. Accepted risk: if the poller is down again, bouts it never stamped read void between the 8h window and the scrape — the event view already hides them in that case.
- **NextSteps:** see Next session line.

---

## Live poller fix + live test — 2026-10-10 (branch `feature-predictions`)

**Checkpoint**
- **Goal:** `poll-live-fights` works again (ESPN 403) and persists ESPN's winner, so picks grade for anyone opening the event after a fight — tested live on tonight's card.
- **Constraints:** deploy is Bastian's (`python supabase/deploy_poll_live_fights.py`), must land before 21:00Z card start. Poller is shared with production `main`.
- **Progress:** [x] `ESPN_HEADERS` browser UA on the ESPN fetch (curl today: Deno UA → 403, new headers → 200). [x] FINAL writes `fights.winner` (ESPN name); `''` = draw/NC only after 10 min of FINAL with nobody flagged; ended-but-winnerless fights stay in the loop, capped at 6h (`isSettled`). [x] App.js local poll takes only a flagged winner (was recording a lagging flag as a sticky draw). [x] `check_data_freshness.py` counts winners on completed rows only (ESPN winners would have masked a dead scraper). [x] `supabase/replay/replay_poll_live_fights.mjs` — real index.ts under Node, Supabase mocked, real ESPN; UFC 332 replay: 13/13 winners match ufcstats, McGhee swap resolved in place, lag/grace/cap/guard-3 cases pass. [x] 45/45 Jest, build clean. [x] `pick_watcher.py` committed (args, + poller HTTP health per cycle). [x] Poller deployed 2026-10-10 16:16Z as v7 (Bastian approved; Claude ran the deploy script) — first run 200 `before_start_time`. [x] Tonight's monitors running: pick watcher + `espn_winner_probe.py --date 20261010`. 12 picks saved 16:10Z.
- **Decisions:** draw stored as `''` in `fights.winner` (scraper never overwrites a draw, so it stays; it overwrites any real winner with ufcstats spelling). Main's UI only shows `fights.winner` on the Judges tab, which needs scraped round stats — no live spoiler on production.
- **LIVE RESULTS (2026-10-10/11):**
  - Poller: **every** `net._http_response` 200 — `before_start_time` until 21:00Z, then event polling through 02:48Z. 403 fix confirmed.
  - All 12 bouts stamped live by the poller (first bell 21:14Z → main event end 02:48:01Z); `ufc_events.ended_at` stamped in the same cycle the main event went FINAL.
  - Winners in `fights.winner` 0.3–1.2 min after `fight_ended_at` on all 11 decided bouts (watcher polls every 2 min, so real lag is lower).
  - 9082 Gatto vs Kareckaite: ESPN `winner:false` on both, 3 full rounds, no type-22 decision detail → `''` written at +10.8 min (grace path exercised for real). Likely a draw; confirm after scrape.
  - Picks: **7–4, 1 draw/NC** (wrong: Kamaka, Shahbazyan, Franco, Harris). No pick changed during the card → walkout lock not exercised (2nd card running). Nothing revealed yet.
  - Probe note: `espn_winner_probe.py` loads DB rows once at start, so its "ESPN has it, DB does not" lines are stale by the end — read the watcher log for DB state.
- **NextSteps:** see Next session line.

---

## UFC 332 live check + open follow-ups — 2026-10-03

- **Running tonight (read-only, this session):** `espn_winner_probe.py --date 20261003` → `espn_probe_logs/espn_winners_20261003.jsonl`; pick watcher → `espn_probe_logs/pick_watch_20261003.jsonl` (picks + fight rows, changes only). Report due when both exit: walkout lock held, McGhee swap → pick void, Smith vs Whitehead missing from DB, ESPN winners vs picks, gap between fight_ended_at and winner landing.
- **Pre-card finding:** ESPN lists 14 bouts, DB 13 — McGhee's opponent changed Sopaj → Anthony Romero (Bastian picked Sopaj; should void once the poller rewrites the bout after 20:00 UTC start), and Jacobe Smith vs Bruce Whitehead isn't in the DB.
- **UFC 332 RESULTS (2026-10-04):**
  - **Backend poller is broken: ESPN 403s every request** — 359/359 `net._http_response` rows in the retained window (20:54–02:53Z) are `ESPN fetch failed, espnStatus 403`. Reproduced: ESPN returns 403 for `User-Agent: Deno/…` (Deno fetch's default), 200 with none or a browser UA. Previous two cards show the same pattern (UFC 331: 1/12 fights started, Rosas Jr.: 3/12, all with start==end = stamped late by the app, not live). **All live stamps tonight came from the app** (00:39Z, 3 fights at once; 01:08Z one start). Fix: set an explicit User-Agent on the poller's ESPN fetch — same deploy as the winner fix below.
  - Picks: **5–7** by ESPN (Silva, Talbott, Pinas, Wint, Naurdiev). Spoiler reveal worked live: single tap 02:12Z (9054), Reveal all 02:13Z (11 picks). No pick saved during the card, so the walkout lock was not exercised.
  - **Swap not resolved in place:** scraper inserted a NEW row 9070 `Marcus McGhee vs Anthony Romero`; 9060 `McGhee vs Sopaj` was left as-is, so the Sopaj pick isn't voided — it reads pending (hidden from the card list as a never-started bout) until auto-delete removes 9060 ≥34h post-event, then it becomes void via the SET NULL path. Smith vs Whitehead added as 9069.
  - ESPN walkout → first bell: 3–12 min (13 bouts), walkout status seen on 14/14.
- [x] **Persist ESPN winner on the backend** (`poll-live-fights`) — done 2026-10-10, deployed v7. Live grading currently only works if the app is open on the event when the fight ends: App.js polls only fights without `fight_ended_at`, and the cron poller stamps that within a minute — so anyone opening the event afterwards sees "Awaiting result" until the post-event scrape. Deploy needs Bastian.
- [x] **Server-side pick lock.** ✅ 2026-10-18 `trg_ufp_lock_started`. Lock is client-only; RLS lets a signed-in user change a pick via the API after the fight. Add a trigger rejecting insert/update once `fight_started_at` is set (walkout lock would also need the backend to record walkouts). Before public launch.
- [ ] Bastian to check in the app after the card: spoiler "tap to reveal" / Reveal all, Sopaj pick shown as void.

---

## Spoiler protection for pick results — 2026-10-03 (branch `feature-predictions`)

**Checkpoint**
- **Goal:** a graded pick ("Called it" / "Missed") names the winner; under spoiler protection it must stay hidden until the user has watched or chooses to see it.
- **Constraints:** same semantics as fight detail's spoiler Reveal — winner only, no effect on scorecard eligibility (judges reveal is the separate, consequential one). Claude is blocked from running production migrations.
- **Progress:** [x] `src/spoilers.js` — one rule (protection off OR every scheduled round scored OR `revealed_at`). [x] Cards: "Pick in · tap to reveal" badge, no green glow. [x] Event view: "N pick results hidden · Reveal all" bar. [x] Profile: hidden picks counted as "N hidden", out of W–L, form strip and breakdowns; row tap reveals. [x] Fight detail reads/writes `revealed_at`; load check tightened from ANY scored round to ALL (Bastian's call). [x] 45/45 tests, build clean. [x] `supabase/migrate_prediction_revealed_at.py` applied 2026-10-03 (Bastian approved), column verified; branch pushed.
- **Decisions:** per-fight tap + event-level Reveal all (Bastian). "All rounds" = scheduled count, not rounds fought, so a blind scorer of an early finish isn't spoiled. Hide in fight detail clears `revealed_at`. Live viewers with protection on tap to reveal (accepted friction). Scoring right after a live finish, before the scrape marks it completed, doesn't persist a reveal — tap needed.
- **NextSteps:** Check preview: Rosas Jr. vs Barcelos shows "10 pick results hidden" with protection on; Reveal all → 4–6.

---

## Prediction void fix — 2026-10-03 (branch `feature-predictions`)

**Checkpoint**
- **Goal:** Bastian picked every bout on UFC Fight Night: Rosas Jr. vs Barcelos but the app counted ~6.
- **Constraints:** no stored data changes; fix on the feature branch before merging.
- **Progress:** [x] Root cause: the post-event scrape reversed 4 of 10 bouts, and the void check exact-compared `bout_snapshot` to `fights.bout`. [x] Added `splitBout` + `sameMatchup` to `src/fighterNames.js`, used in `predictionStats.enrichPick` and the App.js card loader (which now also maps the stored pick onto the bout's current spelling so the highlight and tap-to-clear still work). [x] `src/predictionVoid.test.js`, 32/32 Jest passing, build clean. [x] Live check: that card now has 10 graded, 0 void (4–6); UFC 332 has 13 pending.
- **Decisions:** matchup equality is order-insensitive and uses `matchesFighter` per name, so a respelling isn't treated as a swap. Accepted trade-off: replacing an opponent with someone of the same last name (>3 chars) won't void.
- **Follow-up (same day):** [x] Bastian chose to keep picks on deleted fights. Wrote `supabase/migrate_prediction_keep_on_delete.py` (fight_id → nullable, FK ON DELETE SET NULL, `event_name` column filled by trigger + backfill). Frontend: `getAllPredictions` loads orphans (`fight_deleted` = null fight_id), `enrichPick` voids them, profile row reads "bout cancelled" and shows the snapshot opponent; React keys moved to prediction `id`. 33/33 tests, build clean. [x] Migration applied 2026-10-03 and verified: 23 rows before/after, FK `ON DELETE SET NULL`, 0 rows missing event_name; rolled-back end-to-end test confirmed a deleted fight leaves its pick with fight_id NULL and event_name intact. Code pushed as a6e30eb. The 9042 pick itself is unrecoverable.
- **Soft launch (same day):** Bastian wants predictions in production but hidden from the public. Added `src/featureFlags.js` — `predictionsEnabled(session)` allowlists Bastian's auth user id. Off = no prediction row (card falls back to the vote row, same as `main`), no Picks tab, no prediction queries. UI gate only; RLS still lets any signed-in user write their own picks via the API (accepted). To launch publicly: make it return `!!session`.
- **NextSteps:** (1) Check the preview signed in (prediction row + Picks tab, Rosas Jr. vs Barcelos 4–6) and as a guest (vote rows only, no Picks tab). (2) Merge `feature-predictions` → `main` with Bastian's go — that's the production deploy. Note the profile rebuild (Votes/Settings tabs) DOES go public with it.

---

## Swipe-to-Predict — 2026-09-26 (branch `feature-predictions`, NOT merged)

**Checkpoint**
- **Goal:** let signed-in users pick a winner on upcoming fights, grade those picks automatically, and give the profile page a record worth looking at — broken down by division, sex and title status.
- **Constraints:** guests cannot predict (a sessionStorage record evaporates on tab close); production untouched until Bastian merges; Claude is blocked from production deploys by the auto-mode classifier, so the migration and any Edge Function deploy must be run by Bastian.
- **Progress:** feature complete on branch, 10 commits, all verified on the Vercel preview against live data. Table `user_fight_predictions` created and RLS-verified. 29 unit cases passing across `fighterNames.js` + `predictionStats.js`. 11 real picks stored on the 2026-09-26 card.
- **Decisions:**
  - **One action row, never two** — prediction owns the card before and during a fight, voting takes the slot back after. They're complementary: a pick is about a fight that hasn't happened, while dislike ‹ like ‹ **favorite** is a quality ranking of a fight you've *watched* (favorite is the tier above like, NOT a pre-event bookmark — Bastian corrected this).
  - **Vote gate moves from event-level to fight-level.** `isVotingLocked` opened voting on all 13 bouts the moment the first prelim started, hours before most fights happened. Fixing that is what makes one row possible.
  - **Predictions close at the WALKOUT**, not the first bell — client-side only, so `fight_started_at` keeps meaning "first bell" and no stored data changes meaning.
  - **A pick refers to a MATCHUP, not a fighter.** If the bout no longer reads as it did when picked (swap, withdrawal, scratch), the pick is void — shown as such, never silently dropped. That's why `bout_snapshot` stores the whole bout string: if only the *opponent* is replaced, the chosen name still matches and the swap goes undetected.
  - **No stored `correct` column** — correctness is derived, so a scraper correction can't leave a stale verdict.
  - **Under 5 graded picks, no percentage.** Groups sort by volume, never accuracy. Draws and voids sit outside the win/loss denominator.
  - Dropped after review: identity strip, winner shown on vote rows, voids in the form strip. Paging at 50.
- **NextSteps:** (1) Merge to `main` when ready — that's the go-live decision, Vercel deploys on push. (2) ~~Persist ESPN's live winner~~ done in `poll-live-fights` 2026-10-10. (3) ~~`context/live-events.md` write-up~~ done 2026-10-18 ("Prediction locks + pick grading").

---

## App Audit Backlog — 2026-05-16

Full report in `memory/audits/2026-05-16-app/`. Read-only audit, no fixes applied.

**Checkpoint**
- **Goal:** comprehensive frontend audit — functional bugs, data fetching, components, perf, UI/UX (Pulse), a11y, auth/security, build/deps, tests, Playwright recommendation
- **Constraints:** read-only — no code changes, no deploys; output a written report, fixes come after Bastian reviews
- **Progress:** audit complete; 11 report files written; 0 P0s + 8 P1s + 15 P2s catalogued with proposed (unapplied) fixes in `99-followups.md`
- **Decisions:** none yet — Bastian to triage. Two PROGRESS.md claims overstated reality: Phase 8 (Pulse) is partially regressed across 5 components, and Phase 8f.4 modal focus management is not implemented.
- **NextSteps:** triage the P1s next session. Suggested order: (F3) delete debug `console.log`s — trivial; (F4) delete `App.test.js` non-test; (F5) delete `src/*copys/` dead code; (F6) clear guest sessionStorage on sign-out; (F1) Pulse token sweep across 5 judge/login components; (F2) modal focus trap.

**P1 audit findings** (full detail in `memory/audits/2026-05-16-app/99-followups.md`)
- [ ] **F1.** Pulse design regression in 5 components — `#D4AF37` gold + `text-white/40` failing contrast in JudgeDirectory / JudgeProfileView / JudgeComparison / UserJudgeComparison / Login.js
- [ ] **F2.** RoundScoringPanel modals (forfeit + edit-after-reveal) lack focus trap, Escape handling, and focus restoration
- [x] **F3.** Verbose `console.log` debug block in FightDetailView.js:407-409 fires on every fight detail load ✅ 2026-05-23 — deleted 3 lines; kept `console.warn` for the no-judge-scores-yet ops case
- [x] **F4.** `src/App.test.js` is a stale 200-line App snapshot, not a real test — Jest picks it up via the `.test.js` glob ✅ 2026-05-23 — deleted; `npm test` now runs only `guestStorage.test.js` (23/23)
- [x] **F5.** `src/App.js copys/` + `src/dataService.JS copys/` — 220 KB of committed dead code inside `src/` ✅ 2026-05-23 — `git rm -r` both directories (13 + 6 = 19 files)
- [x] **F6.** `handleSignOut` does not clear guest sessionStorage — leaks votes/scores to next visitor on shared device ✅ 2026-05-23 — added `guestStorage.clearAll()` wiping all 5 `ufc_guest_*` keys; `handleSignOut` calls it + resets userHistory/combatDNA/comparisonData/isGuest state; 2 new tests (23/23 passing); build clean (+31 B)
- [ ] **F7.** Zero memoization across `src/` — render thrash on every state change
- [ ] **F8.** `For You` re-fetches recommendations on every vote (effect re-fires on userHistory change)

**P2 audit findings:** 15 items — `npm audit fix` (40 vulns), inert `web-vitals`, duplicate `index.css` import, three name normalizers, modal aria, expandable-row `aria-expanded`, ESPN poll on hidden tab, etc. See `99-followups.md`.

---

## Supabase Audit Backlog — 2026-05-16

Full report in `memory/audits/2026-05-16/`. Read-only audit, no fixes deployed.

**Checkpoint**
- **Goal:** verify the live Supabase project for security, schema integrity, and data quality after recent changes (Post-Event Automation, etc.)
- **Constraints:** read-only — no migrations, no grant changes, no key rotation; output a written report, fixes come after Bastian reviews
- **Progress:** audit complete; 7 report files written; 3 P0s + 4 P1s + 7 P2s catalogued with proposed (undeployed) fixes in `99-followups.md`
- **Decisions:** none yet — Bastian to triage. P0s are all stale-grant fallout from before the April migration, not new bugs.
- **NextSteps:** triage the P0s next session. Order: (1) drop `user_votes_backup`/`fight_ratings_backup`; (2) drop 4 stale `user_votes` policies; (3) drop deprecated `get_user_judging_profile(uuid)` overload. Then P1 scraper fixes.

**P0 audit findings — fix before next user-facing release**
- [x] **A1.** Drop `user_votes_backup` + `fight_ratings_backup` (anon SELECT+DELETE, contains real user UUIDs) — `01-security.md §1` ✅ 2026-05-16 via `supabase/cleanup_backup_tables.py`; pre-flight live=240/8560 vs backup=130/8500
- [x] **A2.** Drop 4 stale `user_votes` policies including `"Votes are viewable by everyone" qual=true` which OR-overrides own-only — `01-security.md §2` ✅ 2026-05-16 via patched `deploy_rls_policies.py`; verified pg_policies returns only the 4 `_own` policies
- [x] **A3.** Drop deprecated `get_user_judging_profile(p_user_id uuid)` — SECURITY DEFINER, granted to anon, reads `user_round_scores` for any UUID — `01-security.md §3` ✅ 2026-05-16 via patched `deploy_judging_profile.py`; pg_proc verified no-arg overload only

**Phase A — Supabase P0 security batch — Checkpoint**
- **Goal:** Close the 3 P0 leaks identified in the 2026-05-16 Supabase audit (anon-readable backup tables, stale permissive RLS on user_votes, deprecated SECURITY DEFINER overload).
- **Constraints:** Destructive ops (DROP TABLE / DROP POLICY / DROP FUNCTION) — each requires Bastian's go-ahead and a pre-flight check. Tracking lives in `memory/audits/REMEDIATION-PLAN.md`.
- **Progress:** Phase A complete. S-P0-1 dropped both backup tables (pre-flight live=240/8560 vs backup=130/8500). S-P0-2 stripped 4 legacy `user_votes` policies via patched `deploy_rls_policies.py` (pg_policies now shows only the 4 `_own`). S-P0-3 dropped the deprecated `get_user_judging_profile(uuid)` overload via patched `deploy_judging_profile.py` (pg_proc shows no-arg overload only).
- **Decisions:** Established a consistent pattern across all 3 fixes — bake the destructive DROP into the existing deploy script (with `IF EXISTS`) rather than a one-off script. Future redeploys are self-healing: anyone re-running these scripts on a fresh environment will not reintroduce the deprecated objects.
- **NextSteps:** Phase B — Supabase P1 data fixes. Start with S-P1-4 (backfill `fights.winner` for ids 8281, 8269, 8761 after verifying each against `fmd.method_details`). Then S-P1-6 (fight 8754 alias), S-P1-5 (rfs.fight_url scraper fix + 270-row backfill), S-P1-7 (user_votes FK CASCADE).

**Phase B — S-P1-4 resolved (2026-05-23) — Checkpoint**
- **Goal:** Close S-P1-4 (3 NULL-winner decision fights flagged by the 2026-05-16 audit).
- **Constraints:** Verify each fight against ufcstats before writing winners; data-correctness fixes only — no schema changes.
- **Progress:** Audit premise was wrong. Bastian's ufcstats screenshots confirmed all 3 fights (8281, 8269, 8761) are genuine draws — both fighters have "D" status. `fights.winner = NULL` is correct. **Real fixes done:** (b) `supabase/fix_fmd_result_draws.py` set `fmd.result = 'draw'` for 8269 + 8281 (8761 already had it); (c) `ScorecardComparison.js` + `FightDetailView.js` now render "Draw — {method}" when winner NULL on a decision; (e) `master file for data update.py` got `rescrape_null_winner_decisions()` called from `sync_meta` after the insert loop — re-scrapes NULL-winner decisions and updates only when the parse returns a winner. Frontend build clean (+150B JS, +11B CSS), 23/23 tests pass.
- **Decisions:** Avoided the trap of "blindly trusting the audit" — re-verified against the source. The audit's `correct_picks` impact concern is moot because draws shouldn't count toward fight accuracy anyway.
- **NextSteps:** Two new follow-ups (S-P1-16 method_details parser drops loser score; S-P1-17 judge_scores Miranda fighter inversion on fight 8761) added to REMEDIATION-PLAN.md Phase K. Resume Phase B with S-P1-5 (rfs.fight_url) next.

**Phase B — S-P1-5 resolved (2026-05-24) — Checkpoint**
- **Goal:** Close S-P1-5 (270 rfs rows with NULL fight_url + scraper not populating the column on new inserts).
- **Constraints:** No HTTP request increase — value must be sourceable from data already in flight. Backfill must be reversible.
- **Progress:** Phase 4 upsert in `master file for data update.py` now stamps `fight_url` from `task['fight_url']` (already returned by the `fight_scraping_status` view) onto every merged row before upsert. `supabase/backfill_rfs_fight_url.py` cleared 334 historical rows across 6 events (audit's 270 + a 6th event that landed in the interim). Pre-flight sanity check confirmed every NULL row mapped to a fights row under bidirectional bout matching (Convention #9). Post-state: 0 NULL fight_url rows in rfs.
- **Decisions:** Bake the fix into the upsert site, not a post-insert UPDATE — the value was already in the task dict, so it's a zero-cost stamp. Backfill script aborts if any (event, bout) combo can't be matched, so we never end up half-migrated.
- **NextSteps:** Phase C dependencies are now unblocked — S-P2-11 (refactor `fight_dna_metrics` view to join via `fight_url`) and S-P2-13 (add `idx_round_fight_stats_fight_url`) can proceed when ready. Resume Phase B with S-P1-6 (fight 8754 alias) or S-P1-7 (user_votes CASCADE).

**Phase B — S-P1-7 resolved (2026-05-24) — Checkpoint**
- **Goal:** Close S-P1-7 — switch `user_votes.fight_id` FK from `NO ACTION` to `ON DELETE CASCADE` so all 4 user-data tables share one delete behavior.
- **Constraints:** Idempotent script; pre-flight aborts if any orphans exist (re-adding the FK would fail); single-transaction DROP/ADD so we never leave the column unconstrained.
- **Progress:** `supabase/migrate_user_votes_cascade.py` deployed. Pre-flight: 240 rows, 0 orphans, current = NO ACTION. Post-state verified via `pg_constraint`: `confdeltype = 'c'`. Sibling parity now holds across `user_round_scores` / `user_fight_scorecard_state` / `fight_ratings` / `user_votes`. `context/schema.md` updated to note `ON DELETE CASCADE` on all four `fight_id` FKs.
- **Decisions:** Scope held to `fight_id` only — the audit didn't flag `user_votes.user_id` (also NO ACTION on `auth.users`), so leaving it as a future call. No data written or removed; this is a constraint swap, not a backfill.
- **NextSteps:** Phase B has one P1 left: S-P1-6 (fight 8754 Pitbull/Freire alias — 6 duplicate rfs rows + bout-string rewrite on `fights` + `fmd`). After that, Phase C unblocks (view refactor, indexes, search_path hardening).

**Phase B — S-P1-6 resolved (2026-05-24) — Checkpoint**
- **Goal:** Close S-P1-6 — resolve fight 8754 (UFC 327 Pico vs Pitbull) Patricio Pitbull/Patricio Freire alias mismatch. Two name variants in the DB: `fights.bout` said "Freire", `fmd.bout` said "Pitbull", `round_fight_stats` had 12 rows (6 per bout variant, both sets identical). Per-fighter analytics that GROUP BY `fighter_name` double-counted this fight's strikes.
- **Constraints:** Read-only pre-flight to verify audit premise before any DELETE/UPDATE; single-transaction UPDATE-then-DELETE so the `fight_dna_metrics` view never briefly returns no rows; idempotent (re-running after success is a no-op).
- **Progress:** `supabase/fix_fight_8754_alias.py` deployed. Pre-flight confirmed: `fights.bout='Freire...'`, `fmd.bout='Pitbull...'` (already canonical), 6 alias rfs rows + 6 canonical rfs rows, 0 user data attached (no votes/scores/state/ratings). Single-tx swap landed: `fights.bout` updated to "Patricio Pitbull vs Aaron Pico"; the 6 alias rfs rows deleted. Post-verify: bout-reversal census "neither" count = 0 (was 1), `fight_dna_metrics` for fight 8754 unchanged (216 head strikes, 15 min duration — same as before, picked up from the surviving Pitbull set).
- **Decisions:** Canonical = "Patricio Pitbull" (matches `fmd.bout`, both rfs sets' `fighter_name`, current ufcstats page). Held scope to fight 8754 only — the two other Patricio Freire fights (UFC 314 Yair Rodriguez vs Patricio Freire, UFC 318 Patricio Freire vs Dan Ige) use "Freire" consistently across `fights`/`fmd`/`rfs.fighter_name` and were never in the "neither" census, so leaving them. `judge_scores.bout="Aaron Pico vs Patricio Freire"` left as-is — joins via date, not bout. **Phase B complete** (all 4 P1 Supabase items resolved).
- **NextSteps:** Phase C now fully unblocked. Recommended order: S-P2-11 (`fight_dna_metrics` view refactor to join via `fight_url` — removes the (event_name, bout) join entirely and makes this whole class of alias-duplicate bug impossible at the view layer), then S-P2-13 (`idx_round_fight_stats_fight_url` + `idx_user_votes_fight_id`), then S-P2-8 (search_path hardening on 7 SECURITY DEFINER fns) or S-P2-9 (revoke anon EXECUTE).

**Phase C — S-P2-11 + S-P1-18 resolved (2026-05-24) — Checkpoint**
- **Goal:** Close S-P2-11 (refactor `fight_dna_metrics` to join `round_fight_stats` via `fight_url` instead of `(event_name, bout)`, removing Convention #9 risk at the view layer).
- **Constraints:** Refactor must be value-stable for the view's consumers (`ufc_baselines`, all `dataService.js` reads). Per-fight DNA metrics + league baselines must match pre- and post-deploy. Pre-flight must confirm `rfs.fight_url` is canonical before any view change.
- **Progress:** Pre-flight uncovered a separate **pre-existing data bug** that blocked the refactor: 1237 `rfs.fight_url` rows across 220 fighter-pairs were misstamped because the April 2026 FK migration backfilled `rfs.fight_url` using only bout-text matching (no `event_name` filter). For rematches and recurring fighter pairs, Postgres picked the wrong `fmd` row and stamped its URL. The live view masked this because it joined on `(event_name, bout)` text, but a naïve switch to `fight_url` would have lost stats for 215 fights. Surfaced to Bastian with three options; chose the two-step deploy. **(1)** `supabase/fix_rfs_fight_url_misstamps.py` (new — S-P1-18): re-stamped 1237 rows via event-aware bidirectional bout match, single-tx UPDATE. Pre-flight aborts on ambiguity; Ultimate Japan no-contest case (only ambiguous row) is excluded via `NOT EXISTS` guard. Post-verify: 0 remaining misstamps; `fight_dna_metrics` values unchanged for all 219 affected fights (confirms dormant data). **(2)** `supabase/deploy_fight_dna_metrics.py` (new — S-P2-11): CREATE OR REPLACE VIEW with rfs aggregated by `fight_url`. Pre-flight requires 0 NULL `fight_url` + 0 cross-event misstamps. Post-verify: 8712 rows (unchanged), 11 sampled fights identical, `ufc_baselines` identical to 6 decimals, full-sweep parity 1 known-good divergence (fight 3436 = Ultimate Japan overturned no-contest; old view double-counted the rematch's stats, new view correctly attributes 0). DDL keeps column list + types so `ufc_baselines` and frontend queries need no migration.
- **Decisions:** (a) Two-step deploy in one PR rather than deferring S-P2-11 — fixing the data bug without the refactor leaves the latent issue and another deploy on the calendar; refactoring without the fix is a regression. (b) Whitelisted fight 3436 in the deploy script's parity check (`EXPECTED_DIVERGENCES = {3436}`) so re-runs don't false-fail. The divergence is a fix, not regression — view now correctly attributes the same-card rematch's stats to one fights row instead of both. (c) Added S-P1-18 to REMEDIATION-PLAN.md retroactively under Phase B to document the discovery + resolution.
- **NextSteps:** Phase C continues. Recommended next: S-P2-13 (`idx_round_fight_stats_fight_url` + `idx_user_votes_fight_id` — now genuinely useful since the view joins on `fight_url`). Then S-P2-8 (search_path hardening on 7 SECURITY DEFINER fns) or S-P2-9 (revoke anon EXECUTE on user-scoped RPCs).

**Phase C — S-P2-13 resolved (2026-05-31) — Checkpoint**
- **Goal:** Close S-P2-13 — add the two indexes the prior Phase B/C work made useful: `idx_round_fight_stats_fight_url` (S-P2-11 view now aggregates rfs by `fight_url`) + `idx_user_votes_fight_id` (`update_fight_ratings` trigger aggregates votes per fight).
- **Constraints:** Non-destructive only (`CREATE INDEX IF NOT EXISTS`); changes belong in the version-controlled `supabase/deploy_indexes.py`, not a one-off; deploy must be self-verifying.
- **Progress:** Added both indexes to `INDEXES_SQL` in `supabase/deploy_indexes.py` with intent comments. Added an `EXPECTED_INDEXES` list + `VERIFY_SQL` and a post-deploy check that queries `pg_indexes` and exits non-zero if any of the 8 expected indexes is missing. Ran the script: create returned 201, post-verify confirmed all 8 present (including the 2 new ones). No pre-flight required — `IF NOT EXISTS` is idempotent and these are additive.
- **Decisions:** (a) Deferred this behind S-P2-11 by design — an index for a join nothing uses is pure write-amplification; the REMEDIATION-PLAN encoded the #5→#11→#13 dependency chain. (b) Added self-verification to the script because the Management API returns 201 for a no-op `IF NOT EXISTS` exactly as for a real create — a 201 alone proves nothing. `context/schema.md` does not track indexes (none of the 6 prior ones are there either), so no context-file sync; flagged the "schema.md has no index inventory" gap to Bastian rather than adding one unilaterally.
- **NextSteps:** Phase C continues — S-P2-8 (search_path hardening on 7 SECURITY DEFINER fns) then S-P2-9 (revoke anon EXECUTE on 4 user-scoped RPCs). Both require touching the relevant `deploy_*.py` scripts so the change survives redeploys.

**Phase C — S-P2-8 resolved (2026-05-31) — Checkpoint**
- **Goal:** Close S-P2-8 — lock `SET search_path = public, pg_temp` on all 7 `SECURITY DEFINER` functions in `public` so the hardening survives redeploys (prevents function hijacking via attacker objects in a mutable search path).
- **Constraints:** Hardening must be baked into each version-controlled deploy script (not `ALTER`'d ad hoc) since `CREATE OR REPLACE` resets `proconfig`; no behavioral change to any function; verify against live `pg_proc` after.
- **Progress:** Added the `SET search_path` clause between `SECURITY DEFINER` and `AS $$` in the 6 scripted fns (`deploy_leaderboard`, `deploy_leaderboard_detail`, `deploy_judging_profile`, `deploy_scoring_insights`, `deploy_user_judge_comparison`, `deploy_triggers`) and redeployed each. Discovered the 7th — `get_community_scorecard` — had **no version-controlled deploy script** (created manually); reconstructed `supabase/deploy_community_scorecard.py` from `pg_get_functiondef` (exact body, zero transcription risk) with the hardening baked in. Verified: `pg_proc` shows exactly 7 SECURITY DEFINER fns in public, all with `proconfig=['search_path=public, pg_temp']` — nothing missed (the deprecated uuid overload was already dropped in S-P0-3; get_judge_* fns are SECURITY INVOKER). Smoke-tested get_leaderboard (2 rows) + get_community_scorecard (sensible per-round averages) — identical output, no regression.
- **Decisions:** (a) Reconstructed the orphan's deploy script rather than `ALTER`-ing in place — an un-version-controlled DEFINER fn is its own gap; fetching via `pg_get_functiondef` makes the rebuild exact. (b) Kept `get_community_scorecard`'s anon grant — its output is aggregate-only (per-round averages + counts, no user_id), so it's intentionally public and explicitly NOT in the S-P2-9 anon-revoke set. (c) `context/rpc-functions.md` updated with a header security note (incl. the "CREATE OR REPLACE resets proconfig" warning), 4 newly-registered deploy-script refs, and the community-scorecard annotation.
- **NextSteps:** Phase C continues — **S-P2-9** (revoke anon/PUBLIC EXECUTE on the 4 user-scoped RPCs: `get_user_judging_profile()`, `get_user_judge_comparison(text)`, `get_scoring_insights()`, `get_liked_fight_stats()` — all return empty for anon today but the grant surface is wider than docs claim). Then S-P2-10 (drop redundant fight_ratings SELECT policy), S-P2-12 (fmd→fights FK CASCADE), S-P2-14 (revoke EXECUTE on update_fight_ratings from PUBLIC/anon/authenticated).

**Phase C — S-P2-9 resolved (2026-05-31) — Checkpoint**
- **Goal:** Close S-P2-9 — revoke `anon` + `PUBLIC` EXECUTE on the 4 user-scoped RPCs so the grant surface matches the docs (all key on `auth.uid()`; today they return empty for anon, but the wide grant is a latent risk if a NULL-as-match-all bug ever lands).
- **Constraints:** Must keep `authenticated` access intact (verify each fn has it before revoking); bake REVOKE into the version-controlled deploy scripts after the GRANT; confirm no guest frontend path breaks.
- **Progress:** Pre-flight confirmed all 4 had `anon, authenticated, PUBLIC, postgres, service_role` EXECUTE — so revoking anon/PUBLIC is safe (authenticated retained). 3 live fns: added `REVOKE EXECUTE ... FROM anon, PUBLIC` after `GRANT ... TO authenticated` in `deploy_judging_profile`/`deploy_user_judge_comparison`/`deploy_scoring_insights` (judging_profile had no explicit GRANT — added one) + redeployed. 4th fn `get_liked_fight_stats`: reachability triad (grep `src/` + `pg_proc.prosrc` + `information_schema.views`) returned **zero references** → dead; also orphan (no deploy script) + Convention #9 `(event_name, bout)` join → applied REVOKE ad-hoc and filed S-P2-19 to DROP it. Frontend: `getUserJudgeComparison` was the one dataService wrapper missing the `if (!user) return null` guard its 2 siblings have — added it so guests don't fire a doomed anon call (anon now errors instead of returning empty). `npm run build` clean (+7 B). Post-verify: all 4 fns grant EXECUTE to `authenticated, postgres, service_role` only.
- **Decisions:** (a) Didn't reconstruct a deploy script for `get_liked_fight_stats` — version-controlling dead, buggy code just to host a revoke blesses the bug; ad-hoc REVOKE + DROP follow-up is cleaner. (b) Treated the backend revoke and the frontend guard as one change (a tightened grant turns an unguarded guest call from empty→error; the call sites must guard). (c) Kept `get_community_scorecard` anon-accessible (aggregate-only) — correctly excluded from this set.
- **NextSteps:** Phase C remaining P2s — S-P2-10 (drop redundant `fight_ratings` "Public Read Ratings" SELECT policy, keep "Enable read access for all users"), S-P2-12 (add `fight_meta_details.fight_url → fights.fight_url ON DELETE CASCADE` FK), S-P2-14 (revoke EXECUTE on `update_fight_ratings()` from PUBLIC/anon/authenticated — trigger machinery doesn't need it). Plus new S-P2-19 (DROP dead `get_liked_fight_stats` — destructive, needs approval).

**P1 audit findings**
- [x] **A4.** ~~Backfill 3 NULL-winner decision fights (ids 8281, 8269, 8761)~~ — **RESOLVED 2026-05-23**: audit premise wrong, all 3 are genuine draws (both fighters "D" on ufcstats). Frontend draw rendering added, Phase 3 re-scrape guard added, `fmd.result` cleaned up. Two new follow-ups split out (S-P1-16 method_details parser, S-P1-17 judge_scores Miranda inversion). See `04-data-quality.md §2`.
- [x] **A5.** ~~Populate `round_fight_stats.fight_url` in Phase 4 scraper + backfill 270 NULL rows~~ — **RESOLVED 2026-05-24**: Phase 4 upsert now stamps `fight_url` from the `fight_scraping_status` task dict; `supabase/backfill_rfs_fight_url.py` cleared 334 historical rows (270 from audit + 64 from a 6th event that landed in the interim). Pre-flight verified every NULL row mapped to a fights row. See `02-schema.md §3`.
- [x] **A6.** ~~Resolve fight 8754 duplicate rfs (Pitbull/Freire alias)~~ — **RESOLVED 2026-05-24** via `supabase/fix_fight_8754_alias.py`. Single-tx UPDATE `fights.bout` to canonical "Patricio Pitbull vs Aaron Pico" + DELETE the 6 alias rfs rows. Bout-reversal "neither" census now 0; view stats unchanged. **Phase B complete.** See `04-data-quality.md §4`.
- [x] **A7.** ~~Switch `user_votes.fight_id` FK to ON DELETE CASCADE for consistency~~ — **RESOLVED 2026-05-24** via `supabase/migrate_user_votes_cascade.py`. Sibling parity now holds across all 4 user-data tables on `fight_id`. See `02-schema.md §1`.
- [x] **S-P1-18.** ~~Re-stamp 1237 misstamped `rfs.fight_url` rows~~ — **RESOLVED 2026-05-24** via `supabase/fix_rfs_fight_url_misstamps.py`. Pre-existing bug from April's `migrate_round_stats_fk.py` (text-only bout match, no event_name filter, picked wrong fmd row for rematches). Discovered during S-P2-11 pre-flight. Single-tx UPDATE with event-aware bidirectional bout match; 0 remaining misstamps; `fight_dna_metrics` values unchanged (proves dormant data). Ultimate Japan no-contest excluded via `NOT EXISTS` guard.

**P2 audit findings:** 7 items — `search_path` lock on SECURITY DEFINER fns, anon-grant drift, view refactor to `fight_url`, indexes. See `99-followups.md`.

- [x] **S-P2-11.** ~~Refactor `fight_dna_metrics` view to join via `fight_url`~~ — **RESOLVED 2026-05-24** via `supabase/deploy_fight_dna_metrics.py`. CREATE OR REPLACE VIEW with rfs aggregated by `fight_url`. Pre-flight enforces 0 NULL fight_url + 0 cross-event misstamps. Row count + `ufc_baselines` + 11 sampled fight values all identical pre/post. 1 known-good divergence (fight 3436 Ultimate Japan no-contest — old view double-counted rematch stats, new view correctly attributes 0; whitelisted in deploy script).
- [x] **S-P2-13.** ~~Add `idx_round_fight_stats_fight_url` + `idx_user_votes_fight_id`~~ — **RESOLVED 2026-05-31** via `supabase/deploy_indexes.py`. Both `CREATE INDEX IF NOT EXISTS` (idempotent, non-destructive). First serves the S-P2-11 view's per-`fight_url` GROUP BY; second serves the `update_fight_ratings` trigger. Script now post-verifies the full 8-index expected set against `pg_indexes` and exits non-zero on any miss. Deploy ran clean — all 8 indexes confirmed present.
- [x] **S-P2-8.** ~~Lock `search_path` on all 7 SECURITY DEFINER functions~~ — **RESOLVED 2026-05-31**. Baked `SET search_path = public, pg_temp` into the 6 existing deploy scripts + redeployed; reconstructed orphan `supabase/deploy_community_scorecard.py` (the 7th fn had no version-controlled script) from `pg_get_functiondef`. Verified via `pg_proc`: exactly 7 SECURITY DEFINER fns, all `proconfig=['search_path=public, pg_temp']`. Smoke-tested get_leaderboard + get_community_scorecard — no regression. `context/rpc-functions.md` updated.
- [x] **S-P2-9.** ~~Revoke anon EXECUTE on 4 user-scoped RPCs~~ — **RESOLVED 2026-05-31**. Baked `REVOKE ... FROM anon, PUBLIC` (after `GRANT ... TO authenticated`) into the 3 live fns' deploy scripts (`deploy_judging_profile`, `deploy_user_judge_comparison`, `deploy_scoring_insights`) + redeployed. 4th fn `get_liked_fight_stats` is dead + orphan + buggy → REVOKE applied ad-hoc, flagged for DROP as **S-P2-19**. Added `if (!user) return null` guard to `getUserJudgeComparison` in `dataService.js` (siblings already had it). Verified: all 4 now `authenticated, postgres, service_role` only. Build clean (+7 B).

---

**Live-Event Display Fixes — 2026-05-30 — Checkpoint**
- **Goal:** Two reported bugs on UFC Fight Night: Song vs Figueiredo (live event, concluded ~13:44 UTC): (1) event stuck showing "LIVE" all day; (2) three fights stuck showing "Upcoming."
- **Constraints:** Verify the "cancelled" premise before asserting (per [[verify-audit-premise-before-fix]]); non-destructive frontend display fix + DB cleanup gated on approval.
- **Progress:** Root causes (verified vs ESPN): (1) `isLiveEvent()` was purely time-based — no "event over" signal. (2) The 3 "upcoming" fights were NOT cancelled — they were **late opponent swaps** (Salikhov→Harris, Aguilar→Gurule, Taveras→Vera). ESPN re-IDed those competitions; poller couldn't match (stale `espn_competition_id` + `boutMatchesComp` needs both fighters). **Fixes shipped:** (a) `supabase/migrate_event_ended_at.py` — added `ufc_events.ended_at`, backfilled 11 events from main-event `fight_ended_at`. (b) `poll-live-fights/index.ts` — stamps `ended_at` when main event (lowest `card_position`) finalizes; **deployed + smoke-tested + cron verified active**. (c) `App.js` — `isLiveEvent` returns false on `ended_at`; "Upcoming" badge gated on `!ended_at`; fights view hides never-started bouts once event concluded. Build clean (+66 B). (d) Fixed Windows `npx` resolution bug in `deploy_poll_live_fights.py` (shutil.which). context/schema.md + live-events.md updated.
- **Decisions:** Keyed "event over" off the main event, not "all fights ended" — scratched/swapped bouts never reach FINAL so an all-ended check never trips. Frontend hides phantom rows immediately (non-destructive) so the display is correct regardless of DB-cleanup timing.
- **Hardening (full future-proofing, 2026-05-30):** (a) Frontend time fallback — `isLiveEvent`/`eventConcluded` also clear at `start_time + 8h` (`EVENT_MAX_LIVE_HOURS`) so a never-stamped `ended_at` can't keep an event LIVE. (b) `stamp_event_ended_at()` added to the master scrape (all 3 modes) — durable backstop that sets `ended_at` = latest `fight_ended_at`. (c) **Swap-aware poller** — `poll-live-fights` now resolves opponent swaps: an unclaimed ESPN comp sharing exactly one fighter (fighter unique per event) → re-link comp id + rewrite bout. Deployed.
- **RESULT — this event fully self-healed:** within one cron cycle the swap-aware poller resolved all 3 swapped rows in place (8835→Matthews/Harris, 8840→Tsuruya/Gurule, 8842→Vera/Zhu), correct bouts, comp ids re-linked, all FINAL, **no duplicates, no deletion needed**. Card now: 13 fights, 13 ended, 0 never-started. `cleanup_song_figueiredo_swaps.py` is now moot for this event (kept as a fallback tool; its pre-flight A aborts gracefully since the rows are no longer never-started). winner/method/round-stats still fill in when ufcstats posts (post-event Action runs Phases 2/3/4 every 2h — the scrapers.md claim that it skips them was STALE and is now corrected).
- **NextSteps:** Live-event work complete. Resume Phase C — S-P2-13 indexes, then S-P2-8 search_path hardening / S-P2-9 anon EXECUTE revokes.

---

**Live-Event Display Regression #2 — mid-event `ended_at` stamp — 2026-06-09 — Checkpoint**
- **Goal:** Bastian reported that during UFC FN: Muhammad vs Bonfim (2026-06-06) the event card only showed fights that had already happened — no upcoming fights, no live treatment.
- **Constraints:** Verify against the live DB before blaming the frontend; scraper-only code fix; commit gated on approval.
- **Progress:** Root cause confirmed in DB: `ufc_events.ended_at = 21:18 UTC` = the FIRST prelim's `fight_ended_at` (main event ended 02:58 next day). The 2026-05-30 backstop `stamp_event_ended_at()` stamped `ended_at = max(fight_ended_at)` whenever ≥1 fight had ended — and `--live` mode calls it every cycle, so it fired right after prelim #1. With `ended_at` set mid-event: `isLiveEvent` → false (LIVE badge + client polling gone) and `eventConcluded` → true (App.js filter hides all never-started fights). The frontend logic itself is correct. **Fix:** main-event gate added to `stamp_event_ended_at()` — only stamps once the main-event row (lowest `card_position`, fallback lowest `id`, same rule as `poll-live-fights`) has `fight_ended_at`. Compile-checked + simulated against Saturday's real data: mid-event state (21:20) → no stamp; post-event → stamps 02:58. `context/scrapers.md` + `memory/LESSONS.md` updated.
- **Decisions:** No DB cleanup needed — the event is genuinely over now, so `ended_at` being set is correct (its 21:18 value is cosmetically early but only consumed as a boolean; left as-is). Poller untouched — it always had the main-event gate.
- **NextSteps:** Commit the fix (scraper-only — no Vercel deploy impact). Will self-verify live at the next event (UFC Freedom 250, 2026-06-14). Then resume Phase C (S-P2-10/12/14, S-P2-19).

---

**Data Pipeline Outage — GitHub Actions auto-disabled — 2026-09-05 — Checkpoint**
- **Goal:** Bastian asked why the last event in the DB was 2026-08-08 when several events had happened since. Diagnose and fix.
- **Constraints:** Verify the root cause before touching the scrapers (they were the obvious suspect and were innocent); snapshot before any run that can delete; verify any auto-delete against ufcstats before accepting it.
- **Progress:** Root cause = **both scraper workflows in GitHub state `disabled_inactivity`**. GitHub disables scheduled workflows after 60 days without repo activity; last commit 2026-06-09 → disabled 2026-08-09 (+60d exactly), mid-way through the Gamrot vs Salkilld card. Scrapers themselves were fine — the ufcstats PoW solver still clears the challenge first try. **Recovered:** full pipeline run backfilled 4 missing events (UFC 330 Makhachev vs Machado Garry 8/15, Hernandez vs Rodrigues 8/22, Nurmagomedov vs Song 8/29, Hooker vs Parnasse 9/5) + Noche UFC 9/12 as upcoming — 5 new events, 60 new fights, 51 meta, 224 round rows, judge scorecards for all. Repaired the Gamrot card (4 fights stuck `upcoming` → completed; meta 8→12, rounds 34→50). A `--live` run then picked up tonight's in-flight card and auto-deleted stale row 8950 (Sutherland vs Da Silva Lopes) — **verified against ufcstats before accepting**: that card lists 12 bouts, Sutherland's real opponent was Jose Montanha, so it was a genuine pre-event opponent swap and the delete was correct. Every past event now reads fights == completed == winners == meta. **Code fixes:** `.github/workflows/keepalive.yml` (monthly empty `[skip ci]` commit, resets the 60-day timer) + Phase 5 widened to backfill `start_time` on past events up to `PHASE5_BACKFILL_DAYS`=45 back when it is still NULL.
- **Decisions:** (a) Fixed Phase 5's future-only window rather than one-off patching the 4 events — a NULL `start_time` is self-perpetuating, since `is_live_window()`/`is_post_event_window()` both fail safe on NULL and would keep those events invisible to automation forever. (b) Corrected my own mid-session claim that NULL `start_time` left voting open on past fights — `isVotingLocked` means "voting opens at event start," so a past event is unlocked either way. No voting bug existed; the real consequence was automation invisibility. (c) Did not build a data-staleness alert — offered to Bastian instead, since the keepalive addresses the actual root cause and a monitor is a separate class of defence.
- **Follow-ups shipped same session (both approved):** (1) `supabase/check_data_freshness.py` + `.github/workflows/data-freshness-check.yml` — weekly Monday check that fails red when the newest scraped event is >14d old or a recent card is only partly scraped; verified it exits 1 with a diagnostic runbook when forced to trip (a check never seen to fail is worthless). (2) `_strip_suffix()` in `_names_match` — drops trailing `jr/sr/ii/iii/iv`; fixed the live "Sean King III" (ufcstats) vs "Sean King" (ESPN) miss, taking Noche UFC from 12/13 to **13/13 fights linked to ESPN**. 18/18 name assertions pass.
- **Verified after Bastian re-enabled:** both workflows `state: active`; `poll-live-fights` pg_cron never broke (active, every minute, succeeding).
- **Known residual (not fixable retroactively):** tonight's Hooker vs Parnasse fights all have `espn_competition_id = NULL` — Phase 5 step 4b only links comp ids to `status='upcoming'` fights, and the month-long outage meant every fight was inserted straight to `completed`. So no per-fight live status for that one card; the LIVE badge still works off `start_time` + the 8h safety net. Self-corrects at Noche UFC (9/12), which is fully linked.
- **NextSteps:** Resume Phase C — S-P2-10, S-P2-12, S-P2-14, then S-P2-19. Also overdue: `/memory-refresh` (`Last refreshed: 2026-05-16`). Candidate for `~/bastian-global-brain/LESSONS.md`: the GitHub 60-day scheduled-workflow disable is a universal fact, not project-specific.

---

**ufcstats Anti-Bot Challenge — Scraper Fix — 2026-05-31 — Checkpoint**
- **Goal:** Diagnose "why is no event marked upcoming?" → traced to ufcstats serving a SHA-256 JS proof-of-work challenge that broke ALL ufcstats scraping (Phases 0/1/2/3/4) and crash-aborted the whole pipeline on Phase 0. Restore upcoming-event + completed-results scraping.
- **Constraints:** Confirm the block hits the real scraper env (not just this sandbox) before fixing; prefer a lightweight no-new-dependency fix over a headless browser; verify end-to-end before declaring done; opponent-swap cleanup is destructive → defer to approval.
- **Progress:** Root cause confirmed — DB clean break (every event ≤2026-05-16 complete; 2026-05-30 Song vs Figueiredo had 0 winners / 0 round-stats despite ESPN-poller `ended_at`), and `master --post-event` reproduced the Phase 0 `AttributeError` crash on the challenge page. Ruled out header/UA tweaks + `cloudscraper` (origin is nginx, not Cloudflare). PoC proved a Python PoW solver clears it (cookie `_fmc`, ~7-day TTL). **Shipped in `master file for data update.py`:** `fetch_ufcstats()` helper (parse nonce+difficulty → solve `sha256(f"{nonce}:{n}")[:D]=="0"*D` → POST `/__c` → cache cookie on a shared Session) + routed all 6 ufcstats `requests.get` calls through it + None-guards on both `find('table', class_='b-statistics__table-events')` sites (Phase 0/1) so a future block degrades to skip+warn. Re-ran `--post-event`: full pipeline completed (1 new event, 13 fights, 12 winners, 44 round rows, 3 scorecards). **Verified in DB:** Song vs Figueiredo now 13 completed / 12 winners / 44 rfs; **UFC Fight Night: Muhammad vs Bonfim (2026-06-06)** present as upcoming with start_time + 12 ESPN comp ids → the app will show "Upcoming" again. `context/scrapers.md` + `memory/LESSONS.md` updated.
- **Decisions:** In-process PoW solver over Playwright — no new deps, CI-friendly, instant at difficulty 2; the None-guards are the durable safety net for a future challenge-structure change. `scrape_mmadecisions.py` (Apache, not challenged) and `poll-live-fights` (ESPN) verified unaffected, left untouched.
- **NextSteps:** (1) ~~Opponent-swap duplicate~~ — **RESOLVED 2026-05-31** via `supabase/fix_ding_meng_souza_dup.py`. Verification corrected the premise: it was a **cross-source name variant, not a replaced opponent** — ESPN comp 401871900 is FINAL as "Ding Meng vs Jose Henrique" while ufcstats names him "Jose Souza" (same fighter). Both rows had 0 user data → lossless merge: ported ESPN comp_id/card_position/scheduled_rounds/timestamps from orphan 8838 onto canonical completed row 8856, deleted 8838 (single-tx UPDATE+DELETE). Event now 13 fights. Note: id 8836 Alex Perez vs Sumudaerji "Could Not Continue" / `winner=NULL` is CORRECT (genuine no-result), no fix. (2) Scraper fix **committed + pushed** (c98e9d5). Merge script `fix_ding_meng_souza_dup.py` awaiting commit. (3) Resume Phase C.

---

Completed phases archived in `context/completed-phases.md`. Active and upcoming phases below.

Status markers: `[ ]` not started · `[~]` in progress · `[x]` complete · `[!]` blocked

---

## Completed

- **Phase 1** — Codebase Review & Hardening ✅ _(deferred: CombatScatterPlot mobile, fetchYears optimisation)_
- **Phase 2** — Data Cleanup ✅
- **Phase 3** — Predictive Scoring Feature (ML model) ✅
- **Phase 4.5** — Weight Class Normalization ✅
- **Phase 7** — Guest Mode ✅
- **Spoiler Protection** — Per-user default in `profiles` table; per-fight toggle in fight detail; auto-reveal on existing/completed scores ✅

---

## Phase 4: Judge Profile Pages

One page per judge. Min threshold: 50+ rounds judged. Data: `judge_scores` joined with `round_fight_stats` and `fight_meta_details`.

**Cross-source join strategy:** Use pair-matching — extract unique fighter pairs per event from `judge_scores`, score each pair against the target fight's fighters as a unit (`max(sim(a,f1)+sim(b,f2), sim(a,f2)+sim(b,f1))`). More robust than per-name matching; avoids cross-fight collisions.

- [x] **4a. Style Preference** — striking/grappling/aggressor/KD bias in `get_judge_profile()` RPC + UI
- [x] **4b. Consensus & Controversy** — agreement breakdown + controversial fights in profile RPC + UI
- [x] **4c. 10-8 Round Tendency** — 10-8 rate overall + by division in profile RPC + UI
- [x] **4d. Weight Class Breakdown** — by_class in profile RPC + UI
- [x] **4e. Era / Trend Analysis** — by_year in profile RPC + UI
- [x] **4f. Head-to-Head Judge Comparison** — disagreement rate, overlaid style bars, by-division, top disagreement fights
- [x] **4g. Judge Leaderboard / Directory** — sortable table, click through to individual profile

---

## Phase 5: Weight Class Analytics

One analytics page per division. All computable from existing tables. Join key: `fight_meta_details.weight_class_clean`.

- [ ] **5a. Division Overview** — total fights, finish rate, avg duration, decision/KO/sub breakdown over time
- [ ] **5b. Style Trends Over Time** — avg sig strikes, takedowns, control time per round by year
- [ ] **5c. Style Fingerprint per Division** — radar chart vs UFC average
- [ ] **5d. Most Controversial Division** — highest judge outlier rate and split decisions (cross-ref Phase 4)

---

## Phase 6: User Round Scoring & Judging DNA

### 6a. DB Migration — complete ✅
### 6b. Live Event Sync — complete ✅ _(deferred: schedule master scraper to auto-run on event day)_

### 6b.2 Server-Side Live Polling — [x] complete

**Problem:** Client-side polling in `FightDetailView` only runs when a user has the fight detail page open. If no user is watching, `fight_ended_at` / `rounds_fought` never get written to the DB.

**Solution:** `poll-live-fights` Edge Function + Supabase pg_cron.

- [x] Write `supabase/functions/poll-live-fights/index.ts` — 3 guards + ESPN polling + DB writes
- [x] Deploy script: `supabase/deploy_poll_live_fights.py` — Supabase CLI + pg_cron + pg_net setup
- [x] Deployed via CLI (`npx supabase functions deploy`) + pg_cron job active (`* * * * *`)
- [x] Test: verify `rounds_fought` is written correctly after a fight ends with no browser open
### 6c. Scoring UI in FightDetailView — complete ✅

**Deferred UX improvements (to be built during 6e.2):**
- [x] "View judges without scoring" option — triggers forfeit path (`forfeited = true`)
- [x] Ineligibility warning modal — shown before forfeiting or before editing post-reveal scores. Confirmation step (cancel / proceed), not just dismissible notice

### 6d. Scorecard Reveal View — complete ✅
### 6e. Judging DNA Profile — complete ✅

### 6e.2 Judging DNA — Overhaul

**Steps 1+2 complete** (RPC overhaul + UI redesign). Current `get_user_judging_profile()` returns:
`rounds_scored`, `agreement_breakdown`, `outlier_rate`, `ten_eight_quality`, `accuracy_by_class` (with `rounds` + `avg_loser_score`).

**Step 3: RPC extension — round_fight_stats join** ✅

- [x] Add `round_fight_stats` join to RPC for each user-scored round
- [x] Compute and return `striking_vs_grappling_bias`, `aggressor_bias`, `takedown_quality_bias`, `knockdown_bias`, `bias_by_class` (merged into `accuracy_by_class`)
- [x] Redeploy via `supabase/deploy_judging_profile.py`

**Step 4: UI additions for Group B** ✅

- [x] Add "Scoring Tendencies" section to `JudgingDNACard.js`:
  - Strike vs Grapple Lean: two-tone bar (blue=strike, amber=grapple) + "By Class ▾" toggle
  - Aggressor Lean, Passive Control, KD Fighter — 3-column stat grid

**Step 6: Judging DNA additional metrics** ✅

- [x] Rename "Judge Confirmed" → "10-8 Accuracy" label
- [x] `scoring_differentials` RPC field + UI: avg sig strike / control time / ground strike margin when awarding a round
- [x] `takedown_lean` RPC field + UI: % of TD-differential rounds sided with the higher-TD fighter; bias grid expanded to 2×2
- [x] `gender_split` RPC field: per-gender accuracy, outlier rate, 10-8 rate, strike/grapple lean, aggressor bias
- [x] Men's / Women's toggle pill in card header (hidden unless user has scored women's fights); filters overview stats, 10-8 rate, strike/grapple lean, aggressor lean, and weight class breakdown

**Step 5: Scored Fights list** ✅

- [x] `getScoredFights()` in `dataService.js` — fights user has scored with f1/f2 totals attached
- [x] Collapsible section at bottom of Judging DNA view
  - Last-name vs last-name rows with event + weight class subline
  - User's total scorecard (e.g. "29–28 Poirier") using fight_meta_details for f1/f2 names
  - Green/red dot indicating correct winner pick (normN comparison vs fights.winner)
  - Click navigates to fight detail via onFightClick prop

### 6f. Leaderboard — complete ✅

- [x] `get_leaderboard()` RPC — decisions-only fight accuracy + round accuracy vs judge majority, ranked, min 3 eligible fights
- [x] `display_name` column added to `profiles` (nullable; fallback: "Scorer #XXXX")
- [x] `Leaderboard.js` — 6-col table (Dec / Fight% / Rnds / Round%), skeleton, empty state, current-user highlight
- [x] `dataService.getLeaderboard()` + wired in App.js (scores tab, accessed from Judging DNA)
- [x] Eligibility bug fix — `leaderboard_eligible` redefined to `NOT forfeited AND NOT modified_after_reveal`; historical fights no longer incorrectly set `modified_after_reveal`
- [ ] Weight class filter — deferred
- [ ] `display_name` setter in profile UI — deferred
- [x] **Row expand dropdown** — tap any row to expand inline; Fights/Rounds tab toggle; green/red dots; lazy-fetch + cache via `get_leaderboard_user_detail(p_user_id uuid)` RPC; fight rows navigate to fight detail

---

### User vs Judge Comparison — complete ✅

- [x] `get_user_judge_comparison(p_judge text)` RPC — user rounds joined to a specific judge via date ±1 day + last-name match; returns `shared_rounds`, `shared_fights`, `agreement_rate`, `by_class`, `top_disagreements`
- [x] `getUserJudgeComparison(judgeName)` in dataService.js
- [x] `UserJudgeComparison.js` — picker + comparison view (agreement rate hero, side-by-side stats, DualBar tendencies, by-division, top disagreements with fight navigation)
- [x] `JudgingDNACard.js` — "Judge Match" section shows top-3 clickable judge rows + "Compare vs any judge ›" button
- [x] App.js — `userJudgeComparison` view wired; DNA nav button stays highlighted in new view

---

---

## Phase 8: UI/UX Overhaul — Concept D (Pulse)

Redesign the entire frontend from the current gold/black Oswald theme to Concept D (Pulse). Mobile-first (90% of users on mobile/tablet).

**Design language:** Instagram Stories-style swipe navigation, full-viewport fight cards, bottom sheet details. Barlow Condensed + Inter, red/blue fighter colors, charcoal (#0e0e12).

**Reference mockups:** `mockups/concept-D-pulse/` (14 pages, 01-login through 14-profile)

- [x] **8a. Design tokens & Tailwind config** — Pulse color palette, Barlow Condensed + Inter fonts, custom radii/spacing, CSS custom properties
- [x] **8b. Layout shell** — bottom nav (4 tabs), slim top bar, story progress bar, content wrapper (430px), currentTheme rewritten to Pulse tokens
- [x] **8c. Fight card redesign** — two-column fighter layout with red/blue avatars, badge row, VS divider + weight class pill, vote buttons restyled
- [x] **8d. Fight detail view** — avatar header, green result banner, 4-tab bar (Overview/By Round/Scoring/Judges), red/blue dual stat bars, round breakdown with ML description, R1 stoppage empty state
- [x] **8e. Scoring & DNA panels** — RoundScoringPanel, ScorecardComparison, CombatDNA, JudgingDNA
  - [x] RoundScoringPanel — round selector, single-round scoring, 72px score buttons, scored summary, running total
  - [x] RoundScoringPanel — point deduction scoring (9-9, 8-8 draws); independent per-fighter score selection; 10-10 blocked
  - [x] ScorecardComparison — 5-col grid (Round/You/Judges/Model/Match), expandable judges, accuracy ring, result card
  - [x] CombatDNACard — Pulse surface cards, red accent values, pulse token classes
  - [x] CombatDNAVisual — Pulse card, stat bars + per-fight averages alongside body map
  - [x] CombatScatterPlot — removed from Combat DNA page (data kept for "Apply My Stats" filter)
  - [x] JudgingDNACard — Pulse surface cards, accuracy ring, horizontal-scroll weight class cards, judge avatars, bias tiles
  - [ ] Deferred: CombatDNAVisual landed vs attempted strike data investigation
- [x] **8f. Polish** — animations, loading states, mobile audit, accessibility
  - [x] 8f.1 Skeleton loading states — FightDetailView, RoundScoringPanel, ScorecardComparison, App.js event/fight lists
  - [x] 8f.2 Animations & transitions — stagger fight cards, tab cross-fade, button press feedback, expand/collapse
  - [x] 8f.3 Mobile audit — touch targets, scroll indicators, responsive SVG
  - [x] 8f.4 Accessibility — ARIA labels, focus management, contrast, keyboard nav

---

## Phase 9: Scoring Insights (Judging DNA Extension)

New "Scoring Insights" section in Judging DNA. Compares user's scoring against their own patterns across rounds. Tiered unlocking (15/40/80 matched rounds). Separate `get_scoring_insights()` RPC, lazy-loaded.

**Features:**
1. Round-by-Round Drift — accuracy per round number + momentum bias
2. Stat-Score Disconnect — rounds where user scored against the stat-sheet winner
3. Consistency Score — how consistently the user scores similar stat profiles
4. Stat Weighting Fingerprint — which stats best predict the user's picks (radar chart)
5. Pattern Breaks — rounds where the user went against their own fingerprint

**Steps:**
- [x] **9.1** RPC `get_scoring_insights()` — all 5 features + tier gating + deploy script
- [x] **9.2** `dataService.getScoringInsights()` + App.js wiring + lazy fetch
- [x] **9.3** `ScoringInsightsCard.js` shell + TierBadge + FingerprintRadar
- [x] **9.4** Wire ScoringInsightsCard into JudgingDNACard as collapsed section
- [x] **9.5** PatternBreakCard UI
- [x] **9.6** DisconnectCard UI
- [x] **9.7** ConsistencyGauge UI
- [x] **9.8** DriftSparkline UI
- [x] **9.9** Tier 2/3 UI controls (gender/group splits)
- [x] **9.10** Polish + context file updates

---

## Security Hardening — 2026-04-14 Audit (CONDITIONAL verdict)

Full 4-round multi-agent audit. Audit files in `memory/audits/2026-04-14/`.

### P0 — Fixed
- [x] **RLS not enabled** — user_round_scores, user_fight_scorecard_state, user_votes, profiles all had no RLS. Any authenticated user could read any other user's data. Deployed `supabase/deploy_rls_policies.py`.
- [x] **record-fight-status auth bypass** — Edge Function checked only header presence, not JWT validity. Fixed in `supabase/functions/record-fight-status/index.ts`. Deployed.
- [x] **.gitignore corruption** — line 5 garbled, build/ and .claude/settings.local.json not excluded. Rewritten.

### P1 — Backlog
- [x] Create `.env.example` documenting 4 required vars + Python 3.9 note
- [x] Create `requirements.txt` with pinned Python deps
- [x] Add `pre-push` git hook running `npm run build`
- [x] Version-control `update_fight_ratings` trigger SQL → `supabase/deploy_triggers.py`
- [x] Add FK constraint on `round_fight_stats` → `supabase/migrate_round_stats_fk.py`; backfilled 40,616 rows; patched UFC 327 Freire/Pitbull naming mismatch; FK + UNIQUE constraint on fights.fight_url deployed
- [x] ML model: load coefficients from `public/scoring_model.json` at runtime; scoring_model.json copied to public/

### P2 — Tech debt backlog
See `memory/audits/2026-04-14/decisions-and-actions.md` for full list.

**Done (2026-04-15):**
- [x] #10 Delete `CombatScatterPlot.js` (dead code)
- [x] #13 Remove `@tailwindcss/postcss` — CRA never invokes it (no postcss.config.js); build confirmed clean
- [x] #15 Move `@testing-library/*` to `devDependencies`
- [x] #17 IDOR — reviewed SQL (no raw scores); revoked `anon` grant on `get_leaderboard_user_detail`, redeployed
- [x] #18 `getLeaderboard` / `getLeaderboardUserDetail` now return safe defaults on error
- [x] #24 `deploy_scoring_insights.py` confirmed committed (e197894)

**Done (2026-04-23):**
- [x] #12 Extract `CombatDNACard` to `src/components/CombatDNACard.js`; removed 3 unused lucide imports from App.js; build confirmed clean
- [x] #16 Created `supabase/deploy_indexes.py` — 6 indexes version-controlled: `judge_scores(date)`, `judge_scores(judge)`, `fight_meta_details(fight_url)`, `fight_meta_details(weight_class_clean)`, `round_fight_stats(event_name, bout)`, `user_round_scores(user_id, fight_id)`
- [x] #11 Cross-reference comments added to both `normName()` copies
- [x] #14 First test file: `src/guestStorage.test.js` — 21 tests across all 8 exports, 21/21 passing: FightDetailView.js (canonical) ↔ poll-live-fights/index.ts (mirror)
- [x] #21 Magic number thresholds extracted to named constants: `INTENSITY_MAULER_THRESHOLD`/`INTENSITY_ACTIVE_THRESHOLD` (CombatDNACard), `TEN_EIGHT_CONFIDENCE_THRESHOLD` (FightDetailView), `TIER1_MIN_ROUNDS`/`CONSISTENCY_HIGH_THRESHOLD`/`CONSISTENCY_MID_THRESHOLD` (ScoringInsightsCard)

---

## Post-Event Automation ✅

- [x] `is_post_event_window()` guard — `start_time + 5h` to `start_time + 48h`; fails safe if `start_time` NULL
- [x] `--post-event` argparse flag — runs Phases 0/0.5/1/5/6 (not 2/3/4 — those are handled by `--live`)
- [x] `.github/workflows/post-event-scraper.yml` — `0 */2 * * *` cron, same secrets as live scraper

---

## Build Order

6e.2 Step 3 → Step 4 → Step 5 → User vs Judge ✅ → 6f (deferred) → Phase 5 → **Phase 8** ✅ → **Phase 9** ✅ → Post-Event Automation ✅
