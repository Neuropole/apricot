from agent import generated_tests
from agent.test_validation import ValidationResult


def test_generated_tests_path_uses_pr_number(monkeypatch):
    monkeypatch.setenv("PR_NUMBER", "26")

    assert generated_tests.generated_tests_path() == "tests/generated/test_pr_26.py"


def test_generated_tests_path_sanitizes_branch(monkeypatch):
    monkeypatch.delenv("PR_NUMBER", raising=False)
    monkeypatch.setenv("GITHUB_HEAD_REF", "feature/weird name")
    monkeypatch.delenv("GITHUB_REF_NAME", raising=False)

    assert (
        generated_tests.generated_tests_path()
        == "tests/generated/test_feature_weird_name.py"
    )


def test_save_skips_invalid_tests(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PR_NUMBER", "26")
    monkeypatch.setattr(
        generated_tests,
        "validate_generated_tests",
        lambda source: ValidationResult(False, "bad tests"),
    )
    committed_paths = []
    monkeypatch.setattr(
        generated_tests,
        "commit_tests",
        lambda path: committed_paths.append(path) or True,
    )

    committed, message = generated_tests.save_generated_tests("def test_bad(: pass")

    assert committed is False
    assert message == "bad tests"
    assert not (tmp_path / "tests/generated/test_pr_26.py").exists()
    assert committed_paths == []


def test_save_writes_and_commits_valid_tests(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PR_NUMBER", "26")
    monkeypatch.setattr(
        generated_tests,
        "validate_generated_tests",
        lambda source: ValidationResult(True, "ok"),
    )
    committed_paths = []
    monkeypatch.setattr(
        generated_tests,
        "commit_tests",
        lambda path: committed_paths.append(path) or True,
    )

    source = "def test_ok():\n    assert True\n"
    committed, message = generated_tests.save_generated_tests(source)

    path = tmp_path / "tests/generated/test_pr_26.py"
    assert committed is True
    assert path.read_text(encoding="utf-8") == source
    assert committed_paths == ["tests/generated/test_pr_26.py"]
    assert "test_pr_26.py" in message


def test_save_reports_commit_failure(monkeypatch, tmp_path):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setenv("PR_NUMBER", "26")
    monkeypatch.setattr(
        generated_tests,
        "validate_generated_tests",
        lambda source: ValidationResult(True, "ok"),
    )
    monkeypatch.setattr(generated_tests, "commit_tests", lambda path: False)

    committed, message = generated_tests.save_generated_tests(
        "def test_ok():\n    assert True\n"
    )

    assert committed is False
    assert "not committed" in message
