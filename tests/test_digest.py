import smtplib
import ssl
from datetime import UTC, datetime

from pr_digest import for_log, render, select, send, window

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


def test_window_is_anchored_to_schedule():
    # A late run still covers exactly the 24h ending at 04:30 UTC.
    since, until = window(NOW)
    assert until == datetime(2026, 1, 2, 4, 30, tzinfo=UTC)
    assert since == datetime(2026, 1, 1, 4, 30, tzinfo=UTC)
    assert window(datetime(2026, 1, 2, 4, 0, tzinfo=UTC))[1] == since


def test_manual_run_covers_the_24h_up_to_now():
    since, until = window(NOW, manual=True)
    assert until == NOW
    assert since == datetime(2026, 1, 1, 9, 0, tzinfo=UTC)


def test_select_open_and_recently_closed_only():
    since, until = window(NOW)
    prs = [
        pr(1, "open"),
        pr(2, "closed", closed_at="2026-01-01T10:00:00Z"),
        pr(3, "closed", closed_at="2025-12-01T10:00:00Z"),
        pr(4, "closed", closed_at="2026-01-02T05:00:00Z"),
    ]
    opened, closed = select(prs, since, until)
    assert [p["number"] for p in opened] == [1]
    assert [p["number"] for p in closed] == [2]


def test_empty_report():
    assert "No PR activity today" in render([], [], NOW)


def test_render_fields():
    item = pr(1, "open") | {"repo": "o/r", "review": "approved", "ci": "success"}
    text = render([item], [], NOW)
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
