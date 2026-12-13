from types import SimpleNamespace

from agent.github import committer


class FakeRun:
    def __init__(self, staged_returncode=1, fail_on=None):
        self.calls = []
        self.staged_returncode = staged_returncode
        self.fail_on = fail_on

    def __call__(self, command, **kwargs):
        self.calls.append(command)
        if self.fail_on and self.fail_on in command:
            raise RuntimeError("boom")
        if "diff" in command:
            return SimpleNamespace(returncode=self.staged_returncode)
        return SimpleNamespace(returncode=0)


def _set_branch(monkeypatch, branch="feature/tests"):
    monkeypatch.setenv("GITHUB_HEAD_REF", branch)
    monkeypatch.delenv("GITHUB_REF_NAME", raising=False)


def test_skips_without_branch(monkeypatch):
    monkeypatch.delenv("GITHUB_HEAD_REF", raising=False)
    monkeypatch.delenv("GITHUB_REF_NAME", raising=False)
    fake = FakeRun()
    monkeypatch.setattr(committer.subprocess, "run", fake)

    assert committer.commit_tests("tests/generated/test_pr_1.py") is False
    assert fake.calls == []


def test_skips_when_nothing_staged(monkeypatch):
    _set_branch(monkeypatch)
    fake = FakeRun(staged_returncode=0)
    monkeypatch.setattr(committer.subprocess, "run", fake)

    assert committer.commit_tests("tests/generated/test_pr_1.py") is False
    assert not any("commit" in call for call in fake.calls)
    assert not any("push" in call for call in fake.calls)


def test_commits_and_pushes_single_file(monkeypatch):
    _set_branch(monkeypatch)
    fake = FakeRun(staged_returncode=1)
    monkeypatch.setattr(committer.subprocess, "run", fake)

    path = "tests/generated/test_pr_1.py"
    assert committer.commit_tests(path) is True
    assert ["git", "add", path] in fake.calls
    assert ["git", "commit", "-m", "Add AI-generated tests"] in fake.calls
    assert ["git", "push", "origin", "HEAD:feature/tests"] in fake.calls


def test_commit_message_does_not_skip_workflows(monkeypatch):
    _set_branch(monkeypatch)
    fake = FakeRun(staged_returncode=1)
    monkeypatch.setattr(committer.subprocess, "run", fake)

    assert committer.commit_tests("tests/generated/test_pr_1.py") is True
    message = next(call[call.index("-m") + 1] for call in fake.calls if "-m" in call)
    for marker in (
        "[skip ci]",
        "[ci skip]",
        "[no ci]",
        "[skip actions]",
        "[actions skip]",
    ):
        assert marker not in message


def test_returns_false_when_push_fails(monkeypatch):
    _set_branch(monkeypatch)
    fake = FakeRun(staged_returncode=1, fail_on="push")
    monkeypatch.setattr(committer.subprocess, "run", fake)

    assert committer.commit_tests("tests/generated/test_pr_1.py") is False
