"""Validate AI-generated tests before they are written or committed."""

from __future__ import annotations

import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a generated test module."""

    ok: bool
    message: str


def _tail(text: str, limit: int = 2000) -> str:
    text = (text or "").strip()
    return text[-limit:] if len(text) > limit else text


def validate_generated_tests(source: str, timeout: int = 120) -> ValidationResult:
    """Parse and run ``source`` as a pytest module.

    Returns a result instead of raising so the caller can decide whether to
    write, commit, or comment on the generated tests.
    """
    if not source or not source.strip():
        return ValidationResult(False, "Generated tests are empty.")

    try:
        compile(source, "<generated tests>", "exec")
    except SyntaxError as exc:
        return ValidationResult(
            False, f"Generated tests are not valid Python: {exc}"
        )

    tests_dir = Path("tests")
    if not tests_dir.is_dir():
        return ValidationResult(
            False, "Repository has no tests directory to validate against."
        )

    with tempfile.NamedTemporaryFile(
        mode="w",
        encoding="utf-8",
        prefix="test_apricot_candidate_",
        suffix=".py",
        dir=tests_dir,
        delete=False,
    ) as handle:
        handle.write(source)
        candidate = Path(handle.name)

    try:
        completed = subprocess.run(
            [
                sys.executable,
                "-m",
                "pytest",
                "-q",
                "-p",
                "no:cacheprovider",
                str(candidate),
            ],
            capture_output=True,
            text=True,
            timeout=timeout,
        )
    except subprocess.TimeoutExpired:
        return ValidationResult(
            False, f"Generated tests timed out after {timeout}s."
        )
    except OSError as exc:
        return ValidationResult(False, f"Could not run generated tests: {exc}")
    finally:
        candidate.unlink(missing_ok=True)

    if completed.returncode != 0:
        details = _tail(f"{completed.stdout}\n{completed.stderr}")
        return ValidationResult(
            False, f"Generated tests failed validation:\n{details}"
        )

    return ValidationResult(True, "Generated tests passed validation.")
