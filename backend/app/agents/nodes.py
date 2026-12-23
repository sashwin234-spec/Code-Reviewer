import json
from langchain_core.messages import HumanMessage, SystemMessage
from app.agents.prompts import (
    BUG_AGENT_PROMPT,
    CRITIC_REVIEWER_PROMPT,
    QUALITY_AGENT_PROMPT,
    SECURITY_AGENT_PROMPT,
)
from app.schemas.review import AgentReviewOutput, FinalReviewReport
import os
from dotenv import load_dotenv
from langchain_groq import ChatGroq

from app.graph.state import ReviewGraphState
from app.tools.static_analyzer import analyze_python_code

# 1. Load GROQ_API_KEY from your .env file
load_dotenv()

# 2. Pick the model name (reads from .env if set, otherwise defaults to openai/gpt-oss-120b)
MODEL_NAME = os.getenv("GROQ_MODEL", "openai/gpt-oss-120b")



def _get_llm(temperature: float = 0.1) -> ChatGroq:
    return ChatGroq(model=MODEL_NAME, temperature=temperature)


def _format_code_with_lines(code: str) -> str:
    """Adds 1-based line numbers so the LLM can cite exact lines."""
    lines = code.splitlines()
    return "\n".join(f"{i}: {line}" for i, line in enumerate(lines, start=1))


def static_analysis_node(state: ReviewGraphState) -> dict:
    """Runs Ruff and Bandit on the submitted code."""
    findings = analyze_python_code(state["code_content"], filename=state["file_path"])
    return {
        "static_issues": findings,
        "raw_issues": findings,
    }
def _run_specialist(state: ReviewGraphState, system_prompt: str, agent_name: str) -> dict:
    """Shared helper that sends code + static findings to one specialist LLM agent."""
    llm = _get_llm().with_structured_output(AgentReviewOutput, method="json_mode")
    numbered_code = _format_code_with_lines(state["code_content"])

    static_summary = "\n".join(
        f"- Line {i.line_number} [{i.agent_source}]: {i.title}"
        for i in state.get("static_issues", [])
    ) or "None"

    schema_json = json.dumps(AgentReviewOutput.model_json_schema(), indent=2)
    user_msg = (
        f"File: `{state['file_path']}`\n\n"
        f"Already detected by static analysis:\n{static_summary}\n\n"
        f"Repository Context:\n{state.get('repo_context') or 'Single-file review'}\n\n"
        f"Code (with line numbers):\n```python\n{numbered_code}\n```\n\n"
        f"Respond ONLY with a valid JSON object matching this exact schema:\n{schema_json}"
    )

    result: AgentReviewOutput = llm.invoke(
        [SystemMessage(content=system_prompt), HumanMessage(content=user_msg)]
    )

    for issue in result.issues:
        issue.agent_source = agent_name
        issue.file_path = state["file_path"]

    return {"raw_issues": result.issues}


def bug_agent_node(state: ReviewGraphState) -> dict:
    return _run_specialist(state, BUG_AGENT_PROMPT, "bug_agent")


def security_agent_node(state: ReviewGraphState) -> dict:
    return _run_specialist(state, SECURITY_AGENT_PROMPT, "security_agent")


def quality_agent_node(state: ReviewGraphState) -> dict:
    return _run_specialist(state, QUALITY_AGENT_PROMPT, "quality_agent")


def critic_reviewer_node(state: ReviewGraphState) -> dict:
    """Synthesizes, deduplicates, and filters all findings into FinalReviewReport."""
    raw_issues = state.get("raw_issues", [])
    if not raw_issues:
        return {
            "final_report": FinalReviewReport(
                approved=True,
                overall_summary="No bugs, security issues, or quality concerns detected.",
                issues=[],
            )
        }

    llm = _get_llm(temperature=0.0).with_structured_output(FinalReviewReport, method="json_mode")
    numbered_code = _format_code_with_lines(state["code_content"])
    serialized_findings = "\n".join(
        f"- [{i.severity.value}] ({i.agent_source}, conf={i.confidence}) "
        f"Line {i.line_number}: {i.title} | {i.description} | Fix: {i.suggested_fix}"
        for i in raw_issues
    )

    schema_json = json.dumps(FinalReviewReport.model_json_schema(), indent=2)
    user_msg = (
        f"File: `{state['file_path']}`\n\n"
        f"Code:\n```python\n{numbered_code}\n```\n\n"
        f"Candidate Findings from Tools & Specialist Agents:\n{serialized_findings}\n\n"
        f"Respond ONLY with a valid JSON object matching this exact schema:\n{schema_json}"
    )
    report: FinalReviewReport = llm.invoke(
        [SystemMessage(content=CRITIC_REVIEWER_PROMPT), HumanMessage(content=user_msg)]
    )
    return {"final_report": report}

