"""
Ensemble Meta-Learner with Self-Adjustment
Combines ARIMA, Prophet, and LSTM with dynamic weighting
Auto-adjusts to maintain MAPE < 2%
"""

import pandas as pd
import numpy as np
from typing import Dict, List, Tuple, Optional, Union
from .time_series import ARIMAForecaster, ProphetForecaster, LSTMForecaster
from ..utils.evaluator import ModelEvaluator
import joblib
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

class EnsembleForecaster:
    """
    Meta-learner that combines multiple forecasting models
    with adaptive weighting based on recent performance

    KEY FEATURE: Self-adjusting to maintain 2% error target
    """

    def __init__(
        self,
        initial_weights: Optional[Dict[str, float]] = None,
        reweight_frequency: int = 7,
        min_history_for_retrain: int = 60,
        target_mape: float = 0.02
    ):
        """
        Args:
            initial_weights: Initial model weights (default: equal)
            reweight_frequency: Days between weight updates
            min_history_for_retrain: Minimum data points before retraining
            target_mape: Target MAPE (2% = 0.02)
        """
        # Base models
        self.arima = ARIMAForecaster(seasonal=True, m=7)
        self.prophet = ProphetForecaster()
        self.lstm = LSTMForecaster(lookback=30, epochs=100)

        # Weights (default: equal)
        self.weights = initial_weights or {
            'arima': 0.33,
            'prophet': 0.33,
            'lstm': 0.34
        }

        # Configuration
        self.reweight_frequency = reweight_frequency
        self.min_history_for_retrain = min_history_for_retrain
        self.evaluator = ModelEvaluator(target_mape=target_mape)

        # Performance tracking
        self.performance_history = {
            'arima': [],
            'prophet': [],
            'lstm': [],
            'ensemble': []
        }

        self.days_since_reweight = 0
        self.days_since_retrain = 0
        self.is_fitted = False

    def fit(self, y: pd.Series, verbose: bool = True) -> 'EnsembleForecaster':
        """
        Fit all base models

        Args:
            y: Time series data (indexed by date)
            verbose: Print training progress
        """
        if verbose:
            print("\n" + "="*80)
            print("[ENSEMBLE] Training all base models...")
            print("="*80)

        # Fit each model
        self.arima.fit(y, verbose=verbose)
        self.prophet.fit(y, verbose=verbose)
        self.lstm.fit(y, verbose=verbose)

        self.is_fitted = True

        if verbose:
            print("[ENSEMBLE] All models trained successfully!")
            print(f"[ENSEMBLE] Current weights: {self.weights}")

        return self

    def predict(self, steps: int, return_components: bool = False) -> Union[np.ndarray, Tuple]:
        """
        Ensemble prediction with weighted average

        Args:
            steps: Number of periods to forecast
            return_components: If True, return individual model predictions

        Returns:
            Weighted ensemble prediction (or tuple with components)
        """
        if not self.is_fitted:
            raise ValueError("Models must be fitted before prediction")

        # Get predictions from each model
        pred_arima = self.arima.predict(steps)
        pred_prophet = self.prophet.predict(steps)
        pred_lstm = self.lstm.predict(steps)

        # Weighted ensemble
        ensemble_pred = (
            self.weights['arima'] * pred_arima +
            self.weights['prophet'] * pred_prophet +
            self.weights['lstm'] * pred_lstm
        )

        if return_components:
            components = {
                'arima': pred_arima,
                'prophet': pred_prophet,
                'lstm': pred_lstm,
                'ensemble': ensemble_pred
            }
            return ensemble_pred, components

        return ensemble_pred

    def auto_adjust(
        self,
        y_true: pd.Series,
        y_pred: np.ndarray,
        predictions_by_model: Dict[str, np.ndarray]
    ) -> bool:
        """
        AUTO-ADJUSTMENT MECHANISM
        Checks performance and triggers retraining/reweighting if needed

        Args:
            y_true: Actual values
            y_pred: Ensemble predictions
            predictions_by_model: Individual model predictions

        Returns:
            True if adjustment was triggered
        """
        # Calculate current error
        current_mape = self.evaluator.calculate_mape(y_true.values, y_pred)

        print(f"\n[AUTO-ADJUST] Current MAPE: {current_mape*100:.4f}%")

        # Store performance
        self.performance_history['ensemble'].append(current_mape)
        for model_name, preds in predictions_by_model.items():
            model_mape = self.evaluator.calculate_mape(y_true.values, preds)
            self.performance_history[model_name].append(model_mape)

        # Check if we exceed target
        if current_mape > self.evaluator.target_mape:
            print(f"[AUTO-ADJUST] WARNING: MAPE {current_mape*100:.2f}% exceeds target 2%!")

            # Strategy 1: Reweight models based on recent performance
            if self.days_since_reweight >= self.reweight_frequency:
                self._reweight_models()
                self.days_since_reweight = 0
                return True

            # Strategy 2: Retrain if performance degrading
            if self.days_since_retrain >= self.min_history_for_retrain:
                print("[AUTO-ADJUST] Triggering model retraining...")
                self.days_since_retrain = 0
                return True

        else:
            print(f"[AUTO-ADJUST] Target met! MAPE {current_mape*100:.4f}% < 2%")

        self.days_since_reweight += 1
        self.days_since_retrain += 1

        return False

    def _reweight_models(self):
        """
        Dynamically adjust model weights based on recent performance
        Better performing models get higher weight
        """
        print("[AUTO-ADJUST] Reweighting models based on recent performance...")

        # Calculate recent MAPE for each model (last N predictions)
        window = min(14, len(self.performance_history['arima']))  # 2 weeks or available

        recent_mapes = {
            'arima': np.mean(self.performance_history['arima'][-window:]),
            'prophet': np.mean(self.performance_history['prophet'][-window:]),
            'lstm': np.mean(self.performance_history['lstm'][-window:])
        }

        # Convert MAPE to weights (inverse relationship: lower MAPE = higher weight)
        # Use softmax for smooth weights
        inv_mapes = {k: 1.0 / (v + 1e-6) for k, v in recent_mapes.items()}
        total = sum(inv_mapes.values())
        new_weights = {k: v / total for k, v in inv_mapes.items()}

        print(f"[AUTO-ADJUST] Old weights: {self.weights}")
        print(f"[AUTO-ADJUST] New weights: {new_weights}")

        self.weights = new_weights

    def evaluate_all_models(
        self,
        y_test: pd.Series,
        steps: int
    ) -> pd.DataFrame:
        """
        Comprehensive evaluation of all models + ensemble

        Args:
            y_test: Test data
            steps: Forecast horizon

        Returns:
            DataFrame with all metrics
        """
        # Get predictions from all models
        ensemble_pred, components = self.predict(steps, return_components=True)

        # Evaluate each
        results = []

        for model_name in ['arima', 'prophet', 'lstm', 'ensemble']:
            preds = components[model_name]
            metrics = self.evaluator.evaluate_comprehensive(
                y_test.values,
                preds,
                model_name=model_name.upper()
            )
            results.append(metrics)
            self.evaluator.print_metrics(metrics)

        # Compare
        comparison = self.evaluator.compare_models(results)

        return comparison

    def get_model_status(self) -> Dict:
        """Get current state of ensemble"""
        return {
            'is_fitted': self.is_fitted,
            'weights': self.weights,
            'days_since_reweight': self.days_since_reweight,
            'days_since_retrain': self.days_since_retrain,
            'recent_mapes': {
                k: v[-1] if v else None
                for k, v in self.performance_history.items()
            }
        }

    def save(self, base_path: str):
        """
        Save ensemble and all base models

        Args:
            base_path: Directory to save models (e.g., 'models/plant1_flights')
                      Creates: plant1_flights/arima.pkl, prophet.pkl, lstm_*, ensemble.pkl
        """
        if not self.is_fitted:
            raise ValueError("Cannot save unfitted ensemble")

        base_dir = Path(base_path)
        base_dir.mkdir(parents=True, exist_ok=True)

        # Save each base model
        self.arima.save(str(base_dir / "arima.pkl"))
        self.prophet.save(str(base_dir / "prophet.pkl"))
        self.lstm.save(str(base_dir / "lstm"))

        # Save ensemble metadata
        ensemble_data = {
            'weights': self.weights,
            'reweight_frequency': self.reweight_frequency,
            'min_history_for_retrain': self.min_history_for_retrain,
            'performance_history': self.performance_history,
            'days_since_reweight': self.days_since_reweight,
            'days_since_retrain': self.days_since_retrain,
            'is_fitted': self.is_fitted
        }

        ensemble_path = base_dir / "ensemble.pkl"
        joblib.dump(ensemble_data, ensemble_path)

        print(f"\n[ENSEMBLE] All models saved to {base_path}")

    @classmethod
    def load(cls, base_path: str) -> 'EnsembleForecaster':
        """
        Load ensemble and all base models

        Args:
            base_path: Directory where models were saved

        Returns:
            Loaded EnsembleForecaster instance
        """
        base_dir = Path(base_path)

        # Load ensemble metadata
        ensemble_path = base_dir / "ensemble.pkl"
        ensemble_data = joblib.load(ensemble_path)

        # Create instance
        instance = cls(
            initial_weights=ensemble_data['weights'],
            reweight_frequency=ensemble_data['reweight_frequency'],
            min_history_for_retrain=ensemble_data['min_history_for_retrain']
        )

        # Load base models
        instance.arima = ARIMAForecaster.load(str(base_dir / "arima.pkl"))
        instance.prophet = ProphetForecaster.load(str(base_dir / "prophet.pkl"))
        instance.lstm = LSTMForecaster.load(str(base_dir / "lstm"))

        # Restore state
        instance.performance_history = ensemble_data['performance_history']
        instance.days_since_reweight = ensemble_data['days_since_reweight']
        instance.days_since_retrain = ensemble_data['days_since_retrain']
        instance.is_fitted = ensemble_data['is_fitted']

        print(f"\n[ENSEMBLE] All models loaded from {base_path}")
        return instance
