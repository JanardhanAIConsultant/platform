"""Daily PR digest of the week. Prints the report; sends it only with --send."""

import json
import os
import smtplib
import ssl
import sys
import urllib.request
from datetime import UTC, datetime, timedelta, timezone
from email.message import EmailMessage
from html import escape
from typing import Any

API = "https://api.github.com"
IST = timezone(timedelta(hours=5, minutes=30))
STATUSES = ("open", "merged", "closed")
MARKED = ["🟡 Open", "🟢 Merged", "🔴 Closed"]
COLUMNS = ["Open", "Merged", "Closed", "Total"]
Period = tuple[datetime, datetime]


def window(now: datetime, manual: bool = False) -> tuple[datetime, datetime]:
    """The week, Monday to Sunday in IST.

    A manual run goes up to now. The scheduled run goes up to the latest 11 PM, so that a
    Sunday run GitHub starts after midnight still reports the week that just ended.
    """
    until = now.astimezone(IST)
    if not manual:
        late = until.hour < 23
        until = until.replace(hour=23, minute=0, second=0, microsecond=0)
        if late:
            until -= timedelta(days=1)
    monday = until.replace(hour=0, minute=0, second=0, microsecond=0)
    return monday - timedelta(days=until.weekday()), until


def when(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def select(prs: list[dict], since: datetime, until: datetime) -> tuple[list, list]:
    opened = [p for p in prs if p["state"] == "open"]
    closed = [p for p in prs if p["closed_at"] and since <= when(p["closed_at"]) < until]
    return opened, closed


def status(p: dict) -> str:
    return "merged" if p["merged_at"] else p["state"]


def tally(prs: list[dict]) -> list[int]:
    """Open, merged, closed without merge, total."""
    return [sum(status(p) == name for p in prs) for name in STATUSES] + [len(prs)]


def describe(period: Period) -> str:
    since, until = (t.astimezone(IST).strftime("%a %d %b %H:%M") for t in period)
    return f"{since} to {until} IST"


def age(p: dict, now: datetime) -> str:
    return f"{(now - when(p['created_at'])).days}d"


def render(opened: list[dict], closed: list[dict], now: datetime, period: Period) -> str:
    """Plain-text report, for mail clients without HTML and for the console."""
    head = f"Time window: {describe(period)} (closed PRs; open PRs as of now)\n"
    if not opened and not closed:
        return f"No PR activity in this period\n{head}"
    total = tally(opened + closed)
    summary = " | ".join(f"{label}: {n}" for label, n in zip(COLUMNS, total, strict=True))
    lines = [head + summary, ""]
    for title, prs in (("Open", opened), ("Merged or closed", closed)):
        if not prs:
            continue
        lines.append(f"{title} ({len(prs)})")
        for p in prs:
            lines.append(
                f"- [{p['repo']}] #{p['number']} {p['title']}\n  {p['html_url']}\n"
                f"  {p['user']['login']} | {status(p)} | review: {p['review']} | "
                f"CI: {p['ci']} | {age(p, now)} old"
            )
        lines.append("")
    return "\n".join(lines)


def table(head: list[str], rows: list[list[str]]) -> str:
    """An HTML table with inline styles, which mail clients keep. Cells must be escaped."""
    box = "border:1px solid #d0d7de;padding:6px 10px;text-align:left"
    top = "".join(f'<th style="{box};background:#f6f8fa">{h}</th>' for h in head)
    body = "".join(
        "<tr>" + "".join(f'<td style="{box}">{cell}</td>' for cell in row) + "</tr>" for row in rows
    )
    return f'<table style="border-collapse:collapse;font-size:13px"><tr>{top}</tr>{body}</table>'


def render_html(opened: list[dict], closed: list[dict], now: datetime, period: Period) -> str:
    """Summary counts per repository, then one row per PR: open first."""
    page = [
        '<div style="font-family:Segoe UI,Arial,sans-serif;color:#1f2328">',
        "<h2>📬 Cohort PR digest</h2>",
        f"<p>🕒 <b>Time window:</b> {describe(period)} (closed PRs; open PRs as of now)</p>",
    ]
    prs = sorted(opened + closed, key=lambda p: (p["state"] != "open", p["repo"], p["number"]))
    if not prs:
        return "".join(page) + "<p><b>No PR activity in this period</b></p></div>"
    short = {p["repo"]: escape(p["repo"].split("/")[-1]) for p in prs}
    rows = [
        [short[repo], *map(str, tally([p for p in prs if p["repo"] == repo]))]
        for repo in sorted(short)
    ]
    rows.append([f"<b>{cell}</b>" for cell in ["Total", *map(str, tally(prs))]])
    page += ["<h3>📊 Summary</h3>", table(["Repository", *MARKED, "Total"], rows)]
    details = [
        [
            MARKED[STATUSES.index(status(p))],
            short[p["repo"]],
            f'<a href="{escape(p["html_url"])}">#{p["number"]}</a>',
            escape(p["title"]),
            escape(p["user"]["login"]),
            p["review"],
            p["ci"],
            age(p, now),
        ]
        for p in prs
    ]
    head = ["Status", "Repository", "PR", "Title", "Author", "Review", "CI", "Age"]
    page += ["<h3>📋 Details</h3>", table(head, details), "</div>"]
    return "".join(page)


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


def collect(repos: list[str], now: datetime, manual: bool = False) -> tuple[list, list, Period]:
    since, until = window(now, manual)
    opened, closed = [], []
    for repo in repos:
        new_open, new_closed = select(recent_prs(repo, since), since, until)
        for p in new_open + new_closed:
            p["repo"] = repo
            if p["merged_at"]:  # merging is taken as the review
                p["review"] = "reviewed"
            else:
                p["review"] = review_status(get(f"/repos/{repo}/pulls/{p['number']}/reviews"))
            checks = get(f"/repos/{repo}/commits/{p['head']['sha']}/check-runs?per_page=100")
            p["ci"] = ci_status(checks["check_runs"])
        opened += new_open
        closed += new_closed
    return opened, closed, (since, until)


def for_log(report: str) -> str:
    """Actions logs are public: show only the count there, the full report elsewhere."""
    if os.environ.get("GITHUB_ACTIONS") != "true":
        return report
    count = sum(line.startswith("- [") for line in report.splitlines())
    return f"Report built: {count} PR(s). Contents are not logged."


def send(body: str, env: dict[str, str], page: str = "") -> None:
    message = EmailMessage()
    message["Subject"] = f"Cohort PR digest {datetime.now(UTC):%Y-%m-%d}"
    message["From"] = env["SMTP_FROM"]
    message["To"] = env["PR_REPORT_TO"]
    message.set_content(body)
    if page:
        message.add_alternative(page, subtype="html")
    with smtplib.SMTP(env["SMTP_HOST"], int(env.get("SMTP_PORT") or 587), timeout=30) as smtp:
        smtp.starttls(context=ssl.create_default_context())
        smtp.login(env["SMTP_USER"], env["SMTP_PASSWORD"])
        smtp.send_message(message)


if __name__ == "__main__":
    manual = os.environ.get("GITHUB_EVENT_NAME") == "workflow_dispatch"
    now = datetime.now(UTC)
    opened, closed, period = collect(os.environ["PR_REPOS"].split(), now, manual)
    report = render(opened, closed, now, period)
    print(for_log(report))
    if "--send" in sys.argv:
        try:
            send(report, dict(os.environ), render_html(opened, closed, now, period))
        except (OSError, smtplib.SMTPException, KeyError) as error:
            # Type only: SMTP messages can echo addresses or credentials.
            sys.exit(f"Delivery failed: {type(error).__name__}")
        print("Digest sent.")
