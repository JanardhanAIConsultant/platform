import re
import smtplib
import ssl
from datetime import UTC, datetime

import pr_digest
from pr_digest import IST, for_log, render, render_html, select, send, window

NOW = datetime(2026, 1, 2, 9, 0, tzinfo=UTC)


def pr(number, state, closed_at=None, merged_at=None):
    return {
        "number": number,
        "title": f"T{number}",
        "html_url": f"https://x/{number}",
        "user": {"login": "dev"},
        "state": state,
        "created_at": "2025-12-30T00:00:00Z",
        "closed_at": closed_at,
        "merged_at": merged_at,
    }


def ist(month, day, hour=0, minute=0, year=2026):
    return datetime(year, month, day, hour, minute, tzinfo=IST)


def test_scheduled_run_covers_monday_to_11pm():
    friday = ist(1, 2, 23)
    assert window(friday) == (ist(12, 29, year=2025), friday)


def test_late_sunday_run_still_reports_that_week():
    # GitHub can start a schedule late: past midnight must not report an empty new week.
    assert window(ist(1, 5, 0, 40)) == (ist(12, 29, year=2025), ist(1, 4, 23))


def test_manual_run_covers_this_week_even_on_monday():
    monday = ist(1, 5, 10)
    assert window(monday, manual=True) == (ist(1, 5), monday)


def test_select_open_and_recently_closed_only():
    since, until = window(NOW, manual=True)
    prs = [
        pr(1, "open"),
        pr(2, "closed", closed_at="2026-01-01T10:00:00Z"),
        pr(3, "closed", closed_at="2025-12-01T10:00:00Z"),
        pr(4, "closed", closed_at="2026-01-02T05:00:00Z"),
    ]
    opened, closed = select(prs, since, until)
    assert [p["number"] for p in opened] == [1]
    assert [p["number"] for p in closed] == [2, 4]


def test_empty_report():
    assert "No PR activity in this period" in render([], [], NOW, window(NOW))


def test_render_fields():
    item = pr(1, "open") | {"repo": "o/r", "review": "approved", "ci": "success"}
    item["merged_at"] = None
    text = render([item], [], NOW, window(NOW))
    for part in ("o/r", "T1", "https://x/1", "dev", "open", "approved", "success", "3d"):
        assert part in text


def test_ci_log_hides_report_contents(monkeypatch):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    report = "Open (1)\n- [o/r] #1 secret title\n  https://x/1\n"
    assert "secret title" not in for_log(report)
    assert "1 PR" in for_log(report)
    monkeypatch.delenv("GITHUB_ACTIONS")
    assert for_log(report) == report


def test_smtp_certificate_is_verified(monkeypatch):
    seen = {}

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def starttls(self, context=None):
            seen["context"] = context

        def login(self, *args):
            pass

        def send_message(self, message):
            pass

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    env = dict.fromkeys(["SMTP_FROM", "PR_REPORT_TO", "SMTP_HOST", "SMTP_USER"], "a@b.c")
    send("body", env | {"SMTP_PASSWORD": "p"})
    assert seen["context"].verify_mode == ssl.CERT_REQUIRED
    assert seen["context"].check_hostname


def item(number, state, merged_at=None, repo="o/r", title=None):
    found = pr(number, state, merged_at=merged_at)
    found["title"] = title or found["title"]
    return found | {"repo": repo, "review": "pending", "ci": "success"}


def test_summary_counts_prs_by_status():
    opened = [item(1, "open")]
    closed = [item(2, "closed", merged_at="2026-01-01T10:00:00Z"), item(3, "closed", repo="o/s")]
    text = render(opened, closed, NOW, window(NOW))
    assert "Open: 1 | Merged: 1 | Closed: 1 | Total: 3" in text
    stamp = "Time window: Mon 29 Dec 00:00 to Thu 01 Jan 23:00 IST"
    assert stamp in text
    assert stamp in re.sub(r"<[^>]+>", "", render_html(opened, closed, NOW, window(NOW)))
    page = render_html(opened, closed, NOW, window(NOW))
    cells = page.replace("</td>", "|").replace("</th>", "|")
    cells = re.sub(r"<[^>]+>", "", cells)
    assert "r|1|1|0|2|" in cells
    assert "s|0|0|1|1|" in cells
    assert "Total|1|1|1|3|" in cells
    assert 'href="https://x/2"' in page


def test_html_escapes_pr_titles():
    page = render_html([item(1, "open", title="<img src=x>")], [], NOW, window(NOW))
    assert "<img" not in page
    assert "&lt;img src=x&gt;" in page


def test_html_for_an_empty_report():
    assert "No PR activity in this period" in render_html([], [], NOW, window(NOW))


def test_email_carries_text_and_html(monkeypatch):
    sent = []

    class FakeSMTP:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *exc):
            pass

        def starttls(self, context=None):
            pass

        def login(self, *args):
            pass

        def send_message(self, message):
            sent.append(message)

    monkeypatch.setattr(smtplib, "SMTP", FakeSMTP)
    env = dict.fromkeys(["SMTP_FROM", "PR_REPORT_TO", "SMTP_HOST", "SMTP_USER"], "a@b.c")
    send("plain", env | {"SMTP_PASSWORD": "p"}, "<p>rich</p>")
    types = [part.get_content_type() for part in sent[0].iter_parts()]
    assert types == ["text/plain", "text/html"]


def test_merged_prs_show_as_reviewed(monkeypatch):
    merged = pr(2, "closed", closed_at="2026-01-01T10:00:00Z", merged_at="2026-01-01T10:00:00Z")
    prs = [pr(1, "open") | {"head": {"sha": "a"}}, merged | {"head": {"sha": "b"}}]
    monkeypatch.setattr(pr_digest, "recent_prs", lambda repo, since: prs)
    monkeypatch.setattr(
        pr_digest, "get", lambda path: [] if "reviews" in path else {"check_runs": []}
    )
    opened, closed, _ = pr_digest.collect(["o/r"], NOW)
    assert opened[0]["review"] == "pending"
    assert closed[0]["review"] == "reviewed"
