"""
Model Loader
Loads pre-trained models for predictions
"""

import joblib
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Tuple, Dict

class ModelLoader:
    """Singleton class to load and cache models"""

    _instance = None
    _models = {}

    def __new__(cls):
        if cls._instance is None:
            cls._instance = super(ModelLoader, cls).__new__(cls)
        return cls._instance

    def __init__(self):
        self.models_dir = Path(__file__).parent.parent.parent / "models"
        self.enriched_data_dir = Path(__file__).parent.parent.parent

    def load_time_series_model(self, plant_id: int, target: str) -> Dict:
        """
        Load fine-tuned time series model

        Args:
            plant_id: 1 or 2
            target: 'flights' or 'passengers'

        Returns:
            Model data dictionary with model, features, and metrics
        """
        model_key = f"plant{plant_id}_{target}"

        # Check cache
        if model_key in self._models:
            return self._models[model_key]

        # Load from disk
        model_path = self.models_dir / f"{model_key}_finetuned.pkl"

        if not model_path.exists():
            raise FileNotFoundError(f"Model not found: {model_path}")

        model_data = joblib.load(model_path)

        # Cache
        self._models[model_key] = model_data

        return model_data

    def load_food_consumption_model(self) -> Dict:
        """Load food consumption prediction model"""

        model_key = "food_consumption"

        # Check cache
        if model_key in self._models:
            return self._models[model_key]

        # Load from disk
        model_path = self.models_dir / "food_consumption_model.pkl"

        if not model_path.exists():
            raise FileNotFoundError(f"Model not found: {model_path}")

        model_data = joblib.load(model_path)

        # Cache
        self._models[model_key] = model_data

        return model_data

    def load_enriched_data(self, plant_id: int) -> pd.DataFrame:
        """
        Load enriched time series data for features

        Args:
            plant_id: 1 or 2

        Returns:
            DataFrame with enriched features
        """
        data_path = self.enriched_data_dir / f"enriched_plant{plant_id}_data.csv"

        if not data_path.exists():
            raise FileNotFoundError(f"Enriched data not found: {data_path}")

        return pd.read_csv(data_path)

    def prepare_prediction_features(self, df: pd.DataFrame, target_col: str, last_n_rows: int = 30) -> pd.DataFrame:
        """
        Prepare features for prediction using last N rows
        EXACTLY mirrors feature engineering from finetune_models.py

        Args:
            df: Enriched dataframe
            target_col: Target variable
            last_n_rows: Number of recent rows to use for lag features

        Returns:
            Feature DataFrame ready for prediction (1 row)
        """
        df_copy = df.copy()
        df_copy = df_copy.sort_values('date').reset_index(drop=True)

        # Convert date column
        df_copy['date'] = pd.to_datetime(df_copy['date'])

        # 1. Lag features (EXACTLY as in finetune_models.py)
        df_copy[f'{target_col}_lag_1'] = df_copy[target_col].shift(1)
        df_copy[f'{target_col}_lag_7'] = df_copy[target_col].shift(7)
        df_copy[f'{target_col}_lag_30'] = df_copy[target_col].shift(30)

        # 2. Rolling window features
        df_copy[f'{target_col}_rolling_mean_7'] = df_copy[target_col].rolling(window=7, min_periods=1).mean()
        df_copy[f'{target_col}_rolling_mean_14'] = df_copy[target_col].rolling(window=14, min_periods=1).mean()
        df_copy[f'{target_col}_rolling_mean_30'] = df_copy[target_col].rolling(window=30, min_periods=1).mean()

        # 3. Rolling std (volatility)
        df_copy[f'{target_col}_rolling_std_7'] = df_copy[target_col].rolling(window=7, min_periods=1).std()
        df_copy[f'{target_col}_rolling_std_30'] = df_copy[target_col].rolling(window=30, min_periods=1).std()

        # 4. Exponential moving average
        df_copy[f'{target_col}_ema_7'] = df_copy[target_col].ewm(span=7, adjust=False).mean()
        df_copy[f'{target_col}_ema_30'] = df_copy[target_col].ewm(span=30, adjust=False).mean()

        # 5. Difference from previous day
        df_copy[f'{target_col}_diff_1'] = df_copy[target_col].diff(1)
        df_copy[f'{target_col}_diff_7'] = df_copy[target_col].diff(7)

        # 6. Percent change
        df_copy[f'{target_col}_pct_change_1'] = df_copy[target_col].pct_change(1)
        df_copy[f'{target_col}_pct_change_7'] = df_copy[target_col].pct_change(7)

        # 7. Date features (EXACTLY as in finetune_models.py)
        df_copy['day_of_week'] = df_copy['date'].dt.dayofweek
        df_copy['month'] = df_copy['date'].dt.month
        df_copy['day_of_month'] = df_copy['date'].dt.day
        df_copy['week_of_year'] = df_copy['date'].dt.isocalendar().week.astype(int)
        df_copy['quarter'] = df_copy['date'].dt.quarter
        df_copy['is_weekend'] = (df_copy['day_of_week'] >= 5).astype(int)
        df_copy['is_month_start'] = df_copy['date'].dt.is_month_start.astype(int)
        df_copy['is_month_end'] = df_copy['date'].dt.is_month_end.astype(int)

        # 8. Cyclical encoding (correct names!)
        df_copy['day_of_week_sin'] = np.sin(2 * np.pi * df_copy['day_of_week'] / 7)
        df_copy['day_of_week_cos'] = np.cos(2 * np.pi * df_copy['day_of_week'] / 7)
        df_copy['month_sin'] = np.sin(2 * np.pi * df_copy['month'] / 12)
        df_copy['month_cos'] = np.cos(2 * np.pi * df_copy['month'] / 12)

        # 9. Exclude non-feature columns
        exclude_cols = ['date', target_col, 'top_route']
        feature_cols = [col for col in df_copy.columns if col not in exclude_cols]

        # 10. Select only numeric columns
        numeric_df = df_copy[feature_cols].select_dtypes(include=[np.number])

        # 11. Fill NaN values (from lag/rolling features)
        numeric_df = numeric_df.ffill().fillna(0)

        # 12. Return last row only
        return numeric_df.iloc[-1:].reset_index(drop=True)


# Global instance
model_loader = ModelLoader()
