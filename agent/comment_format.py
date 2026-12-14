import re


def _code_fence(*snippets: str) -> str:
    """Return a backtick fence longer than any run of backticks in the text."""
    longest = max(
        (len(match) for snippet in snippets for match in re.findall(r"`+", snippet)),
        default=0,
    )
    return "`" * max(3, longest + 1)


def format_comment(review: str, tests: str, test_status: str) -> str:
    """Build the PR comment with both code sections fenced.

    The validation output contains lines that start with ``>`` or ``---``,
    which markdown would turn into blockquotes and rules if left bare.
    """
    fence = _code_fence(tests, test_status)
    return (
        f"{review}\n\n---\n\n### Suggested Tests\n{fence}python\n{tests}\n{fence}"
        f"\n\n### Test validation\n{fence}text\n{test_status}\n{fence}"
    )
