import asyncio
import hashlib
import hmac
import json
import os
import time

import groq
import httpx
from fastapi import BackgroundTasks, Depends, FastAPI, Header, HTTPException, Request
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field
from sqlalchemy.orm import Session

from app.auth import get_current_user, get_optional_user, router as auth_router
from app.database import ReviewHistory, User, get_db, init_db
from app.graph.workflow import review_workflow
from app.schemas.review import FinalReviewReport
from app.services.github_service import (
    fetch_pr_files,
    fetch_repo_files,
    post_pr_comment,
    post_pr_inline_review,
)

app = FastAPI(
    title="Autonomous Code Review Agent API",
    version="0.1.0",
)
init_db()
app.include_router(auth_router)

# Allow frontend (e.g., localhost:3000 or localhost:5173) to call this API
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


class CodeReviewRequest(BaseModel):
    file_path: str = Field(default="snippet.py", description="Filename or path")
    code_content: str = Field(description="Source code to review")
    repo_context: str = Field(default="", description="Optional surrounding repo context")


class RepoReviewRequest(BaseModel):
    repo_url: str = Field(description="Public GitHub repository URL")
    max_files: int = Field(default=5, ge=1, le=20, description="Max source files to scan")
    github_token: str | None = Field(default=None, description="Optional GitHub PAT for higher rate limits")


class FileReviewResult(BaseModel):
    file_path: str
    report: FinalReviewReport


class RepoReviewResponse(BaseModel):
    repo_url: str
    files_scanned: int
    results: list[FileReviewResult]


@app.get("/health")
def health_check():
    return {"status": "ok"}


