from enum import Enum
from typing import List, Optional
from pydantic import BaseModel, Field


class Severity(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    CRITICAL = "CRITICAL"


class Category(str, Enum):
    BUG = "BUG"
    SECURITY = "SECURITY"
    PERFORMANCE = "PERFORMANCE"
    QUALITY = "QUALITY"


class ReviewIssue(BaseModel):
    file_path: str = Field(description="Path of the file containing the issue")
    line_number: int = Field(description="Approximate line number where the issue occurs")
    severity: Severity = Field(description="Severity level of the finding")
    category: Category = Field(description="Type of issue found")
    title: str = Field(description="Short, actionable summary of the issue")
    description: str = Field(description="Clear technical explanation of why this is a problem")
    suggested_fix: Optional[str] = Field(
        default=None, description="Corrected code snippet fixing the issue"
    )
    confidence: float = Field(
        ge=0.0, le=1.0, description="Confidence score from 0.0 to 1.0 that this is a true positive"
    )
    agent_source: str = Field(
        default="unknown", description="Name of the agent or static tool that found this"
    )


class AgentReviewOutput(BaseModel):
    """Structured output returned by each specialist LLM agent."""
    issues: List[ReviewIssue] = Field(default_factory=list)
    summary: str = Field(description="Brief 1-2 sentence overview of findings from this perspective")


class FinalReviewReport(BaseModel):
    """Consolidated report produced by the Reviewer/Critic agent."""
    approved: bool = Field(description="False if any HIGH or CRITICAL issues remain")
    overall_summary: str = Field(description="Executive summary of the pull request review")
    issues: List[ReviewIssue] = Field(default_factory=list)