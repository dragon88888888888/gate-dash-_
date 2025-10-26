"""
Model Evaluation Module
Tracks performance against 2% MAPE target
"""

import numpy as np
import pandas as pd
from typing import Dict, List
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

class ModelEvaluator:
    """Evaluates forecasting model performance"""

    def __init__(self, target_mape: float = 0.02):
        self.target_mape = target_mape  # 2% error target
        self.performance_history = []

    def calculate_mape(self, y_true: np.ndarray, y_pred: np.ndarray) -> float:
        """
        Calculate Mean Absolute Percentage Error
        Target: MAPE < 2%
        """
        # Avoid division by zero
        mask = y_true != 0
        mape = np.mean(np.abs((y_true[mask] - y_pred[mask]) / y_true[mask]))
        return mape

    def calculate_mae(self, y_true: np.ndarray, y_pred: np.ndarray) -> float:
        """Calculate Mean Absolute Error"""
        return mean_absolute_error(y_true, y_pred)

    def calculate_rmse(self, y_true: np.ndarray, y_pred: np.ndarray) -> float:
        """Calculate Root Mean Squared Error"""
        return np.sqrt(mean_squared_error(y_true, y_pred))

    def calculate_smape(self, y_true: np.ndarray, y_pred: np.ndarray) -> float:
        """
        Calculate Symmetric Mean Absolute Percentage Error
        More robust than MAPE
        """
        numerator = np.abs(y_pred - y_true)
        denominator = (np.abs(y_true) + np.abs(y_pred)) / 2
        return np.mean(numerator / denominator)

    def evaluate_comprehensive(
        self,
        y_true: np.ndarray,
        y_pred: np.ndarray,
        model_name: str = "Model"
    ) -> Dict[str, float]:
        """
        Comprehensive evaluation with all metrics
        """
        metrics = {
            'model': model_name,
            'mape': self.calculate_mape(y_true, y_pred),
            'smape': self.calculate_smape(y_true, y_pred),
            'mae': self.calculate_mae(y_true, y_pred),
            'rmse': self.calculate_rmse(y_true, y_pred),
            'r2': r2_score(y_true, y_pred)
        }

        # Check if target is met
        metrics['target_met'] = metrics['mape'] <= self.target_mape

        # Store in history
        self.performance_history.append(metrics)

        return metrics

    def print_metrics(self, metrics: Dict[str, float]):
        """Pretty print evaluation metrics"""
        print("\n" + "="*60)
        print(f"[MODEL] {metrics['model']}")
        print("="*60)
        print(f"  MAPE:  {metrics['mape']:.4f} ({metrics['mape']*100:.2f}%)")
        print(f"  SMAPE: {metrics['smape']:.4f} ({metrics['smape']*100:.2f}%)")
        print(f"  MAE:   {metrics['mae']:.2f}")
        print(f"  RMSE:  {metrics['rmse']:.2f}")
        print(f"  R2:    {metrics['r2']:.4f}")
        print("-"*60)

        if metrics['target_met']:
            print("  [OK] TARGET MET: MAPE < 2%")
        else:
            error_gap = (metrics['mape'] - self.target_mape) * 100
            print(f"  [FAIL] TARGET NOT MET: Need {error_gap:.2f}% improvement")
        print("="*60 + "\n")

    def needs_retraining(self, recent_window: int = 7) -> bool:
        """
        Determine if model needs retraining based on recent performance
        """
        if len(self.performance_history) < recent_window:
            return False

        recent_mapes = [h['mape'] for h in self.performance_history[-recent_window:]]
        avg_recent_mape = np.mean(recent_mapes)

        return avg_recent_mape > self.target_mape

    def get_best_model(self) -> Dict[str, float]:
        """Return the best performing model from history"""
        if not self.performance_history:
            return None

        return min(self.performance_history, key=lambda x: x['mape'])

    def compare_models(self, results: List[Dict[str, float]]) -> pd.DataFrame:
        """
        Compare multiple models side-by-side
        """
        df = pd.DataFrame(results)
        df = df.sort_values('mape')

        print("\n" + "="*80)
        print("[INFO] MODEL COMPARISON")
        print("="*80)
        print(df.to_string(index=False))
        print("="*80 + "\n")

        return df
