"""Persistence helpers for AI-generated tests."""

import os
import re

from agent.github.committer import commit_tests
from agent.test_validation import validate_generated_tests

GENERATED_TESTS_DIR = os.path.join("tests", "generated")


def generated_tests_path() -> str:
    """Return the per-PR path used for generated tests."""
    pr_number = os.getenv("PR_NUMBER", "").strip()
    if pr_number:
        filename = f"test_pr_{pr_number}.py"
    else:
        branch = os.getenv("GITHUB_HEAD_REF") or os.getenv("GITHUB_REF_NAME") or "local"
        slug = re.sub(r"[^A-Za-z0-9_.-]+", "_", branch)
        filename = f"test_{slug}.py"
    return os.path.join(GENERATED_TESTS_DIR, filename)


def save_generated_tests(tests: str) -> tuple[bool, str]:
    """Validate, write, and commit generated tests.

    Returns ``(committed, message)``. Invalid tests are never written.
    """
    result = validate_generated_tests(tests)
    if not result.ok:
        return False, result.message

    path = generated_tests_path()
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(tests)

    if not commit_tests(path):
        return False, f"Generated tests written to {path} but not committed."
    return True, f"Generated tests written and committed to {path}."
