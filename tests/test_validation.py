from pathlib import Path
import tempfile

import pytest

from agent.test_validation import validate_generated_tests


def test_accepts_passing_tests():
    result = validate_generated_tests("def test_ok():\n    assert 1 + 1 == 2\n")

    assert result.ok, result.message


def test_rejects_syntax_error():
    result = validate_generated_tests("def test_broken(:\n    pass\n")

    assert not result.ok
    assert "not valid Python" in result.message


def test_rejects_failing_tests():
    result = validate_generated_tests("def test_fail():\n    assert False\n")

    assert not result.ok
    assert "failed validation" in result.message


@pytest.mark.parametrize("source", ["", "   \n", "\n\n"])
def test_rejects_empty_source(source):
    result = validate_generated_tests(source)

    assert not result.ok
    assert "empty" in result.message.lower()


def test_rejects_missing_import():
    result = validate_generated_tests(
        "import module_that_does_not_exist_apricot\n\n"
        "def test_ok():\n    assert True\n"
    )

    assert not result.ok
    assert "failed validation" in result.message


def test_removes_temporary_sandbox_directory():
    before = set(Path(tempfile.gettempdir()).glob("apricot-validation-*"))

    validate_generated_tests("def test_ok():\n    assert True\n")

    after = set(Path(tempfile.gettempdir()).glob("apricot-validation-*"))
    assert after == before


def test_runs_without_agent_credentials(monkeypatch):
    token = "ghp_" + "a" * 30
    api_key = "gsk_" + "b" * 30
    monkeypatch.setenv("GITHUB_TOKEN", token)
    monkeypatch.setenv("GROQ_API_KEY", api_key)

    source = (
        "import os\n\n"
        "def test_no_agent_credentials():\n"
        "    assert os.environ.get('GITHUB_TOKEN') is None\n"
        f"    assert os.environ.get('GROQ_API_KEY') != {api_key!r}\n"
    )

    result = validate_generated_tests(source)

    assert result.ok, result.message


def test_redacts_secret_values_from_failure_output(monkeypatch):
    secret = "ghp_" + "c" * 30
    monkeypatch.setenv("GITHUB_TOKEN", secret)

    source = f"def test_leak():\n    raise AssertionError({secret!r})\n"

    result = validate_generated_tests(source)

    assert not result.ok
    assert secret not in result.message
    assert "[redacted]" in result.message


def test_sandbox_hides_repository_metadata():
    source = (
        "from pathlib import Path\n\n"
        "def test_no_repository_metadata():\n"
        "    assert not Path('.git').exists()\n"
        "    assert not Path('.env').exists()\n"
        "    assert not Path('tests/test_generated.py').exists()\n"
    )

    result = validate_generated_tests(source)

    assert result.ok, result.message
