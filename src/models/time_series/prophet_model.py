"""
Facebook Prophet Forecasting Model
Excellent for capturing seasonality and holidays
"""

import pandas as pd
import numpy as np
from prophet import Prophet
from typing import Optional
import joblib
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

class ProphetForecaster:
    """
    Prophet forecaster - good for strong seasonal patterns
    """

    def __init__(
        self,
        seasonality_mode: str = 'multiplicative',
        yearly_seasonality: bool = True,
        weekly_seasonality: bool = True,
        daily_seasonality: bool = False,
        changepoint_prior_scale: float = 0.05
    ):
        """
        Args:
            seasonality_mode: 'additive' or 'multiplicative'
            yearly_seasonality: Enable yearly seasonality
            weekly_seasonality: Enable weekly seasonality
            daily_seasonality: Enable daily seasonality
            changepoint_prior_scale: Flexibility of trend (higher = more flexible)
        """
        self.model = Prophet(
            seasonality_mode=seasonality_mode,
            yearly_seasonality=yearly_seasonality,
            weekly_seasonality=weekly_seasonality,
            daily_seasonality=daily_seasonality,
            changepoint_prior_scale=changepoint_prior_scale
        )
        self.is_fitted = False

    def fit(self, y: pd.Series, verbose: bool = False) -> 'ProphetForecaster':
        """
        Fit Prophet model

        Args:
            y: Time series data (indexed by date)
            verbose: Print fitting details
        """
        print("[PROPHET] Fitting Prophet model...")

        # Prophet requires specific column names
        df = pd.DataFrame({
            'ds': y.index,  # Date column
            'y': y.values   # Value column
        })

        # Suppress Prophet's verbose output if not needed
        import logging
        if not verbose:
            logging.getLogger('prophet').setLevel(logging.WARNING)
            logging.getLogger('cmdstanpy').setLevel(logging.WARNING)

        self.model.fit(df)
        self.is_fitted = True

        return self

    def predict(self, steps: int, freq: str = 'D') -> np.ndarray:
        """
        Forecast future values

        Args:
            steps: Number of periods to forecast
            freq: Frequency ('D' for daily, 'W' for weekly, etc.)

        Returns:
            Array of predictions
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before prediction")

        # Create future dataframe
        future = self.model.make_future_dataframe(periods=steps, freq=freq)
        forecast = self.model.predict(future)

        # Return only the forecasted values (last 'steps' rows)
        predictions = forecast['yhat'].iloc[-steps:].values
        return predictions

    def predict_with_uncertainty(self, steps: int, freq: str = 'D') -> pd.DataFrame:
        """
        Forecast with confidence intervals

        Returns:
            DataFrame with yhat, yhat_lower, yhat_upper
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before prediction")

        future = self.model.make_future_dataframe(periods=steps, freq=freq)
        forecast = self.model.predict(future)

        return forecast[['ds', 'yhat', 'yhat_lower', 'yhat_upper']].iloc[-steps:]

    def plot_components(self, forecast: pd.DataFrame):
        """Plot trend and seasonality components"""
        self.model.plot_components(forecast)

    def save(self, path: str):
        """
        Save trained model to disk

        Args:
            path: File path to save model (e.g., 'models/prophet_plant1.pkl')
        """
        if not self.is_fitted:
            raise ValueError("Cannot save unfitted model")

        Path(path).parent.mkdir(parents=True, exist_ok=True)

        # Prophet models can be serialized with joblib
        model_data = {
            'model': self.model,
            'is_fitted': self.is_fitted
        }

        joblib.dump(model_data, path)
        print(f"[PROPHET] Model saved to {path}")

    @classmethod
    def load(cls, path: str) -> 'ProphetForecaster':
        """
        Load trained model from disk

        Args:
            path: File path to load model from

        Returns:
            Loaded ProphetForecaster instance
        """
        model_data = joblib.load(path)

        instance = cls()
        instance.model = model_data['model']
        instance.is_fitted = model_data['is_fitted']

        print(f"[PROPHET] Model loaded from {path}")
        return instance
