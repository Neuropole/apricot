import re
from agent.comment_format import _code_fence, format_comment


def test_code_fence_default_no_backticks():
    fence = _code_fence("no backticks", "also none")
    assert fence == "```"
    assert len(fence) == 3


def test_code_fence_increments_for_backticks():
    fence = _code_fence("contains ``` backticks", "")
    assert fence == "````"
    assert len(fence) == 4


def test_code_fence_longest_between_snippets():
    fence = _code_fence("short `", "longer ```", "`")
    assert fence == "````"
    assert len(fence) == 4


def test_format_comment_includes_review_and_fences():
    review_text = "Review comments:\n- Fix logic"
    tests_code = "def test():\n    assert True"
    status_output = "2 passed"
    result = format_comment(review_text, tests_code, status_output)
    assert review_text in result
    assert "### Suggested Tests\n```python\n" in result
    assert "### Test validation\n```text\n" in result


def test_format_comment_handles_special_status_lines():
    status = (
        "F\n"
        ">   assert value\n"
        "---\n"
        "E   failure\n"
        "-----------------"
    )
    output = format_comment("review", "print('x')", status)
    assert f"```text\n{status}\n```" in output
    # Ensure special lines are not interpreted as markdown
    assert ">   assert value" in output
    assert "---" in output
    assert "-----------------" in output