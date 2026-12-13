from ai_review import INSTRUCTIONS, build_prompt, comment_body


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
    for section in (
        "Summary",
        "Changes by file",
        "Findings",
        "Security",
        "Tests",
        "Dependencies and compatibility",
        "Recommendation",
    ):
        assert f"## {section}" in INSTRUCTIONS
