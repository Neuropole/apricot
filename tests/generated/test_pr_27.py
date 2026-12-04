import os

import pytest

from agent import generated_tests
from agent.test_validation import ValidationResult


def test_generated_tests_path_default(monkeypatch):
    monkeypatch.delenv("PR_NUMBER", raising=False)
    monkeypatch.delenv("GITHUB_HEAD_REF", raising=False)
    monkeypatch.delenv("GITHUB_REF_NAME", raising=False)
    expected = os.path.join("tests", "generated", "test_local.py")
    assert generated_tests.generated_tests_path() == expected


def test_generated_tests_path_branch_special(monkeypatch):
    monkeypatch.delenv("PR_NUMBER", raising=False)
    monkeypatch.setenv("GITHUB_HEAD_REF", "feature/branch$with*chars")
    monkeypatch.delenv("GITHUB_REF_NAME", raising=False)
    expected = os.path.join(
        "tests", "generated", "test_feature_branch_with_chars.py"
    )
    assert generated_tests.generated_tests_path() == expected


def test_save_generated_tests_skips_invalid(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PR_NUMBER", "42")
    monkeypatch.setattr(
        generated_tests,
        "validate_generated_tests",
        lambda source: ValidationResult(False, "bad tests"),
    )
    committed_paths = []

    def fake_commit(path):
        committed_paths.append(path)
        return True

    monkeypatch.setattr(generated_tests, "commit_tests", fake_commit)

    committed, message = generated_tests.save_generated_tests("def test_bad(: pass")
    assert committed is False
    assert message == "bad tests"
    assert not (tmp_path / "tests" / "generated" / "test_pr_42.py").exists()
    assert committed_paths == []


def test_save_generated_tests_writes_and_commits(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PR_NUMBER", "42")
    source = "def test_ok():\n    assert True\n"
    monkeypatch.setattr(
        generated_tests,
        "validate_generated_tests",
        lambda source: ValidationResult(True, "ok"),
    )
    committed_paths = []

    def fake_commit(path):
        committed_paths.append(path)
        return True

    monkeypatch.setattr(generated_tests, "commit_tests", fake_commit)

    committed, message = generated_tests.save_generated_tests(source)
    assert committed is True
    path = tmp_path / "tests" / "generated" / "test_pr_42.py"
    assert path.read_text(encoding="utf-8") == source
    assert committed_paths == ["tests/generated/test_pr_42.py"]
    assert "test_pr_42.py" in message


def test_save_generated_tests_reports_commit_failure(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PR_NUMBER", "42")
    source = "def test_ok():\n    assert True\n"
    monkeypatch.setattr(
        generated_tests,
        "validate_generated_tests",
        lambda source: ValidationResult(True, "ok"),
    )
    monkeypatch.setattr(generated_tests, "commit_tests", lambda path: False)

    committed, message = generated_tests.save_generated_tests(source)
    assert committed is False
    assert "not committed" in message
    path = tmp_path / "tests" / "generated" / "test_pr_42.py"
    assert path.exists()
    assert path.read_text(encoding="utf-8") == source