"""
Consumption Prediction Agent - LangGraph Orchestration
Coordinates ensemble forecasting with visualization and LLM insights
"""
import os
import pandas as pd
import numpy as np
from typing import TypedDict, Literal, Optional, Dict, Any, List, Callable, Union, Annotated
from langgraph.graph import StateGraph, START, END
from langgraph.prebuilt import ToolExecutor
from langchain_google_genai import ChatGoogleGenerativeAI
import yaml
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')
from pathlib import Path

from src.models.ensemble import EnsembleForecaster
from src.utils.data_loader import DataLoader
from src.utils.evaluator import ModelEvaluator

from dotenv import load_dotenv
load_dotenv()
# ==================== STATE & TYPES ====================

os.environ["GOOGLE_API_KEY"] = os.getenv("GOOGLE_API_KEY", "")
# Define custom types
NodeOutput = Dict[str, Any]
NodeFunction = Callable[[Dict[str, Any]], NodeOutput]
RunnableMap = Dict[str, NodeFunction]

class ConsumptionState(TypedDict):
    """Shared state for consumption prediction workflow"""
    # Config
    plant_id: int
    target_variable: str
    forecast_horizon: int

    # Data
    train_data: Optional[pd.Series]
    test_data: Optional[pd.Series]

    # Models & Results
    ensemble: Optional[EnsembleForecaster]
    predictions: Optional[np.ndarray]
    components: Optional[Dict[str, np.ndarray]]
    metrics: Optional[Dict[str, float]]

    # Outputs
    visualization_paths: List[str]
    llm_analysis: Optional[str]

    # Control
    needs_adjustment: bool
    status: str


# ==================== WORKFLOW NODES ====================

