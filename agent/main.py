from agent.indexing.parser import get_code_files
from agent.indexing.chunker import chunk_code
from agent.indexing.embedder import get_embeddings
from agent.indexing.vector_store import store_embeddings, query_embeddings
from agent.llm.test_generator import generate_tests
from agent.github.committer import commit_tests
import re
import subprocess , os
from agent.llm.groq_client import generate_review, infer_intent
from agent.github.commenter import post_comment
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

def get_pr_diff():
    try:
        diff = subprocess.check_output(
            ["git", "diff", "HEAD~1", "HEAD"],
            text=True
        )
        return diff
    except Exception as e:
        print("Error getting diff:", e)
        return ""


def build_context():
    files = get_code_files()
    all_chunks = []

    for file in files:
        try:
            with open(file, "r", encoding="utf-8") as f:
                code = f.read()
                chunks = chunk_code(code)
                all_chunks.extend(chunks)
        except:
            continue

    return all_chunks


def main():
    print("Agent started")

    # 1. Get diff
    diff = get_pr_diff()

    if not diff.strip():
        print("No changes found")
        return

    # 2. Build full codebase context
    print("Building context...")
    chunks = build_context()

    # 3. Convert to embeddings
    print("Generating embeddings...")
    embeddings = get_embeddings(chunks)

    # 4. Store embeddings
    print("Storing embeddings...")
    store_embeddings(chunks, embeddings)

    # 5. Convert diff to embedding
    print("Embedding diff...")
    query_embedding = get_embeddings([diff])[0]

    # 6. Retrieve relevant chunks
    print("Retrieving relevant context...")
    relevant_chunks = query_embeddings(query_embedding)

    # 7. Infer intent
    print("Inferring intent...")
    intent = infer_intent(diff)
    if not intent or "error" in intent:
        print("Intent extraction failed, using empty intent")
        intent = {"purpose": "", "properties": [], "edge_cases": []}
    else:
        print("Intent inferred:", intent.get("purpose") or "(no purpose)")

    # 8. Generate review 
    print("Generating review...")
    review = generate_review(diff, context=relevant_chunks)

    # 9. Generate tests
    print("Generating tests...")
    tests = generate_tests(diff, context=relevant_chunks, intent=intent)
    tests_generated = bool(tests.strip()) and not tests.startswith("Error generating tests:")
    if not tests_generated:
        print("Test generation failed, skipping write and commit:", tests)
        test_status = "Test generation failed; nothing was written or committed."
    else:
        _, test_status = save_generated_tests(tests)
        print(test_status)

    # 10. Combine output
    final_output = (
        f"{review}\n\n---\n\n### Suggested Tests\n```bash\n{tests}\n```"
        f"\n\n### Test validation\n{test_status}"
    )

    print("\n FINAL OUTPUT:\n")
    print(final_output)

    # 11. Post comment
    print("Posting comment...")
    post_comment(final_output)

    print("Done")

if __name__ == "__main__":
    main()
