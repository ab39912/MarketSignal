
"""
MarketSignal Agent V2

Stateful LangGraph workflow:

PLAN -> EXECUTE -> VERIFY
            ^         |
            |         |
            +--RETRY--+
                      |
                   FINALIZE

Features:
- Structured research planning
- Multiple financial and SEC research tools
- Shared execution state
- Basic financial and citation verification
- Bounded retries for failed tasks
- Execution trace
- Separate execution and coverage status
"""

import logging
import math
import re

from datetime import date
from typing import TypedDict

from fastapi import APIRouter, HTTPException

from langgraph.graph import StateGraph, START, END

from backend.agent import (
    AgentRequest,
    generate_agent_plan,
    execute_financial_task,
    execute_research_task,
)


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/agent/v2",
    tags=["MarketSignal Agent V2"],
)

MAX_ATTEMPTS = 2

COMPANY_NAMES = {
    "AAPL": "Apple",
    "MSFT": "Microsoft",
    "AMZN": "Amazon",
    "GOOGL": "Alphabet",
    "NVDA": "NVIDIA",
}


# ----------------------------------------------------
# Shared agent state
# ----------------------------------------------------

class AgentState(TypedDict, total=False):

    question: str

    plan: dict

    route: str

    tasks: list[dict]

    results: dict[int, dict]

    attempts: dict[int, int]

    pending: list[int]

    checks: list[dict]

    trace: list[dict]

    output: dict


# ----------------------------------------------------
# Node 1: Plan research
# ----------------------------------------------------

def plan_node(state: AgentState) -> dict:

    plan = generate_agent_plan(
        state["question"]
    )

    tasks = []

    task_id = 1

    # Financial SQL tasks.

    for question in plan.financial_questions:

        tasks.append({
            "taskId": task_id,
            "tool": "financial_sql",
            "question": question,
        })

        task_id += 1

    # SEC research tasks.

    for ticker in plan.research_tickers:

        company_name = COMPANY_NAMES[ticker]

        # Preserve company context in semantic search.

        research_question = (
            f"For {company_name} ({ticker}): "
            f"{plan.research_question}"
        )

        tasks.append({
            "taskId": task_id,
            "tool": "sec_rag",
            "ticker": ticker,
            "question": research_question,
        })

        task_id += 1

    has_financial = bool(
        plan.financial_questions
    )

    has_research = bool(
        plan.research_tickers
    )

    if has_financial and has_research:

        route = "mixed"

    elif has_financial:

        route = "financial"

    elif has_research:

        route = "research"

    else:

        route = "unsupported"

    return {
        "plan": plan.model_dump(),

        "route": route,

        "tasks": tasks,

        "results": {},

        "attempts": {},

        "pending": [
            task["taskId"]
            for task in tasks
        ],

        "checks": [],

        "trace": [
            {
                "stage": "plan",
                "route": route,
                "taskCount": len(tasks),
                "message": (
                    f"Created {len(tasks)} "
                    "research tasks."
                ),
            }
        ],
    }


# ----------------------------------------------------
# Node 2: Execute pending tasks
# ----------------------------------------------------

def execute_node(state: AgentState) -> dict:

    results = dict(state["results"])

    attempts = dict(state["attempts"])

    trace = list(state["trace"])

    pending = set(state["pending"])

    for task in state["tasks"]:

        task_id = task["taskId"]

        if task_id not in pending:

            continue

        attempts[task_id] = (
            attempts.get(task_id, 0) + 1
        )

        try:

            if task["tool"] == "financial_sql":

                result = execute_financial_task(
                    task_id,
                    task["question"],
                )

            elif task["tool"] == "sec_rag":

                result = execute_research_task(
                    task_id,
                    task["ticker"],
                    task["question"],
                )

            else:

                raise ValueError(
                    "Unknown research tool."
                )

        except Exception:

            logger.exception(
                "Agent V2 task %s failed",
                task_id,
            )

            result = {
                "taskId": task_id,
                "tool": task["tool"],
                "question": task["question"],
                "status": "error",
                "message": "Tool execution failed.",
            }

        # A retry replaces the failed result.
        # Successful tasks are not executed again.

        results[task_id] = result

        trace.append({
            "stage": "execute",
            "taskId": task_id,
            "tool": task["tool"],
            "attempt": attempts[task_id],
            "status": result.get(
                "status",
                "error",
            ),
        })

    return {
        "results": results,
        "attempts": attempts,
        "pending": [],
        "trace": trace,
    }


# ----------------------------------------------------
# Financial verification
# ----------------------------------------------------