class ConsumptionNodes:
    """Container for workflow node functions"""
    def __init__(self, config: dict):
        """Initialize node functions with config"""
        self.config = config
        self.data_loader = DataLoader(config)
        self.evaluator = ModelEvaluator(config)
        
        # Initialize LLM
        llm_config = config.get('gemini', {})
        self.llm = ChatGoogleGenerativeAI(
            model=llm_config.get('model', 'gemini-2.5-flash'),
            temperature=llm_config.get('temperature', 0),
            convert_system_message_to_human=True
        )

        # Setup visualization directory
        self.viz_dir = Path("outputs/visualizations")
        self.viz_dir.mkdir(parents=True, exist_ok=True)

    def load_data(self, state: ConsumptionState) -> Dict:
        """Load training and test data"""
        print("\n[LOAD] Loading consumption data...")
        data = self.data_loader.load_consumption_data(
            plant_id=state['plant_id'],
            target_variable=state['target_variable']
        )
        return {
            "train_data": data['train'],
            "test_data": data['test'],
            "status": "data_loaded"
        }

    def train_ensemble(self, state: ConsumptionState) -> Dict:
        """Train ensemble model"""
        print("\n[TRAIN] Training ensemble model...")
        ensemble = EnsembleForecaster()
        ensemble.fit(state['train_data'])
        return {"ensemble": ensemble, "status": "trained"}

    def predict(self, state: ConsumptionState) -> Dict:
        """Generate predictions"""
        print("\n[PREDICT] Generating forecasts...")
        predictions, components = state['ensemble'].predict(
            steps=state['forecast_horizon'],
            return_components=True
        )
        return {
            "predictions": predictions,
            "components": components,
            "status": "predicted"
        }

    def evaluate(self, state: ConsumptionState) -> Dict:
        """Evaluate predictions"""
        print("\n[EVALUATE] Computing metrics...")
        metrics = self.evaluator.evaluate_predictions(
            y_true=state['test_data'],
            y_pred=state['predictions']
        )
        needs_adjustment = metrics['mape'] > self.evaluator.target_mape
        return {
            "metrics": metrics,
            "needs_adjustment": needs_adjustment,
            "status": "evaluated"
        }

    def visualize(self, state: ConsumptionState) -> Dict:
        """Create visualizations"""
        print("\n[VISUALIZE] Creating plots...")
        viz_paths = []

        # Save plots...
        # (Implementation omitted for brevity)

        return {"visualization_paths": viz_paths, "status": "visualized"}

    def analyze_with_llm(self, state: ConsumptionState) -> Dict:
        """Get Gemini insights"""
        print("\n[LLM] Requesting Gemini analysis...")
        metrics = state['metrics']
        weights = state['ensemble'].weights
        prompt = f"""Analyze these consumption forecasting results:
        METRICS:
        - MAPE: {metrics['mape']*100:.4f}% (Target: 2%)
        - R²: {metrics['r2']:.4f}
        ENSEMBLE WEIGHTS:
        - ARIMA: {weights['arima']:.3f}
        - Prophet: {weights['prophet']:.3f}
        - LSTM: {weights['lstm']:.3f}
        """
        response = self.llm.invoke(prompt)
        return {"llm_analysis": response.content, "status": "analyzed"}

    def auto_adjust(self, state: ConsumptionState) -> Dict:
        """Auto-adjust ensemble weights"""
        print("\n[AUTO-ADJUST] Reweighting models...")
        state['ensemble'].auto_adjust(
            y_true=state['test_data'],
            y_pred=state['predictions'],
            predictions_by_model=state['components']
        )
        return {"needs_adjustment": False, "status": "adjusted"}


        self.viz_dir = Path("outputs/visualizations")
        self.viz_dir.mkdir(parents=True, exist_ok=True)

    def load_data(self, state: ConsumptionState) -> Dict:
        """Load time series data"""
        print("\n[LOAD_DATA] Loading data...")

        plant_data = self.data_loader.load_time_series_data(return_pandas=True)
        plant1_df, plant2_df = plant_data  # Unpack tuple
        data = plant1_df if state['plant_id'] == 1 else plant2_df
        y = data[state['target_variable']]

        horizon = state['forecast_horizon']
        return {
            "train_data": y[:-horizon],
            "test_data": y[-horizon:],
            "status": "data_loaded"
        }

    def train_ensemble(self, state: ConsumptionState) -> Dict:
        """Train or load ensemble models"""
        print("\n[TRAIN] Preparing ensemble...")

        # Try to load pre-trained model first
        model_path = f"models/plant{state['plant_id']}_{state['target_variable']}"

        try:
            if Path(model_path).exists():
                print(f"[TRAIN] Loading pre-trained model from {model_path}")
                ensemble = EnsembleForecaster.load(model_path)
                return {"ensemble": ensemble, "status": "loaded"}
        except Exception as e:
            print(f"[TRAIN] Could not load model: {e}")

        # If loading fails, train new model
        print("[TRAIN] Training new ensemble...")
        ensemble = state.get('ensemble') or EnsembleForecaster()
        ensemble.fit(state['train_data'], verbose=True)

        # Save for future use
        try:
            ensemble.save(model_path)
        except Exception as e:
            print(f"[TRAIN] Warning: Could not save model: {e}")

        return {"ensemble": ensemble, "status": "trained"}

    def predict(self, state: ConsumptionState) -> Dict:
        """Generate predictions"""
        print("\n[PREDICT] Forecasting...")

        ensemble_pred, components = state['ensemble'].predict(
            state['forecast_horizon'],
            return_components=True
        )

        return {
            "predictions": ensemble_pred,
            "components": components,
            "status": "predicted"
        }

    def evaluate(self, state: ConsumptionState) -> Dict:
        """Evaluate predictions"""
        print("\n[EVALUATE] Calculating metrics...")

        metrics = self.evaluator.evaluate_comprehensive(
            state['test_data'].values,
            state['predictions'],
            model_name="ENSEMBLE"
        )
        self.evaluator.print_metrics(metrics)

        needs_adjustment = metrics['mape'] > self.evaluator.target_mape

        return {
            "metrics": metrics,
            "needs_adjustment": needs_adjustment,
            "status": "evaluated"
        }

    def visualize(self, state: ConsumptionState) -> Dict:
        """Generate visualizations"""
        print("\n[VISUALIZE] Creating plots...")

        viz_paths = []
        y_true = state['test_data']
        y_pred = state['predictions']
        components = state['components']
        pred_dates = y_true.index

        # Plot 1: Forecast vs Actual
        plt.figure(figsize=(14, 6))
        plt.plot(pred_dates, y_true.values, 'o-', label='Actual', linewidth=2)
        plt.plot(pred_dates, y_pred, 's--', label='Forecast', linewidth=2)
        plt.title(f'Plant {state["plant_id"]} - {state["target_variable"]} Forecast')
        plt.xlabel('Date')
        plt.ylabel(state['target_variable'].capitalize())
        plt.legend()
        plt.grid(alpha=0.3)
        plt.xticks(rotation=45)
        plt.tight_layout()

        path1 = self.viz_dir / "forecast_vs_actual.png"
        plt.savefig(path1, dpi=300)
        plt.close()
        viz_paths.append(str(path1))

        # Plot 2: Model Comparison
        plt.figure(figsize=(14, 7))
        plt.plot(pred_dates, y_true.values, 'k-', label='Actual', linewidth=3, alpha=0.7)
        plt.plot(pred_dates, components['arima'], '--', label='ARIMA')
        plt.plot(pred_dates, components['prophet'], '--', label='Prophet')
        plt.plot(pred_dates, components['lstm'], '--', label='LSTM')
        plt.plot(pred_dates, components['ensemble'], 's-', label='Ensemble', linewidth=2.5)
        plt.title('Model Comparison')
        plt.xlabel('Date')
        plt.ylabel(state['target_variable'].capitalize())
        plt.legend()
        plt.grid(alpha=0.3)
        plt.xticks(rotation=45)
        plt.tight_layout()

        path2 = self.viz_dir / "model_comparison.png"
        plt.savefig(path2, dpi=300)
        plt.close()
        viz_paths.append(str(path2))

        # Plot 3: Metrics Dashboard
        metrics = state['metrics']
        fig, axes = plt.subplots(2, 2, figsize=(12, 10))

        mape_value = metrics['mape'] * 100
        target = self.evaluator.target_mape * 100
        color = 'green' if mape_value < target else 'red'

        axes[0, 0].bar(['MAPE'], [mape_value], color=color, alpha=0.7)
        axes[0, 0].axhline(target, color='orange', linestyle='--', label=f'Target: {target}%')
        axes[0, 0].set_ylabel('MAPE (%)')
        axes[0, 0].set_title('Mean Absolute Percentage Error')
        axes[0, 0].legend()

        axes[0, 1].bar(['MAE'], [metrics['mae']], color='steelblue', alpha=0.7)
        axes[0, 1].set_title('Mean Absolute Error')

        axes[1, 0].bar(['RMSE'], [metrics['rmse']], color='coral', alpha=0.7)
        axes[1, 0].set_title('Root Mean Squared Error')

        axes[1, 1].bar(['R²'], [metrics['r2']], color='purple', alpha=0.7)
        axes[1, 1].set_title('R² Score')
        axes[1, 1].set_ylim([0, 1])

        plt.tight_layout()
        path3 = self.viz_dir / "metrics_dashboard.png"
        plt.savefig(path3, dpi=300)
        plt.close()
        viz_paths.append(str(path3))

        print(f"[VISUALIZE] Saved {len(viz_paths)} plots")

        return {"visualization_paths": viz_paths, "status": "visualized"}

    def analyze_with_llm(self, state: ConsumptionState) -> Dict:
        """Get Gemini insights"""
        print("\n[LLM] Requesting Gemini analysis...")

        metrics = state['metrics']
        weights = state['ensemble'].weights

        prompt = f"""Analyze these consumption forecasting results for Gate Group:

METRICS:
- MAPE: {metrics['mape']*100:.4f}% (Target: 2%)
- R²: {metrics['r2']:.4f}

ENSEMBLE WEIGHTS:
- ARIMA: {weights['arima']:.3f}
- Prophet: {weights['prophet']:.3f}
- LSTM: {weights['lstm']:.3f}

Questions:
1. Does it meet the 2% target?
2. Which model contributes most?
3. Recommendations for improvement?

Provide concise analysis (3-4 sentences)."""

        response = self.llm.invoke(prompt)
        analysis = response.content

        print(f"\n{'='*80}\n[GEMINI]\n{'='*80}\n{analysis}\n{'='*80}\n")

        return {"llm_analysis": analysis, "status": "analyzed"}

    def auto_adjust(self, state: ConsumptionState) -> Dict:
        """Auto-adjust ensemble"""
        print("\n[AUTO-ADJUST] Reweighting models...")

        state['ensemble'].auto_adjust(
            y_true=state['test_data'],
            y_pred=state['predictions'],
            predictions_by_model={
                'arima': state['components']['arima'],
                'prophet': state['components']['prophet'],
                'lstm': state['components']['lstm']
            }
        )

        return {"needs_adjustment": False, "status": "adjusted"}