@app.post("/review", response_model=FinalReviewReport)
def review_code(
    request: CodeReviewRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    if not request.code_content.strip():
        raise HTTPException(status_code=400, detail="code_content cannot be empty")

    result = review_workflow.invoke(
        {
            "file_path": request.file_path,
            "code_content": request.code_content,
            "repo_context": request.repo_context,
            "static_issues": [],
            "raw_issues": [],
            "final_report": None,
        }
    )

    report = result.get("final_report")
    if report is None:
        raise HTTPException(status_code=500, detail="Failed to generate review report")

    if current_user:
        db.add(
            ReviewHistory(
                user_id=current_user.id,
                source_type="snippet",
                target_name=request.file_path or "snippet.py",
                report_json=json.dumps(
                    report.model_dump() if hasattr(report, "model_dump") else report
                ),
            )
        )
        db.commit()

    return report


@app.post("/review-repo", response_model=RepoReviewResponse)
def review_repository(
    request: RepoReviewRequest,
    db: Session = Depends(get_db),
    current_user: User | None = Depends(get_optional_user),
):
    try:
        files = fetch_repo_files(
            repo_url=request.repo_url,
            max_files=request.max_files,
            github_token=os.getenv("GITHUB_TOKEN"),
        )
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
    except httpx.HTTPStatusError as exc:
        raise HTTPException(
            status_code=exc.response.status_code,
            detail=f"GitHub API error: {exc.response.reason_phrase}",
        ) from exc

    if not files:
        raise HTTPException(status_code=404, detail="No supported source files found in this repository")

    results: list[FileReviewResult] = []
    for f in files:
        output = review_workflow.invoke(
            {
                "file_path": f["file_path"],
                "code_content": f["code_content"],
                "repo_context": f"Repository: {request.repo_url}",
                "static_issues": [],
                "raw_issues": [],
                "final_report": None,
            }
        )
        report = output.get("final_report")
        if report is not None:
            results.append(FileReviewResult(file_path=f["file_path"], report=report))

    if current_user and results:
        for item in results:
            db.add(
                ReviewHistory(
                    user_id=current_user.id,
                    source_type="repo",
                    target_name=f"{request.repo_url} — {item.file_path}",
                    report_json=json.dumps(
                        item.report.model_dump()
                        if hasattr(item.report, "model_dump")
                        else item.report
                    ),
                )
            )
        db.commit()

    return RepoReviewResponse(
        repo_url=request.repo_url,
        files_scanned=len(results),
        results=results,
    )


def format_pr_comment(results: list[FileReviewResult]) -> str:
    """Format multi-file review reports into a clean GitHub PR Markdown comment."""
    lines = ["##  Autonomous Code Review Report\n"]
    for item in results:
        status = "✅ Approved" if item.report.approved else "⚠️ Changes Requested"
        lines.append(f"### `{item.file_path}` — {status}")
        lines.append(f"{item.report.overall_summary.strip()}\n")
        if not item.report.issues:
            lines.append("No issues found.\n")
            continue
        for issue in item.report.issues:
            lines.append(
                f"- **[{issue.severity}] {issue.title}** "
                f"(Line {issue.line_number} · `{issue.agent_source}`)\n"
                f"  - {issue.description}"
            )
            if issue.suggested_fix:
                lines.append(f"  ```suggestion\n  {issue.suggested_fix}\n  ```")
        lines.append("")
    return "\n".join(lines)


def build_inline_comments_for_file(file_path: str, report) -> list[dict]:
    comments = []
    issues = report.issues if hasattr(report, "issues") else report.get("issues", [])

    for issue in issues:
        line_num = issue.line_number if hasattr(issue, "line_number") else issue.get("line_number")
        title = issue.title if hasattr(issue, "title") else issue.get("title", "Issue")
        severity = issue.severity if hasattr(issue, "severity") else issue.get("severity", "LOW")
        description = issue.description if hasattr(issue, "description") else issue.get("description", "")
        suggested_fix = issue.suggested_fix if hasattr(issue, "suggested_fix") else issue.get("suggested_fix")
        agent_source = issue.agent_source if hasattr(issue, "agent_source") else issue.get("agent_source", "agent")

        if not line_num or int(line_num) <= 0:
            continue

        body_parts = [
            f"**[{severity}] {title}** *(`{agent_source}`)*",
            "",
            description,
        ]

        if suggested_fix:
            body_parts.extend(
                [
                    "",
                    "```suggestion",
                    suggested_fix.rstrip("\n"),
                    "```",
                ]
            )

        comments.append(
            {
                "path": file_path,
                "line": int(line_num),
                "body": "\n".join(body_parts),
            }
        )

    return comments


def run_pr_review_task(owner: str, repo: str, pr_number: int, head_sha: str) -> None:
    github_token = os.getenv("GITHUB_TOKEN")
    if not github_token:
        print("GITHUB_TOKEN is missing; cannot fetch PR files or post comment.")
        return

    files = fetch_pr_files(
        owner=owner,
        repo=repo,
        pr_number=pr_number,
        head_sha=head_sha,
        max_files=3,
        github_token=github_token,
    )
    if not files:
        print(f"No supported source files changed in {owner}/{repo} PR #{pr_number}.")
        return

    results: list[FileReviewResult] = []
    inline_comments: list[dict] = []

    for idx, f in enumerate(files):
        print(f"[PR #{pr_number}] Scanning [{idx + 1}/{len(files)}]: {f['file_path']}")
        for attempt in range(3):
            try:
                output = review_workflow.invoke(
                    {
                        "file_path": f["file_path"],
                        "code_content": f["code_content"],
                        "repo_context": f"GitHub PR #{pr_number} in {owner}/{repo}",
                        "static_issues": [],
                        "raw_issues": [],
                        "final_report": None,
                    }
                )
                report = output.get("final_report")
                if report is not None:
                    results.append(FileReviewResult(file_path=f["file_path"], report=report))
                    inline_comments.extend(build_inline_comments_for_file(f["file_path"], report))
                break
            except groq.RateLimitError:
                print(f"Rate limit hit on {f['file_path']}, waiting 20s (attempt {attempt + 1}/3)...")
                time.sleep(20)
        if idx < len(files) - 1:
            time.sleep(10)

    if not results:
        return

    summary_body = format_pr_comment(results)

    if inline_comments:
        try:
            asyncio.run(
                post_pr_inline_review(
                    owner=owner,
                    repo=repo,
                    pr_number=pr_number,
                    commit_sha=head_sha,
                    summary_body="###  Autonomous Code Review Report\n\nSee inline suggestions below.",
                    comments=inline_comments,
                    github_token=github_token,
                )
            )
            print(f"Posted inline PR review on {owner}/{repo} PR #{pr_number}.")
            return
        except httpx.HTTPStatusError as exc:
            print(
                f"Inline review failed ({exc.response.status_code}); "
                "falling back to standard PR comment."
            )

    post_pr_comment(owner, repo, pr_number, summary_body, github_token)
    print(f"Posted review comment on {owner}/{repo} PR #{pr_number}.")


@app.post("/webhook/github")
async def github_webhook(
    request: Request,
    background_tasks: BackgroundTasks,
    x_github_event: str | None = Header(default=None),
    x_hub_signature_256: str | None = Header(default=None),
):
    body = await request.body()
    secret = os.getenv("GITHUB_WEBHOOK_SECRET", "")

    if secret:
        if not x_hub_signature_256:
            raise HTTPException(status_code=401, detail="Missing X-Hub-Signature-256 header")
        expected = "sha256=" + hmac.new(secret.encode(), body, hashlib.sha256).hexdigest()
        if not hmac.compare_digest(expected, x_hub_signature_256):
            raise HTTPException(status_code=401, detail="Invalid webhook signature")

    if x_github_event != "pull_request":
        return {"status": "ignored", "event": x_github_event}

    payload = await request.json()
    action = payload.get("action")
    if action not in ("opened", "synchronize", "reopened"):
        return {"status": "ignored", "action": action}

    pr = payload["pull_request"]
    owner = payload["repository"]["owner"]["login"]
    repo = payload["repository"]["name"]
    pr_number = pr["number"]
    head_sha = pr["head"]["sha"]

    background_tasks.add_task(run_pr_review_task, owner, repo, pr_number, head_sha)
    return {"status": "queued", "repo": f"{owner}/{repo}", "pr_number": pr_number}


@app.get("/history")
def get_review_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    rows = (
        db.query(ReviewHistory)
        .filter(ReviewHistory.user_id == current_user.id)
        .order_by(ReviewHistory.created_at.desc())
        .limit(50)
        .all()
    )
    return [
        {
            "id": r.id,
            "source_type": r.source_type,
            "target_name": r.target_name,
            "report": json.loads(r.report_json),
            "created_at": r.created_at.isoformat(),
        }
        for r in rows
    ]


@app.delete("/history/{history_id}")
def delete_review_history_item(
    history_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    row = (
        db.query(ReviewHistory)
        .filter(
            ReviewHistory.id == history_id,
            ReviewHistory.user_id == current_user.id,
        )
        .first()
    )
    if not row:
        raise HTTPException(status_code=404, detail="History item not found")
    db.delete(row)
    db.commit()
    return {"status": "deleted", "id": history_id}