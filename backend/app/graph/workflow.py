from langgraph.graph import END, START, StateGraph
from app.agents.nodes import(
    bug_agent_node,
    critic_reviewer_node,
    quality_agent_node,
    security_agent_node,
    static_analysis_node,
)
from app.graph.state import ReviewGraphState

def build_review_graph():
    graph = StateGraph(ReviewGraphState)
    graph.add_node("static_analysis",static_analysis_node)
    graph.add_node("bug_agent",bug_agent_node)
    graph.add_node("security_agent",security_agent_node)
    graph.add_node("quality_agent", quality_agent_node)
    graph.add_node("critic_reviewer",critic_reviewer_node)
    graph.add_edge(START,"static_analysis")
    graph.add_edge("static_analysis","bug_agent")
    graph.add_edge("static_analysis","security_agent")
    graph.add_edge("static_analysis","quality_agent")
    graph.add_edge(["bug_agent","security_agent","quality_agent"],"critic_reviewer")
    graph.add_edge("critic_reviewer",END)
    return graph.compile()
review_workflow = build_review_graph()