import operator
from typing import Annotated, List, Optional, TypedDict

from app.schemas.review import FinalReviewReport, ReviewIssue


class ReviewGraphState(TypedDict):
    file_path: str
    code_content: str
    repo_context: str
    static_issues: List[ReviewIssue]
    # operator.add lets parallel agents safely append their issues into one list
    raw_issues: Annotated[List[ReviewIssue], operator.add]
    final_report: Optional[FinalReviewReport]