# ==================== AGENT CLASS ====================

class ConsumptionPredictionAgent:
    """LangGraph agent for consumption forecasting"""

    def __init__(self, config_path: str = "config/config.yaml"):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

        self.nodes = ConsumptionNodes(self.config)
        self.graph = build_consumption_graph(self.nodes)

    def run(self, plant_id: int, target_variable: str = 'flights',
            forecast_horizon: int = 30) -> ConsumptionState:
        """Execute prediction workflow"""

        print(f"\n{'='*80}")
        print(f"[AGENT] Plant {plant_id} | {target_variable} | Horizon: {forecast_horizon}")
        print(f"{'='*80}")

        initial_state = ConsumptionState(
            plant_id=plant_id,
            target_variable=target_variable,
            forecast_horizon=forecast_horizon,
            train_data=None,
            test_data=None,
            ensemble=None,
            predictions=None,
            components=None,
            metrics=None,
            visualization_paths=[],
            llm_analysis=None,
            needs_adjustment=False,
            status="initialized"
        )

        final_state = self.graph.invoke(initial_state)

        print(f"\n{'='*80}")
        print(f"[AGENT] Complete | Status: {final_state['status']}")
        print(f"{'='*80}\n")

        return final_state


# ==================== GRAPH CONSTRUCTION ====================

