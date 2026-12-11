import os
import subprocess


def commit_tests(path: str = "tests/test_generated.py") -> bool:
    """Stage, commit, and push a single generated test file.

    Returns True when a commit was pushed, and False when there was nothing
    to commit or the operation failed.
    """
    try:
        branch = os.getenv("GITHUB_HEAD_REF") or os.getenv("GITHUB_REF_NAME")
        if not branch:
            print("Commit skipped: no branch name available")
            return False

        subprocess.run(["git", "config", "user.name", "github-actions"], check=True)
        subprocess.run(["git", "config", "user.email", "actions@github.com"], check=True)

        subprocess.run(["git", "add", path], check=True)

        staged = subprocess.run(["git", "diff", "--cached", "--quiet"], check=False)
        if staged.returncode == 0:
            print("Commit skipped: no changes staged")
            return False

        subprocess.run(
            ["git", "commit", "-m", "Add AI-generated tests [skip ci]"],
            check=True,
        )
        subprocess.run(["git", "push", "origin", f"HEAD:{branch}"], check=True)

        print(f"Tests pushed to PR branch from {path}")
        return True

    except Exception as e:
        print("Commit Failed", e)
        return False
