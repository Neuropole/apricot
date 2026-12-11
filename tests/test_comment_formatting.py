from agent.comment_format import format_comment


def test_comment_fences_python_and_validation_blocks():
    output = format_comment("review", "def test_x():\n    assert True", "1 passed")

    assert "### Suggested Tests\n```python\n" in output
    assert "### Test validation\n```text\n1 passed\n```" in output
    assert "```bash" not in output


def test_comment_keeps_pytest_output_inside_the_fence():
    status = (
        "F\n"
        ">       assert result is True\n"
        "E       assert False is True\n"
        "----------------------------- Captured stdout -----------------------------"
    )

    output = format_comment("review", "print('hi')", status)

    assert f"```text\n{status}\n```" in output


def test_comment_uses_longer_fence_when_source_has_backticks():
    output = format_comment("review", "print('```')", "ok")

    assert "````python" in output
    assert "````text" in output
