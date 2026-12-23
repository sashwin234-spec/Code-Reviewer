import re
from urllib.parse import urlparse
import httpx

ALLOWED_EXTENSIONS = {
    ".py", ".js", ".ts", ".jsx", ".tsx",
    ".java", ".cpp", ".c", ".h", ".go",
    ".rs", ".rb", ".php", ".cs", ".sql",
    ".html", ".css",
}

IGNORED_DIRS = {
    "node_modules", ".git", ".venv", "venv", "__pycache__",
    "dist", "build", "target", ".next", "coverage", ".ruff_cache",
}


def parse_github_url(repo_url: str) -> tuple[str, str]:
    """Extract (owner, repo) from a GitHub repository URL."""
    parsed = urlparse(repo_url.strip().rstrip("/"))
    if parsed.netloc not in ("github.com", "www.github.com"):
        raise ValueError("URL must be a valid github.com repository link")

    parts = [p for p in parsed.path.split("/") if p]
    if len(parts) < 2:
        raise ValueError("URL must include both owner and repository name")

    owner, repo = parts[0], re.sub(r"\.git$", "", parts[1])
    return owner, repo


def should_include_file(path: str) -> bool:
    parts = path.split("/")
    if any(part in IGNORED_DIRS for part in parts):
        return False
    return any(path.lower().endswith(ext) for ext in ALLOWED_EXTENSIONS)


def fetch_repo_files(
    repo_url: str,
    max_files: int = 10,
    max_file_bytes: int = 40_000,
    github_token: str | None = None,
) -> list[dict[str, str]]:
    """Fetch source code files from a public (or token-authenticated) GitHub repo."""
    owner, repo = parse_github_url(repo_url)
    headers = {"Accept": "application/vnd.github+json"}
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    with httpx.Client(timeout=20.0, headers=headers) as client:
        # 1. Get default branch
        repo_resp = client.get(f"https://api.github.com/repos/{owner}/{repo}")
        repo_resp.raise_for_status()
        default_branch = repo_resp.json().get("default_branch", "main")

        # 2. Get full file tree
        tree_resp = client.get(
            f"https://api.github.com/repos/{owner}/{repo}/git/trees/{default_branch}",
            params={"recursive": "1"},
        )
        tree_resp.raise_for_status()
        tree = tree_resp.json().get("tree", [])

        # 3. Filter source code files
        candidates = [
            item
            for item in tree
            if item.get("type") == "blob"
            and should_include_file(item.get("path", ""))
            and item.get("size", 0) <= max_file_bytes
        ]

        # 4. Download raw file contents (capped by max_files)
        files: list[dict[str, str]] = []
        for item in candidates[:max_files]:
            file_path = item["path"]
            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{default_branch}/{file_path}"
            raw_resp = client.get(raw_url)
            if raw_resp.status_code == 200:
                files.append({"file_path": file_path, "code_content": raw_resp.text})

        return files
def fetch_pr_files(
    owner: str,
    repo: str,
    pr_number: int,
    head_sha: str,
    max_files: int = 5,
    max_file_bytes: int = 40_000,
    github_token: str | None = None,
) -> list[dict[str, str]]:
    """Fetch changed source code files from a GitHub Pull Request."""
    headers = {"Accept": "application/vnd.github+json"}
    if github_token:
        headers["Authorization"] = f"Bearer {github_token}"

    with httpx.Client(timeout=20.0, headers=headers) as client:
        resp = client.get(
            f"https://api.github.com/repos/{owner}/{repo}/pulls/{pr_number}/files"
        )
        resp.raise_for_status()
        pr_files = resp.json()

        files: list[dict[str, str]] = []
        for item in pr_files:
            if item.get("status") == "removed":
                continue
            file_path = item.get("filename", "")
            if not should_include_file(file_path):
                continue

            raw_url = f"https://raw.githubusercontent.com/{owner}/{repo}/{head_sha}/{file_path}"
            raw_resp = client.get(raw_url)
            if raw_resp.status_code == 200 and len(raw_resp.text.encode("utf-8")) <= max_file_bytes:
                files.append({"file_path": file_path, "code_content": raw_resp.text})

            if len(files) >= max_files:
                break

        return files


def post_pr_comment(
    owner: str,
    repo: str,
    pr_number: int,
    body: str,
    github_token: str,
) -> None:
    """Post a review comment on a GitHub Pull Request."""
    headers = {
        "Accept": "application/vnd.github+json",
        "Authorization": f"Bearer {github_token}",
    }
    with httpx.Client(timeout=20.0, headers=headers) as client:
        resp = client.post(
            f"https://api.github.com/repos/{owner}/{repo}/issues/{pr_number}/comments",
            json={"body": body},
        )
        resp.raise_for_status()

async def post_pr_inline_review(
    owner: str,
    repo: str,
    pr_number: int,
    commit_sha: str,
    summary_body: str,
    comments: list[dict],
    github_token: str,
) -> dict:
    """
    Posts an inline Pull Request review with GitHub ```suggestion blocks.
    Each item in `comments` should have:
      - "path": str (e.g. "test_review.py")
      - "line": int (line number on the RIGHT side of the diff)
      - "body": str (markdown explanation + optional ```suggestion block)
    """
    url = f"[https://api.github.com/repos/](https://api.github.com/repos/){owner}/{repo}/pulls/{pr_number}/reviews"
    headers = {
        "Authorization": f"Bearer {github_token}",
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
    }
    payload = {
        "commit_id": commit_sha,
        "body": summary_body,
        "event": "COMMENT",
        "comments": [
            {
                "path": c["path"],
                "line": c["line"],
                "side": "RIGHT",
                "body": c["body"],
            }
            for c in comments
        ],
    }

    async with httpx.AsyncClient() as client:
        resp = await client.post(url, headers=headers, json=payload, timeout=30.0)
        resp.raise_for_status()
        return resp.json()