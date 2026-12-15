from typing import TypedDict, List, Optional

class AgentState(TypedDict):
    task: str
    plan: List[str]
    current_step_index: int
    file_context_summary: str
    completed_steps_summary: List[str]
    generated_code: str
    execution_output: str
    is_step_verified: bool
    verification_feedback: str
    error_history: List[str]
    retry_count: int
    max_retries: int
    total_steps_taken: int
    replan_count: int
    final_report: Optional[str]