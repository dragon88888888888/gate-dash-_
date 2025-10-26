"""
ARIMA Forecasting Model
Auto-ARIMA with seasonal components
"""

import pandas as pd
import numpy as np
from pmdarima import auto_arima
from typing import Tuple, Optional
import joblib
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

class ARIMAForecaster:
    """
    Auto-ARIMA forecaster with automatic parameter selection
    Good for linear trends and simple seasonality
    """

    def __init__(self, seasonal: bool = True, m: int = 7):
        """
        Args:
            seasonal: Enable seasonal ARIMA
            m: Seasonal period (7 for weekly, 12 for monthly)
        """
        self.seasonal = seasonal
        self.m = m
        self.model = None
        self.is_fitted = False

    def fit(self, y: pd.Series, verbose: bool = False) -> 'ARIMAForecaster':
        """
        Fit Auto-ARIMA model

        Args:
            y: Time series data (indexed by date)
            verbose: Print model selection details
        """
        print("[ARIMA] Fitting Auto-ARIMA model...")

        # Auto-ARIMA automatically finds best (p,d,q) parameters
        self.model = auto_arima(
            y,
            seasonal=self.seasonal,
            m=self.m,
            stepwise=True,
            suppress_warnings=True,
            error_action='ignore',
            trace=verbose,
            n_jobs=-1  # Use all CPU cores
        )

        self.is_fitted = True

        if verbose:
            print(f"[ARIMA] Best model: {self.model.order}")
            if self.seasonal:
                print(f"[ARIMA] Seasonal order: {self.model.seasonal_order}")

        return self

    def predict(self, steps: int) -> np.ndarray:
        """
        Forecast future values

        Args:
            steps: Number of periods to forecast

        Returns:
            Array of predictions
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before prediction")

        predictions = self.model.predict(n_periods=steps)
        return predictions

    def update(self, new_data: pd.Series):
        """
        Update model with new observations (online learning)
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before updating")

        self.model.update(new_data)

    def get_model_info(self) -> dict:
        """Get model parameters and diagnostics"""
        if not self.is_fitted:
            return {}

        return {
            'order': self.model.order,
            'seasonal_order': self.model.seasonal_order if self.seasonal else None,
            'aic': self.model.aic(),
            'bic': self.model.bic()
        }

    def save(self, path: str):
        """
        Save trained model to disk

        Args:
            path: File path to save model (e.g., 'models/arima_plant1.pkl')
        """
        if not self.is_fitted:
            raise ValueError("Cannot save unfitted model")

        Path(path).parent.mkdir(parents=True, exist_ok=True)

        model_data = {
            'model': self.model,
            'seasonal': self.seasonal,
            'm': self.m,
            'is_fitted': self.is_fitted
        }

        joblib.dump(model_data, path)
        print(f"[ARIMA] Model saved to {path}")

    @classmethod
    def load(cls, path: str) -> 'ARIMAForecaster':
        """
        Load trained model from disk

        Args:
            path: File path to load model from

        Returns:
            Loaded ARIMAForecaster instance
        """
        model_data = joblib.load(path)

        instance = cls(seasonal=model_data['seasonal'], m=model_data['m'])
        instance.model = model_data['model']
        instance.is_fitted = model_data['is_fitted']

        print(f"[ARIMA] Model loaded from {path}")
        return instance
