import json
import os
import subprocess
import sys
import tempfile
from typing import List

from app.schemas.review import Category, ReviewIssue, Severity


def _map_bandit_severity(bandit_sev: str) -> Severity:
    mapping = {
        "LOW": Severity.LOW,
        "MEDIUM": Severity.MEDIUM,
        "HIGH": Severity.HIGH,
    }
    return mapping.get(bandit_sev.upper(), Severity.MEDIUM)


def run_ruff(file_path: str, display_path: str) -> List[ReviewIssue]:
    """Run Ruff linter on a Python file and convert findings to ReviewIssue objects."""
    issues: List[ReviewIssue] = []
    try:
        result = subprocess.run(
            [sys.executable, "-m", "ruff", "check", "--output-format=json", file_path],
            capture_output=True,
            text=True,
            check=False,
        )
        if not result.stdout.strip():
            return issues

        raw_findings = json.loads(result.stdout)
        for item in raw_findings:
            code = item.get("code", "RUFF")
            message = item.get("message", "Linting issue detected")
            line = item.get("location", {}).get("row", 1)
            is_critical_bug = code.startswith("E9") or code in {"F821", "F823"}

            issues.append(
                ReviewIssue(
                    file_path=display_path,
                    line_number=line,
                    severity=Severity.HIGH if is_critical_bug else Severity.LOW,
                    category=Category.BUG if is_critical_bug else Category.QUALITY,
                    title=f"[{code}] {message}",
                    description=f"Ruff static analyzer flagged rule `{code}`: {message}.",
                    suggested_fix=None,
                    confidence=1.0,
                    agent_source="ruff",
                )
            )
    except Exception as e:
        print(f"[StaticAnalyzer] Ruff execution warning: {e}")

    return issues


def run_bandit(file_path: str, display_path: str) -> List[ReviewIssue]:
    """Run Bandit security scanner on a Python file and convert findings to ReviewIssue objects."""
    issues: List[ReviewIssue] = []
    try:
        result = subprocess.run(
            [sys.executable, "-m", "bandit", "-f", "json", "-q", file_path],
            capture_output=True,
            text=True,
            check=False,
        )
        if not result.stdout.strip():
            return issues

        data = json.loads(result.stdout)
        for item in data.get("results", []):
            test_id = item.get("test_id", "B000")
            test_name = item.get("test_name", "security_issue")
            issue_text = item.get("issue_text", "Potential security vulnerability")
            line = item.get("line_number", 1)
            sev = _map_bandit_severity(item.get("issue_severity", "MEDIUM"))

            issues.append(
                ReviewIssue(
                    file_path=display_path,
                    line_number=line,
                    severity=sev,
                    category=Category.SECURITY,
                    title=f"[{test_id}: {test_name}] {issue_text}",
                    description=(
                        f"Bandit security scan detected `{test_name}` ({test_id}) "
                        f"with {item.get('issue_confidence', 'MEDIUM')} confidence."
                    ),
                    suggested_fix=None,
                    confidence=0.95,
                    agent_source="bandit",
                )
            )
    except Exception as e:
        print(f"[StaticAnalyzer] Bandit execution warning: {e}")

    return issues


def analyze_python_code(code: str, filename: str = "snippet.py") -> List[ReviewIssue]:
    """Writes code to a temp file, runs Ruff + Bandit, and returns unified ReviewIssues."""
    if not filename.endswith(".py"):
        return []

    tmp_path = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w", suffix=".py", delete=False, encoding="utf-8"
        ) as tmp:
            tmp.write(code)
            tmp_path = tmp.name

        ruff_issues = run_ruff(tmp_path, filename)
        bandit_issues = run_bandit(tmp_path, filename)
        return ruff_issues + bandit_issues
    finally:
        if tmp_path and os.path.exists(tmp_path):
            os.remove(tmp_path)
    