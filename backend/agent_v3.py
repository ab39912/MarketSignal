
"""
MarketSignal Agent V3

Plan -> Execute -> Verify -> Analyze & Synthesize
                  ^   |              |
                  |   |              |
                  Retry           Finalize

Adds financial calculations, chart specifications,
unique evidence references, and a unified report.
"""

import logging

from fastapi import APIRouter, HTTPException

from langgraph.graph import StateGraph, START, END

from backend.agent import AgentRequest

from backend.agent_v2 import (
    AgentState,
    plan_node,
    execute_node,
    verify_node,
    decide_next_node,
    finalize_node,
)

from backend.agent_report import build_report


logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/api/agent/v3",
    tags=["MarketSignal Agent V3"],
)


# ----------------------------------------------------
# Extended agent state
# ----------------------------------------------------

class AgentStateV3(AgentState, total=False):

    report: dict


# ----------------------------------------------------
# Analysis and synthesis node
# ----------------------------------------------------

def report_node(state: AgentStateV3) -> dict:

    report = build_report(state)

    trace = list(state["trace"])

    trace.append({
        "stage": "analyze_and_synthesize",

        "financialTasks": len(
            report["financialAnalysis"]
        ),

        "researchTasks": len(
            report["research"]
        ),

        "chartsGenerated": len(
            report["charts"]
        ),

        "synthesisStatus": report[
            "synthesisStatus"
        ],
    })

    return {
        "report": report,
        "trace": trace,
    }


# ----------------------------------------------------
# Finalize V3 response
# ----------------------------------------------------

def finalize_v3_node(
    state: AgentStateV3,
) -> dict:

    finalized = finalize_node(state)

    output = finalized["output"]

    report = state["report"]

    output["version"] = "3.0"

    output["report"] = report

    output["warnings"] = list(
        dict.fromkeys(
            output.get("warnings", [])
            + report.get("warnings", [])
        )
    )

    # Flag the research as partial when a financial
    # growth calculation could not be reconciled.

    growth_mismatches = sum(
        summary["growthCheckMismatches"]
        for item in report["financialAnalysis"]
        for summary in item["summaries"]
    )

    if (
        growth_mismatches > 0
        and output["status"] == "success"
    ):

        output["status"] = "partial"

    output["analysisStatus"] = {
        "financialTasksAnalyzed": len(
            report["financialAnalysis"]
        ),

        "researchTasksIncluded": len(
            report["research"]
        ),

        "chartsGenerated": len(
            report["charts"]
        ),

        "growthChecksPassed": sum(
            summary["growthChecksPassed"]
            for item in report["financialAnalysis"]
            for summary in item["summaries"]
        ),

        "growthCheckMismatches": (
            growth_mismatches
        ),

        "growthChecksUnavailable": sum(
            summary["growthChecksUnavailable"]
            for item in report["financialAnalysis"]
            for summary in item["summaries"]
        ),

        "synthesisStatus": report[
            "synthesisStatus"
        ],
    }

    trace = finalized["trace"]

    trace[-1]["status"] = output["status"]

    trace[-1]["version"] = "3.0"

    trace[-1]["chartsGenerated"] = len(
        report["charts"]
    )

    output["executionTrace"] = trace

    return {
        "output": output,
        "trace": trace,
    }


# ----------------------------------------------------
# Build Agent V3 graph
# ----------------------------------------------------

workflow = StateGraph(AgentStateV3)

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
    "report",
    report_node,
)

workflow.add_node(
    "finalize",
    finalize_v3_node,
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
        "finalize": "report",
    },
)

workflow.add_edge(
    "report",
    "finalize",
)

workflow.add_edge(
    "finalize",
    END,
)

agent_v3_graph = workflow.compile()


# ----------------------------------------------------
# Agent V3 API endpoint
# ----------------------------------------------------

@router.post("/ask")
def ask_agent_v3(request: AgentRequest):

    question = request.question.strip()

    if len(question) < 3:

        raise HTTPException(
            status_code=422,
            detail="Please enter a valid question.",
        )

    try:

        final_state = agent_v3_graph.invoke(
            {
                "question": question,
            },
            config={
                "recursion_limit": 20,
            },
        )

        return final_state["output"]

    except Exception as exc:

        logger.exception(
            "MarketSignal Agent V3 failed"
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to complete the "
                "financial research report."
            ),
        ) from exc
