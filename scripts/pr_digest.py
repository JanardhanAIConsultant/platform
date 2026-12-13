"""Daily PR digest. Prints the report; sends it only with --send."""

import json
import os
import smtplib
import ssl
import sys
import urllib.request
from datetime import UTC, datetime, timedelta
from email.message import EmailMessage
from typing import Any

API = "https://api.github.com"


def window(now: datetime, manual: bool = False) -> tuple[datetime, datetime]:
    """The 24h ending at the latest 04:30 UTC, so late runs neither repeat nor skip PRs.

    A manual run covers the 24h up to now instead.
    """
    if manual:
        return now - timedelta(days=1), now
    until = now.replace(hour=4, minute=30, second=0, microsecond=0)
    if until > now:
        until -= timedelta(days=1)
    return until - timedelta(days=1), until


def when(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def select(prs: list[dict], since: datetime, until: datetime) -> tuple[list, list]:
    opened = [p for p in prs if p["state"] == "open"]
    closed = [p for p in prs if p["closed_at"] and since <= when(p["closed_at"]) < until]
    return opened, closed


def render(opened: list[dict], closed: list[dict], now: datetime) -> str:
    if not opened and not closed:
        return "No PR activity today\n"
    lines = []
    for title, prs in (("Open", opened), ("Merged or closed", closed)):
        if not prs:
            continue
        lines.append(f"{title} ({len(prs)})")
        for p in prs:
            state = "merged" if p["merged_at"] else p["state"]
            lines.append(
                f"- [{p['repo']}] #{p['number']} {p['title']}\n  {p['html_url']}\n"
                f"  {p['user']['login']} | {state} | review: {p['review']} | "
                f"CI: {p['ci']} | {(now - when(p['created_at'])).days}d old"
            )
        lines.append("")
    return "\n".join(lines)


def get(path: str) -> Any:
    headers = {"Accept": "application/vnd.github+json", "User-Agent": "pr-digest"}
    if token := os.environ.get("GH_TOKEN"):
        headers["Authorization"] = f"Bearer {token}"
    with urllib.request.urlopen(urllib.request.Request(API + path, headers=headers)) as r:
        return json.load(r)


def review_status(reviews: list[dict]) -> str:
    latest = {r["user"]["login"]: r["state"] for r in reviews if r["state"] != "COMMENTED"}
    if "CHANGES_REQUESTED" in latest.values():
        return "changes requested"
    return "approved" if "APPROVED" in latest.values() else "pending"


def ci_status(runs: list[dict]) -> str:
    if not runs:
        return "none"
    if any(r["status"] != "completed" for r in runs):
        return "running"
    ok = {"success", "neutral", "skipped"}
    return "success" if all(r["conclusion"] in ok for r in runs) else "failure"


def recent_prs(repo: str, since: datetime) -> list[dict]:
    """All open PRs plus those closed-state PRs updated since the window start."""
    found = []
    for state in ("open", "closed"):
        page = 1
        while True:
            batch = get(
                f"/repos/{repo}/pulls?state={state}&sort=updated&direction=desc"
                f"&per_page=100&page={page}"
            )
            found += batch
            stale = state == "closed" and batch and when(batch[-1]["updated_at"]) < since
            if len(batch) < 100 or stale:
                break
            page += 1
    return found


def collect(repos: list[str], now: datetime, manual: bool = False) -> str:
    since, until = window(now, manual)
    opened, closed = [], []
    for repo in repos:
        new_open, new_closed = select(recent_prs(repo, since), since, until)
        for p in new_open + new_closed:
            p["repo"] = repo
            p["review"] = review_status(get(f"/repos/{repo}/pulls/{p['number']}/reviews"))
            checks = get(f"/repos/{repo}/commits/{p['head']['sha']}/check-runs?per_page=100")
            p["ci"] = ci_status(checks["check_runs"])
        opened += new_open
        closed += new_closed
    return render(opened, closed, now)


def for_log(report: str) -> str:
    """Actions logs are public: show only the count there, the full report elsewhere."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return report
    count = sum(line.startswith("- [") for line in report.splitlines())
    return f"Report built: {count} PR(s). Contents are not logged."


def send(body: str, env: dict[str, str]) -> None:
    message = EmailMessage()
    message["Subject"] = f"Cohort PR digest {datetime.now(UTC):%Y-%m-%d}"
    message["From"] = env["SMTP_FROM"]
    message["To"] = env["PR_REPORT_TO"]
    message.set_content(body)
    with smtplib.SMTP(env["SMTP_HOST"], int(env.get("SMTP_PORT") or 587), timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(env["SMTP_USER"], env["SMTP_PASSWORD"])
        smtp.send_message(message)


if __name__ == "__main__":
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    report = collect(os.environ["PR_REPOS"].split(), datetime.now(UTC), manual)
    print(for_log(report))
    if "--send" in sys.argv:
        try:
            send(report, dict(os.environ))
        except (OSError, smtplib.SMTPException, KeyError) as error:
            # Type only: SMTP messages can echo addresses or credentials.
            sys.exit(f"Delivery failed: {type(error).__name__}")
        print("Digest sent.")
