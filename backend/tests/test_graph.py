from app.graph.workflow import review_workflow

TEST_CODE = """ 
def calculate_average(numbers):
    total = sum(numbers)
    return total / len(numbers)
"""
if __name__ == "__main__":
    result = review_workflow.invoke(
        {
            "file_path": "billing/account.py",
            "code_content": TEST_CODE,
            "repo_context": "",
            "static_issues": [],
            "raw_issues": [],
            "final_report": None,
        }
    )

    report = result["final_report"]
    print(f"\nAPPROVED: {report.approved}")
    print(f"SUMMARY: {report.overall_summary}\n")
    for idx, issue in enumerate(report.issues, 1):
        print(
            f"{idx}. [{issue.severity.value}] ({issue.category.value} via {issue.agent_source}) "
            f"Line {issue.line_number}: {issue.title}"
        )
        print(f"   Why: {issue.description}")
        if issue.suggested_fix:
            print(f"Fix:\n{issue.suggested_fix}\n") 