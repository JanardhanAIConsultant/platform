import ai_review
import pytest
from ai_review import INSTRUCTIONS, TITLE, build_prompt, comment_body


def changed(name, patch="+x"):
    return {"filename": name, "patch": patch}


def test_prompt_holds_rules_description_and_diff():
    prompt, skipped = build_prompt("T", "B", "RULES", [changed("a.py", "+new")], 1000)
    for part in ("T", "B", "RULES", "a.py", "+new"):
        assert part in prompt
    assert skipped == []


def test_secret_lock_and_binary_files_are_not_sent():
    files = [
        changed("config/.env", "+KEY=1"),
        changed("uv.lock", "+hash"),
        changed("web/package-lock.json", "+dep"),
        {"filename": "logo.png"},
    ]
    prompt, skipped = build_prompt("T", None, "", files, 1000)
    assert "KEY=1" not in prompt and "+hash" not in prompt and "+dep" not in prompt
    assert skipped == ["config/.env", "uv.lock", "web/package-lock.json", "logo.png"]


def test_budget_is_respected_and_omissions_reported():
    files = [changed("big.py", "+" * 500), changed("small.py", "+ok")]
    prompt, skipped = build_prompt("T", "B" * 900, "R" * 900, files, 200)
    assert skipped == ["big.py"]
    assert "+ok" in prompt and len(prompt) < 400


def test_comment_lists_omissions_and_blocks_mentions():
    body = comment_body("ping @someone", ["uv.lock"], "m")
    assert "@someone" not in body
    assert "uv.lock" in body and "m" in body


def test_instructions_cover_every_section():
    for heading in (
        "⚖️ Verdict",
        "📝 Summary",
        "📂 Changes by file",
        "🔍 Findings",
        "🔒 Security",
        "🧪 Tests",
        "📦 Dependencies and compatibility",
        "✅ Before merging",
    ):
        assert f"## {heading}" in INSTRUCTIONS
    for level in ("🚨 Critical", "⚠️ Important", "💡 Minor"):
        assert f"- {level}:" in INSTRUCTIONS


def test_main_sends_temperature_zero_and_posts_comment(monkeypatch, tmp_path):
    sent = {}

    def fake_call(url, token, payload=None):
        if url == ai_review.GROQ:
            sent["groq"] = payload
            return {"choices": [{"message": {"content": "review"}, "finish_reason": "stop"}]}
        if url.endswith("/comments"):
            sent["comment"] = payload["body"]
            return {}
        return [changed("a.py")] if "/files?" in url else {"title": "T", "body": "B"}

    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(ai_review, "call", fake_call)
    for name in ("REPO", "PR_NUMBER", "GH_TOKEN", "GROQ_API_KEY"):
        monkeypatch.setenv(name, "1")
    ai_review.main()
    assert sent["groq"]["temperature"] == 0.0
    assert sent["comment"].startswith(TITLE + "review")


def test_incomplete_review_cannot_stand_as_merge():
    for kwargs in ({"skipped": ["uv.lock"]}, {"skipped": [], "cut_off": True}):
        body = comment_body("## Verdict\n**Ready To MERGE**", model="m", **kwargs)
        assert body.startswith(TITLE + "> 🟡 **NEEDS REVIEW**")
    assert comment_body("## Verdict\n**Ready To MERGE**", [], "m").startswith(TITLE + "## Verdict")
    blocked = comment_body("## Verdict\n**DO NOT MERGE**", ["uv.lock"], "m")
    assert "does not lift a DO NOT MERGE" in blocked


def test_model_is_told_which_files_it_did_not_see():
    prompt, _ = build_prompt("T", "B", "", [changed("uv.lock")], 1000)
    assert "Not shown to you: uv.lock" in prompt


def test_each_verdict_has_a_colour():
    for label in ("🔴 **DO NOT MERGE**", "🟡 **NEEDS REVIEW**", "🟢 **Ready To MERGE**"):
        assert label in INSTRUCTIONS


def review_with(verdict, critical="No issues found", important="No issues found"):
    return (
        f"## ⚖️ Verdict\n{verdict}\n## 🔍 Findings\n### 🚨 Critical\n{critical}\n"
        f"### ⚠️ Important\n{important}\n### 💡 Minor\nRename x\n## 🔒 Security\nok\n"
    )


@pytest.mark.parametrize("verdict", ["🟡 **NEEDS REVIEW**", "🟢 **Ready To MERGE**"])
@pytest.mark.parametrize("level", ["critical", "important"])
def test_blocking_findings_force_do_not_merge(verdict, level):
    body = comment_body(review_with(verdict, **{level: "- leaks the token"}), [], "m")
    assert "🔴 **DO NOT MERGE**" in body
    assert verdict not in body


@pytest.mark.parametrize(
    "empty", ["No issues found", "- None.", "*None identified*", "No critical issues found.", ""]
)
def test_empty_findings_leave_verdict_alone(empty):
    body = comment_body(review_with("🟢 **Ready To MERGE**", empty, empty), [], "m")
    assert "🟢 **Ready To MERGE**" in body and "DO NOT MERGE" not in body


def test_every_comment_is_titled():
    assert TITLE.startswith("# 🤖 AI Reviewer Summary")
    assert comment_body("review", [], "m").startswith(TITLE)


def test_copied_platform_source_is_left_to_the_ci_check():
    files = [changed("platform/python/src/a.py"), changed("app/main.py")]
    kept, note = ai_review.without_platform_copy("o/client1", files)
    assert [f["filename"] for f in kept] == ["app/main.py"]
    assert "platform/" in note
    assert ai_review.without_platform_copy("o/platform", files) == (files, "")
