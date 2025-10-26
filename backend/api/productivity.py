"""
Productivity Agent API - Simplified Integration
Uses LangGraph agent from Gate_group for productivity analysis
"""

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict
import sys
from pathlib import Path

router = APIRouter()

# Add Gate_group to path
GATE_GROUP_PATH = Path(__file__).parent.parent.parent / "Gate_group"
sys.path.insert(0, str(GATE_GROUP_PATH))

# Try to import productivity agent
try:
    from productivity_agent import ProductivityNodes, build_productivity_graph, ProductivityState
    import yaml
    PRODUCTIVITY_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ Warning: Productivity agent not available: {e}")
    PRODUCTIVITY_AVAILABLE = False


class ProductivityWorkflowWrapper:
    """Wrapper to simplify productivity agent usage"""

    def __init__(self):
        # Load config
        config_path = GATE_GROUP_PATH / "config" / "config.yaml"
        try:
            with open(config_path, 'r') as f:
                self.config = yaml.safe_load(f)
        except FileNotFoundError:
            print("⚠️ Config not found, using defaults")
            self.config = {
                'gemini': {'model': 'gemini-1.5-flash', 'temperature': 0.3}
            }

        # Initialize nodes and graph
        self.nodes = ProductivityNodes(self.config)
        self.graph = build_productivity_graph(self.nodes)
        self.current_state = None

    def run_full_pipeline(self):
        """Run the complete productivity analysis pipeline"""
        initial_state = {
            "drawers_df": None,
            "model": None,
            "predictions": None,
            "statistics": None,
            "llm_analysis": None,
            "chart_json": None,
            "status": "init",
            "messages": []
        }

        # Run graph
        self.current_state = self.graph.invoke(initial_state)
        return self.current_state

    def chat(self, question: str):
        """Chat with the agent about the analysis"""
        if self.current_state is None:
            raise ValueError("No analysis context. Run full pipeline first.")

        from langchain_core.messages import HumanMessage

        # Add user question to messages
        updated_state = self.current_state.copy()
        updated_state['messages'].append(HumanMessage(content=question))

        # Run chat node
        result = self.graph.invoke(updated_state)

        # Extract last message
        if result.get('messages'):
            last_msg = result['messages'][-1]
            return last_msg.content if hasattr(last_msg, 'content') else str(last_msg)

        return "No response available"


class ProductivityAnalysisRequest(BaseModel):
    """Request for productivity analysis"""
    num_drawers: Optional[int] = 10
    include_charts: bool = True


class ProductivityAnalysisResponse(BaseModel):
    """Response with productivity analysis"""
    analysis: str
    statistics: Dict
    chart_data: Optional[Dict] = None
    status: str


class ProductivityChatRequest(BaseModel):
    """Request for chatting with productivity agent"""
    question: str


class ProductivityChatResponse(BaseModel):
    """Response from productivity chat"""
    answer: str


# Global workflow instance
_workflow = None


def get_workflow():
    """Lazy initialization of workflow"""
    global _workflow
    if _workflow is None and PRODUCTIVITY_AVAILABLE:
        try:
            _workflow = ProductivityWorkflowWrapper()
            print("[PRODUCTIVITY] Workflow initialized successfully")
        except Exception as e:
            print(f"[PRODUCTIVITY] Error initializing workflow: {e}")
            import traceback
            traceback.print_exc()
            return None
    return _workflow


@router.post("/analyze", response_model=ProductivityAnalysisResponse)
async def analyze_productivity(request: ProductivityAnalysisRequest):
    """
    Run productivity analysis using LangGraph agent

    This endpoint:
    1. Loads drawer data
    2. Trains/loads productivity model
    3. Generates predictions
    4. Creates LLM analysis
    5. Generates chart data
    """
    if not PRODUCTIVITY_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Productivity agent not available. Check Gate_group dependencies."
        )

    try:
        workflow = get_workflow()
        if workflow is None:
            raise HTTPException(
                status_code=503,
                detail="Could not initialize productivity workflow"
            )

        # Run the full workflow
        print(f"\n[PRODUCTIVITY API] Running analysis...")
        final_state = workflow.run_full_pipeline()

        # Extract results
        analysis = final_state.get('llm_analysis', 'No analysis available')
        statistics = final_state.get('statistics', {})
        chart_data = None

        if request.include_charts and final_state.get('chart_json'):
            # Convert Pydantic model to dict
            chart_data = final_state['chart_json'].model_dump()

        return ProductivityAnalysisResponse(
            analysis=analysis,
            statistics=statistics,
            chart_data=chart_data,
            status=final_state.get('status', 'complete')
        )

    except FileNotFoundError as e:
        raise HTTPException(
            status_code=404,
            detail=f"Required data files not found: {str(e)}"
        )
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Productivity analysis error: {str(e)}"
        )


@router.post("/chat", response_model=ProductivityChatResponse)
async def chat_productivity(request: ProductivityChatRequest):
    """
    Chat with productivity agent about previous analysis

    Note: Requires running /analyze first to have context
    """
    if not PRODUCTIVITY_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Productivity agent not available"
        )

    try:
        workflow = get_workflow()
        if workflow is None:
            raise HTTPException(
                status_code=503,
                detail="Could not initialize productivity workflow"
            )

        # Check if analysis has been run
        if not hasattr(workflow, 'current_state') or workflow.current_state is None:
            raise HTTPException(
                status_code=400,
                detail="No analysis context available. Run /analyze first."
            )

        # Chat with the agent
        response = workflow.chat(request.question)

        return ProductivityChatResponse(
            answer=response
        )

    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail=f"Chat error: {str(e)}"
        )


@router.get("/status")
async def get_productivity_status():
    """Check if productivity agent is available"""
    return {
        "available": PRODUCTIVITY_AVAILABLE,
        "workflow_initialized": _workflow is not None,
        "gate_group_path": str(GATE_GROUP_PATH)
    }