def verify_financial_result(
    result: dict,
) -> tuple[str, str]:

    payload = result.get("result", {})

    records = payload.get("records", [])

    plan = payload.get("queryPlan", {})

    if not isinstance(records, list):

        return (
            "retry",
            "Invalid financial records.",
        )

    if payload.get("recordCount") != len(records):

        return (
            "retry",
            "Financial record count mismatch.",
        )

    if not records:

        return (
            "incomplete",
            "No financial records were returned.",
        )

    expected_tickers = set(
        plan.get("tickers", [])
    )

    if not expected_tickers:

        return (
            "retry",
            "Missing financial query plan.",
        )

    expected_periods = plan.get("periods")

    if (
        not isinstance(expected_periods, int)
        or not 1 <= expected_periods <= 5
    ):

        return (
            "retry",
            "Invalid requested period count.",
        )

    actual_tickers = {
        record.get("ticker")
        for record in records
    }

    if not actual_tickers.issubset(
        expected_tickers
    ):

        return (
            "retry",
            "Unexpected company in financial data.",
        )

    seen = set()

    counts = {}

    for record in records:

        ticker = record.get("ticker")

        period = record.get("periodEnd")

        value = record.get("metricValue")

        try:

            date.fromisoformat(period)

        except (TypeError, ValueError):

            return (
                "retry",
                "Invalid financial reporting date.",
            )

        if (
            not isinstance(value, (int, float))
            or isinstance(value, bool)
            or not math.isfinite(value)
        ):

            return (
                "retry",
                "Invalid financial metric value.",
            )

        key = (ticker, period)

        if key in seen:

            return (
                "retry",
                "Duplicate financial reporting period.",
            )

        seen.add(key)

        counts[ticker] = (
            counts.get(ticker, 0) + 1
        )

        if not record.get("sourceAccession"):

            return (
                "incomplete",
                "Missing SEC financial source.",
            )

        growth = record.get("growthPct")

        if growth is not None and (
            not isinstance(growth, (int, float))
            or not math.isfinite(growth)
        ):

            return (
                "retry",
                "Invalid annual growth value.",
            )

    if actual_tickers != expected_tickers:

        return (
            "incomplete",
            "Some requested companies have no data.",
        )

    if any(
        count > expected_periods
        for count in counts.values()
    ):

        return (
            "retry",
            "Returned too many reporting periods.",
        )

    if any(
        count < expected_periods
        for count in counts.values()
    ):

        return (
            "incomplete",
            "Some requested annual periods "
            "are unavailable.",
        )

    return (
        "passed",
        "Financial records passed structural "
        "and coverage checks.",
    )


# ----------------------------------------------------
# SEC research verification
# ----------------------------------------------------

def verify_research_result(
    result: dict,
) -> tuple[str, str]:

    payload = result.get("result", {})

    answer = payload.get("answer")

    sources = payload.get("sources", [])

    ticker = result.get("ticker")

    if not isinstance(answer, str) or not answer.strip():

        return (
            "retry",
            "Missing research answer.",
        )

    if not isinstance(sources, list):

        return (
            "retry",
            "Invalid research sources.",
        )

    if payload.get("sourceCount") != len(sources):

        return (
            "retry",
            "Research source count mismatch.",
        )

    if not sources:

        return (
            "incomplete",
            "No SEC filing evidence was retrieved.",
        )

    source_ids = set()

    for source in sources:

        if source.get("ticker") != ticker:

            return (
                "retry",
                "SEC source company mismatch.",
            )

        citation_id = source.get("citationId")

        if (
            not isinstance(citation_id, int)
            or citation_id in source_ids
        ):

            return (
                "retry",
                "Invalid SEC citation identifiers.",
            )

        source_ids.add(citation_id)

        if not source.get("accessionNumber"):

            return (
                "retry",
                "Missing SEC filing accession.",
            )

        if not source.get("excerpt"):

            return (
                "retry",
                "Missing retrieved filing passage.",
            )

    # Support both [1] and grouped citations [1, 2].

    referenced_ids = set()

    citation_groups = re.findall(
        r"\[(\d+(?:\s*,\s*\d+)*)\]",
        answer,
    )

    for group in citation_groups:

        for item in group.split(","):

            referenced_ids.add(
                int(item.strip())
            )

    if not referenced_ids.issubset(source_ids):

        return (
            "retry",
            "Answer references an unknown citation.",
        )

    if not referenced_ids:

        return (
            "incomplete",
            "No numbered citations in the answer.",
        )

    return (
        "passed",
        "SEC source metadata and citation "
        "references passed structural checks.",
    )


# ----------------------------------------------------
# Node 3: Verify tool results
# ----------------------------------------------------

