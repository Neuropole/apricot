import os
import subprocess
from types import SimpleNamespace

import pytest

from agent import generated_tests
from agent.github import committer
from agent.test_validation import ValidationResult


def test_generated_tests_path_precedence(monkeypatch):
    monkeypatch.setenv("PR_NUMBER", "99")
    monkeypatch.setenv("GITHUB_HEAD_REF", "feature/branch")
    path = generated_tests.generated_tests_path()
    assert path == os.path.join("tests", "generated", "test_pr_99.py")


def test_generated_tests_path_fallback_ref_name(monkeypatch):
    monkeypatch.delenv("PR_NUMBER", raising=False)
    monkeypatch.delenv("GITHUB_HEAD_REF", raising=False)
    monkeypatch.setenv("GITHUB_REF_NAME", "hotfix/urgent")
    path = generated_tests.generated_tests_path()
    assert path == os.path.join("tests", "generated", "test_hotfix_urgent.py")


def test_save_generated_tests_uses_default_commit_path(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("GITHUB_HEAD_REF", "main")
    monkeypatch.delenv("PR_NUMBER", raising=False)

    # Stub validation to pass
    monkeypatch.setattr(
        generated_tests, "validate_generated_tests", lambda src: ValidationResult(True, "ok")
    )

    # Capture commit calls
    commits = []

    def fake_commit(path):
        commits.append(path)
        return True

    monkeypatch.setattr(generated_tests, "commit_tests", fake_commit)

    committed, msg = generated_tests.save_generated_tests("def test_ok():\n    assert True\n")
    assert committed is True
    expected_path = tmp_path / "tests" / "generated" / "test_main.py"
    assert expected_path.read_text(encoding="utf-8") == "def test_ok():\n    assert True\n"
    assert str(expected_path.relative_to(tmp_path)) in commits[0]


def test_save_generated_tests_reports_commit_failure(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PR_NUMBER", "42")
    source = "def test_ok():\n    assert True\n"

    monkeypatch.setattr(
        generated_tests,
        "validate_generated_tests",
        lambda src: ValidationResult(True, "ok"),
    )
    monkeypatch.setattr(generated_tests, "commit_tests", lambda path: False)

    committed, message = generated_tests.save_generated_tests(source)
    assert committed is False
    assert "not committed" in message
    assert (tmp_path / "tests" / "generated" / "test_pr_42.py").exists()


def test_commit_tests_uses_default_path_when_no_arg(monkeypatch):
    fake_run = SimpleNamespace(returncode=0)
    called = []

    def fake(command, **kwargs):
        called.append(command)
        if "diff" in command:
            return SimpleNamespace(returncode=1)  # staged
        return fake_run

    monkeypatch.setattr(committer.subprocess, "run", fake)
    monkeypatch.setenv("GITHUB_HEAD_REF", "dev")
    monkeypatch.delenv("GITHUB_REF_NAME", raising=False)

    result = committer.commit_tests()
    assert result is True
    assert ["git", "add", "tests/test_generated.py"] in called
    assert any("commit" in cmd for cmd in called)
    assert ["git", "push", "origin", "HEAD:dev"] in called