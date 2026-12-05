"""
deploy_workflow_dispatch_crons.py — trigger the scraper workflows from Supabase pg_cron.

Run from ufc-web-app/ (first time, and again after rotating the GitHub token):
    python supabase/deploy_workflow_dispatch_crons.py
    python supabase/deploy_workflow_dispatch_crons.py --test   # also fire one live-scraper dispatch now

Why: GitHub Actions `schedule:` triggers are best-effort and get dropped under load. On
2026-12-05 (event day) the */25 live scraper ran at 03:31, 12:41 and then not at all for
6 hours mid-card; the 2-hourly post-event run fired every 6-9h. pg_cron (which already
drives poll-live-fights every minute) is reliable, so it now calls GitHub's
workflow_dispatch API on the same cadence. The workflows keep their own `schedule:` as a
backup; all three share one concurrency group so overlapping triggers queue, never race.

What this does:
  1. Upserts GITHUB_DISPATCH_TOKEN (.env) into Supabase Vault as `github_dispatch_token`.
  2. (Re)creates three pg_cron jobs that POST to
     /repos/themmadna/mmadnaplatform/actions/workflows/<file>/dispatches via pg_net.
     The token is read from vault.decrypted_secrets at run time — it is never in the
     job's command text, and no SQL function is created (nothing for PostgREST to expose).

Token: fine-grained PAT, resource owner themmadna, repo mmadnaplatform only,
Repository permission "Actions: Read and write". Expires — the date lives in
supabase/check_data_freshness.py (DISPATCH_TOKEN_EXPIRES), which fails the Monday check
when it's close. On rotation: update .env, rerun this script, update that constant.

Requirements: REACT_APP_SUPABASE_URL, SUPABASE_MANAGEMENT_KEY, GITHUB_DISPATCH_TOKEN in .env
"""

import os
import sys
import time
from pathlib import Path

import requests
from dotenv import load_dotenv

sys.stdout.reconfigure(encoding='utf-8', errors='replace')
load_dotenv(dotenv_path=Path(__file__).parent.parent / '.env')

supabase_url = os.environ.get("REACT_APP_SUPABASE_URL", "")
mgmt_key     = os.environ.get("SUPABASE_MANAGEMENT_KEY", "")
gh_token     = os.environ.get("GITHUB_DISPATCH_TOKEN", "").strip()
if not supabase_url or not mgmt_key or not gh_token:
    raise SystemExit("Missing REACT_APP_SUPABASE_URL, SUPABASE_MANAGEMENT_KEY or GITHUB_DISPATCH_TOKEN in .env")

project_ref    = supabase_url.replace("https://", "").split(".")[0]
MGMT_QUERY_URL = f"https://api.supabase.com/v1/projects/{project_ref}/database/query"
AUTH_HEADERS   = {"Authorization": f"Bearer {mgmt_key}", "Content-Type": "application/json"}

REPO        = "themmadna/mmadnaplatform"
SECRET_NAME = "github_dispatch_token"

# jobname -> (cron schedule UTC, workflow file). Same cadence as each workflow's own
# `schedule:` block; card sync is offset to odd hours :40 (see upcoming-card-sync.yml).
JOBS = {
    "dispatch-live-event-scraper": ("*/25 * * * *",    "live-event-scraper.yml"),
    "dispatch-post-event-scraper": ("0 */2 * * *",     "post-event-scraper.yml"),
    "dispatch-upcoming-card-sync": ("40 1-23/2 * * *", "upcoming-card-sync.yml"),
}


def q(sql, label):
    r = requests.post(MGMT_QUERY_URL, headers=AUTH_HEADERS, json={"query": sql}, timeout=30)
    if not r.ok:
        # Never echo the request (it may carry the token) — only the error body.
        raise SystemExit(f"❌ {label} failed {r.status_code}: {r.text[:300]}")
    print(f"✅ {label}")
    return r.json()


def lit(s):
    """SQL string literal."""
    return "'" + s.replace("'", "''") + "'"


def dispatch_sql(workflow_file):
    return f"""
  SELECT net.http_post(
    url     := 'https://api.github.com/repos/{REPO}/actions/workflows/{workflow_file}/dispatches',
    headers := jsonb_build_object(
                 'Authorization', 'Bearer ' || (SELECT decrypted_secret FROM vault.decrypted_secrets
                                                WHERE name = '{SECRET_NAME}'),
                 'Accept', 'application/vnd.github+json',
                 'X-GitHub-Api-Version', '2022-11-28',
                 'User-Agent', 'mmadna-pg-cron'),
    body    := '{{"ref": "main"}}'::jsonb
  );"""


# ---------- 1. Vault ----------
print("\n🔐 Storing GitHub token in Supabase Vault...")
q(f"""
DO $$
DECLARE sid uuid;
BEGIN
  SELECT id INTO sid FROM vault.secrets WHERE name = {lit(SECRET_NAME)};
  IF sid IS NULL THEN
    PERFORM vault.create_secret({lit(gh_token)}, {lit(SECRET_NAME)},
            'GitHub fine-grained PAT (Actions RW, mmadnaplatform) for pg_cron workflow_dispatch');
  ELSE
    PERFORM vault.update_secret(sid, {lit(gh_token)});
  END IF;
END $$;""", f"Vault secret '{SECRET_NAME}' upserted")

# ---------- 2. pg_cron jobs ----------
print("\n📅 Scheduling pg_cron dispatch jobs...")
q("CREATE EXTENSION IF NOT EXISTS pg_cron; CREATE EXTENSION IF NOT EXISTS pg_net;", "pg_cron + pg_net enabled")
for name, (schedule, wf) in JOBS.items():
    q(f"SELECT cron.unschedule(jobid) FROM cron.job WHERE jobname = {lit(name)};", f"{name}: old job removed (if any)")
    q(f"SELECT cron.schedule({lit(name)}, {lit(schedule)}, $cmd${dispatch_sql(wf)}$cmd$);",
      f"{name}: '{schedule}' → {wf}")

jobs = q("SELECT jobname, schedule, active FROM cron.job WHERE jobname LIKE 'dispatch-%' ORDER BY jobname;", "jobs listed")
for j in jobs:
    print(f"   {j['jobname']:32} {j['schedule']:18} active={j['active']}")

# ---------- 3. Optional end-to-end test ----------
if "--test" in sys.argv:
    print("\n🧪 Firing one live-scraper dispatch through pg_net (same SQL as the cron job)...")
    rid = q(f"SELECT id FROM ({dispatch_sql('live-event-scraper.yml').rstrip(';')} AS id) t;",
            "dispatch queued")[0]["id"]
    for _ in range(15):
        time.sleep(2)
        res = q(f"SELECT status_code, left(content, 200) AS content FROM net._http_response WHERE id = {int(rid)};",
                "polling pg_net response")
        if res:
            code = res[0]["status_code"]
            print(f"   GitHub answered HTTP {code}" + ("" if code == 204 else f": {res[0]['content']}"))
            if code != 204:
                raise SystemExit("❌ Dispatch rejected — check token permissions/expiry.")
            break
    else:
        raise SystemExit("❌ No pg_net response after 30s.")

print("""
🎉 Done. Verify:
   SELECT jobname, schedule, active FROM cron.job WHERE jobname LIKE 'dispatch-%';
   SELECT r.status_code, r.created FROM net._http_response r ORDER BY created DESC LIMIT 10;  -- 204 = accepted
   gh run list --workflow=live-event-scraper.yml --limit 3   # event = workflow_dispatch
""")
