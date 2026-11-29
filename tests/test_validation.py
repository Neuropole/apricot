from pathlib import Path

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


def test_removes_temporary_candidate_file():
    validate_generated_tests("def test_ok():\n    assert True\n")

    assert not list(Path("tests").glob("test_apricot_candidate_*.py"))
