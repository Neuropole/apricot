"""Validate AI-generated tests before they are written or committed."""

from __future__ import annotations

import os
import re
import shutil
import subprocess
import sys
import tempfile
from dataclasses import dataclass
from pathlib import Path

_SAFE_ENV_KEYS = {
    "PATH",
    "HOME",
    "TMPDIR",
    "TEMP",
    "TMP",
    "LANG",
    "LC_ALL",
    "LC_CTYPE",
    "PYTHONIOENCODING",
    "PYTHONHOME",
    "VIRTUAL_ENV",
    "SYSTEMROOT",
    "WINDIR",
    "COMSPEC",
}
_SANDBOX_PREFIX = "apricot-validation-"
_SENSITIVE_MARKERS = (
    "TOKEN",
    "KEY",
    "SECRET",
    "PASSWORD",
    "PASSWD",
    "CREDENTIAL",
    "AUTH",
    "GROQ",
    "GITHUB",
    "OPENAI",
    "ANTHROPIC",
    "AWS",
    "AZURE",
    "GOOGLE",
)
_TOKEN_PATTERNS = (
    re.compile(r"gh[pousr]_[A-Za-z0-9]{20,}"),
    re.compile(r"github_pat_[A-Za-z0-9_]{20,}"),
    re.compile(r"sk-[A-Za-z0-9_-]{20,}"),
)


@dataclass(frozen=True)
class ValidationResult:
    """Outcome of validating a generated test module."""

    ok: bool
    message: str


def _tail(text: str, limit: int = 2000) -> str:
    text = (text or "").strip()
    return text[-limit:] if len(text) > limit else text


def _is_sensitive_name(name: str) -> bool:
    upper = name.upper()
    return any(marker in upper for marker in _SENSITIVE_MARKERS)


def _secret_values() -> list[str]:
    """Collect credential values that must never appear in output."""
    values = [
        value
        for name, value in os.environ.items()
        if value and len(value) >= 8 and _is_sensitive_name(name)
    ]

    env_path = Path(".env")
    if env_path.is_file():
        try:
            lines = env_path.read_text(encoding="utf-8").splitlines()
        except OSError:
            lines = []
        for line in lines:
            name, separator, value = line.partition("=")
            value = value.strip().strip("'\"")
            if (
                separator
                and value
                and len(value) >= 8
                and _is_sensitive_name(name.strip())
            ):
                values.append(value)

    return values


def _redact(text: str, secrets: list[str]) -> str:
    for secret in secrets:
        text = text.replace(secret, "[redacted]")
    for pattern in _TOKEN_PATTERNS:
        text = pattern.sub("[redacted]", text)
    return text


def _sandbox_env() -> dict[str, str]:
    """Return a minimal environment without agent credentials."""
    env = {key: value for key, value in os.environ.items() if key in _SAFE_ENV_KEYS}
    env.setdefault("PATH", os.defpath)
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    # Best-effort network block for libraries that honour proxy settings.
    env["HTTP_PROXY"] = "http://127.0.0.1:9"
    env["HTTPS_PROXY"] = "http://127.0.0.1:9"
    env["ALL_PROXY"] = "http://127.0.0.1:9"
    env["NO_PROXY"] = ""
    return env


def _resource_limiter(cpu_seconds: int):
    """Limit CPU and file size for the validation subprocess."""

    def _limit() -> None:
        try:
            import resource
        except ImportError:
            return
        try:
            resource.setrlimit(resource.RLIMIT_CPU, (cpu_seconds, cpu_seconds + 5))
            resource.setrlimit(
                resource.RLIMIT_FSIZE,
                (10 * 1024 * 1024, 10 * 1024 * 1024),
            )
        except (OSError, ValueError):
            pass

    return _limit


def _build_sandbox(source: str) -> tuple[Path, Path]:
    """Copy only the code needed to run the generated tests."""
    root = Path(tempfile.mkdtemp(prefix=_SANDBOX_PREFIX))
    try:
        shutil.copytree(
            Path("agent"),
            root / "agent",
            ignore=shutil.ignore_patterns("__pycache__", "*.pyc"),
        )
        tests_dir = root / "tests"
        tests_dir.mkdir()
        conftest = Path("tests") / "conftest.py"
        if conftest.is_file():
            shutil.copy2(conftest, tests_dir / "conftest.py")
        candidate = tests_dir / "test_apricot_candidate.py"
        candidate.write_text(source, encoding="utf-8")
    except Exception:
        shutil.rmtree(root, ignore_errors=True)
        raise
    return root, candidate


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

    if not Path("agent").is_dir() or not Path("tests").is_dir():
        return ValidationResult(
            False, "Repository layout is missing agent/ or tests/."
        )

    root = None
    try:
        root, candidate = _build_sandbox(source)
        env = _sandbox_env()
        env["PYTHONPATH"] = str(root)
        env["HOME"] = str(root)
        env["TMPDIR"] = str(root)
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
            cwd=root,
            env=env,
            preexec_fn=_resource_limiter(timeout) if os.name == "posix" else None,
        )
    except subprocess.TimeoutExpired:
        return ValidationResult(
            False, f"Generated tests timed out after {timeout}s."
        )
    except OSError as exc:
        return ValidationResult(False, f"Could not run generated tests: {exc}")
    finally:
        if root is not None:
            shutil.rmtree(root, ignore_errors=True)

    if completed.returncode != 0:
        details = _redact(
            _tail(f"{completed.stdout}\n{completed.stderr}"), _secret_values()
        )
        return ValidationResult(
            False, f"Generated tests failed validation:\n{details}"
        )

    return ValidationResult(True, "Generated tests passed validation.")