def verify_node(state: AgentState) -> dict:

    checks = []

    retry_tasks = []

    trace = list(state["trace"])

    for task in state["tasks"]:

        task_id = task["taskId"]

        result = state["results"].get(
            task_id,
            {},
        )

        tool_status = result.get(
            "status",
            "error",
        )

        if tool_status == "unsupported":

            check_status = "incomplete"

            message = result.get(
                "result",
                {},
            ).get(
                "message",
                "Unsupported research task.",
            )

        elif tool_status != "success":

            check_status = "retry"

            message = "Tool execution failed."

        else:

            try:

                if task["tool"] == "financial_sql":

                    check_status, message = (
                        verify_financial_result(
                            result
                        )
                    )

                else:

                    check_status, message = (
                        verify_research_result(
                            result
                        )
                    )

            except Exception:

                logger.exception(
                    "Verification failed for task %s",
                    task_id,
                )

                check_status = "retry"

                message = (
                    "Unable to validate tool output."
                )

        # Retry only failed or malformed tasks.
        # Do not repeatedly retry missing historical
        # data or unsupported requests.

        if check_status == "retry":

            if state["attempts"].get(
                task_id,
                0,
            ) < MAX_ATTEMPTS:

                retry_tasks.append(task_id)

            else:

                check_status = "failed"

                message += (
                    " Maximum attempts reached."
                )

        checks.append({
            "taskId": task_id,
            "tool": task["tool"],
            "status": check_status,
            "message": message,
            "attempts": state["attempts"].get(
                task_id,
                0,
            ),
        })

    trace.append({
        "stage": "verify",

        "passed": sum(
            check["status"] == "passed"
            for check in checks
        ),

        "retryTaskIds": retry_tasks,
    })

    return {
        "checks": checks,
        "pending": retry_tasks,
        "trace": trace,
    }


# ----------------------------------------------------
# Conditional routing
# ----------------------------------------------------

def decide_next_node(state: AgentState) -> str:

    if state["pending"]:

        return "retry"

    return "finalize"


# ----------------------------------------------------
# Node 4: Finalize
# ----------------------------------------------------

def finalize_node(state: AgentState) -> dict:

    results = [
        state["results"][task["taskId"]]
        for task in state["tasks"]
    ]

    checks = state["checks"]

    task_count = len(state["tasks"])

    completed_tasks = sum(
        result.get("status") == "success"
        for result in results
    )

    verified_tasks = sum(
        check["status"] == "passed"
        for check in checks
    )

    coverage_note = (
        state["plan"]
        .get("limitations", "")
        .strip()
    )

    warnings = []

    if coverage_note:

        warnings.append(coverage_note)

    # Preserve extraction quality warnings.

    for result in results:

        if result.get("tool") != "sec_rag":

            continue

        payload = result.get("result", {})

        if payload.get("requiresReview"):

            warnings.append(
                f"{result.get('ticker')}: "
                "Automatically extracted SEC "
                "passages require review."
            )

    warnings = list(dict.fromkeys(warnings))

    # Separate tool execution from completeness
    # of the research request.

    if task_count == 0:

        execution_status = "not_applicable"

        status = "unsupported"

    elif completed_tasks == task_count:

        execution_status = "complete"

        if (
            verified_tasks == task_count
            and not coverage_note
        ):

            status = "success"

        else:

            status = "partial"

    elif completed_tasks == 0:

        execution_status = "failed"

        if all(
            result.get("status") == "unsupported"
            for result in results
        ):

            status = "unsupported"

        else:

            status = "failed"

    else:

        execution_status = "partial"

        status = "partial"

    trace = list(state["trace"])

    trace.append({
        "stage": "finalize",
        "status": status,
        "executionStatus": execution_status,
        "verifiedTasks": verified_tasks,
    })

    output = {
        "version": "2.0",

        "status": status,

        "executionStatus": execution_status,

        "question": state["question"],

        "route": state["route"],

        "plan": state["plan"],

        "taskCount": task_count,

        "completedTasks": completed_tasks,

        "verifiedTasks": verified_tasks,

        "verification": checks,

        "warnings": warnings,

        "results": results,

        "executionTrace": trace,
    }

    return {
        "output": output,
        "trace": trace,
    }


# ----------------------------------------------------
# Compile the LangGraph workflow
# ----------------------------------------------------

workflow = StateGraph(AgentState)

workflow.add_node(
    "plan",
    plan_node,
)

workflow.add_node(
    "execute",
    execute_node,
)

workflow.add_node(
    "verify",
    verify_node,
)

workflow.add_node(
    "finalize",
    finalize_node,
)

workflow.add_edge(
    START,
    "plan",
)

workflow.add_edge(
    "plan",
    "execute",
)

workflow.add_edge(
    "execute",
    "verify",
)

workflow.add_conditional_edges(
    "verify",
    decide_next_node,
    {
        "retry": "execute",
        "finalize": "finalize",
    },
)

workflow.add_edge(
    "finalize",
    END,
)

agent_graph = workflow.compile()


# ----------------------------------------------------
# Unified Agent V2 API
# ----------------------------------------------------

@router.post("/ask")
def ask_agent_v2(request: AgentRequest):

    question = request.question.strip()

    if len(question) < 3:

        raise HTTPException(
            status_code=422,
            detail="Please enter a valid question.",
        )

    try:

        final_state = agent_graph.invoke(
            {
                "question": question,
            },
            config={
                "recursion_limit": 15,
            },
        )

        return final_state["output"]

    except Exception as exc:

        logger.exception(
            "MarketSignal Agent V2 failed"
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to complete the research "
                "workflow."
            ),
        ) from exc