def should_adjust(state: ConsumptionState) -> str:
    """Route: Check if adjustment needed"""
    return "auto_adjust" if state.get('needs_adjustment', False) else "end"


def create_node_runnable(func: NodeFunction) -> Callable:
    """Create a runnable node that properly merges state"""
    def run_node(state: ConsumptionState) -> ConsumptionState:
        # Execute node function and merge its output with existing state
        output = func(state)
        return {**state, **output}
    return run_node

def build_consumption_graph(config: Optional[dict] = None) -> StateGraph:
    """
    Build LangGraph workflow

    Flow:
    START -> load_data -> train -> predict -> evaluate -> visualize -> llm -> [adjust?] -> END
    """
    # Initialize nodes
    nodes = ConsumptionNodes(config or {})
    
    # Create graph
    workflow = StateGraph(ConsumptionState)

    # Wrap node functions to handle state properly
    runnables = {
        "load_data": create_node_runnable(nodes.load_data),
        "train": create_node_runnable(nodes.train_ensemble),
        "predict": create_node_runnable(nodes.predict),
        "evaluate": create_node_runnable(nodes.evaluate),
        "visualize": create_node_runnable(nodes.visualize),
        "llm": create_node_runnable(nodes.analyze_with_llm),
        "auto_adjust": create_node_runnable(nodes.auto_adjust)
    }

    # Register nodes
    for name, runnable in runnables.items():
        workflow.add_node(name, runnable)

    # Build workflow graph
    workflow.add_edge(START, "load_data")
    workflow.add_edge("load_data", "train")
    workflow.add_edge("train", "predict") 
    workflow.add_edge("predict", "evaluate")
    workflow.add_edge("evaluate", "visualize")
    workflow.add_edge("visualize", "llm")

    # Add conditional routing
    workflow.add_conditional_edges(
        "llm",
        should_adjust,
        {
            "auto_adjust": "auto_adjust",
            "end": END
        }
    )

    # Add feedback loop for retraining
    workflow.add_edge("auto_adjust", "train")

    # Compile and return
    return workflow.compile()
