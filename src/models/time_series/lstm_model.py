"""
LSTM Neural Network Forecasting Model
Deep learning for complex patterns and non-linear relationships
"""

import pandas as pd
import numpy as np
import keras
from keras import layers
from sklearn.preprocessing import MinMaxScaler
from typing import Tuple
import joblib
from pathlib import Path
import warnings
warnings.filterwarnings('ignore')

class LSTMForecaster:
    """
    LSTM-based forecaster for complex temporal patterns
    """

    def __init__(
        self,
        lookback: int = 30,
        units: list = [64, 32],
        dropout: float = 0.2,
        epochs: int = 100,
        batch_size: int = 32,
        verbose: int = 0
    ):
        """
        Args:
            lookback: Number of past timesteps to use
            units: List of LSTM layer sizes
            dropout: Dropout rate for regularization
            epochs: Training epochs
            batch_size: Batch size for training
            verbose: Keras verbosity (0=silent, 1=progress bar, 2=one line per epoch)
        """
        self.lookback = lookback
        self.units = units
        self.dropout = dropout
        self.epochs = epochs
        self.batch_size = batch_size
        self.verbose = verbose

        self.model = None
        self.scaler = MinMaxScaler(feature_range=(0, 1))
        self.is_fitted = False

    def _create_sequences(self, data: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        Create input sequences for LSTM

        Args:
            data: Scaled time series data

        Returns:
            X: Input sequences (lookback window)
            y: Target values
        """
        X, y = [], []
        for i in range(self.lookback, len(data)):
            X.append(data[i-self.lookback:i, 0])
            y.append(data[i, 0])
        return np.array(X), np.array(y)

    def _build_model(self, input_shape: Tuple) -> keras.Model:
        """Build LSTM neural network"""
        model = keras.Sequential()

        # First LSTM layer
        model.add(layers.LSTM(
            units=self.units[0],
            return_sequences=len(self.units) > 1,
            input_shape=input_shape
        ))
        model.add(layers.Dropout(self.dropout))

        # Additional LSTM layers
        for i, unit_size in enumerate(self.units[1:]):
            return_seq = i < len(self.units) - 2
            model.add(layers.LSTM(units=unit_size, return_sequences=return_seq))
            model.add(layers.Dropout(self.dropout))

        # Output layer
        model.add(layers.Dense(1))

        model.compile(optimizer='adam', loss='mean_squared_error', metrics=['mae'])
        return model

    def fit(self, y: pd.Series, validation_split: float = 0.1, verbose: bool = False) -> 'LSTMForecaster':
        """
        Fit LSTM model

        Args:
            y: Time series data
            validation_split: Fraction of data for validation
            verbose: Print training details
        """
        print("[LSTM] Fitting LSTM model...")

        # Scale data
        data = y.values.reshape(-1, 1)
        scaled_data = self.scaler.fit_transform(data)

        # Create sequences
        X, y_train = self._create_sequences(scaled_data)
        X = X.reshape((X.shape[0], X.shape[1], 1))

        # Build model
        self.model = self._build_model(input_shape=(X.shape[1], 1))

        # Train
        history = self.model.fit(
            X, y_train,
            epochs=self.epochs,
            batch_size=self.batch_size,
            validation_split=validation_split,
            verbose=1 if verbose else 0,  # 0 = silent, 1 = progress bar
            shuffle=False  # Keep time order
        )

        self.is_fitted = True
        self.last_sequence = scaled_data[-self.lookback:]  # Store for prediction

        if verbose:
            final_loss = history.history['loss'][-1]
            print(f"[LSTM] Training complete. Final loss: {final_loss:.4f}")

        return self

    def predict(self, steps: int) -> np.ndarray:
        """
        Forecast future values

        Args:
            steps: Number of periods to forecast

        Returns:
            Array of predictions (in original scale)
        """
        if not self.is_fitted:
            raise ValueError("Model must be fitted before prediction")

        predictions = []
        current_sequence = self.last_sequence.copy()

        for _ in range(steps):
            # Reshape for prediction
            X_pred = current_sequence.reshape((1, self.lookback, 1))

            # Predict next value
            pred_scaled = self.model.predict(X_pred, verbose=0)

            # Store prediction
            predictions.append(pred_scaled[0, 0])

            # Update sequence (rolling window)
            current_sequence = np.append(current_sequence[1:], pred_scaled, axis=0)

        # Inverse transform to original scale
        predictions = np.array(predictions).reshape(-1, 1)
        predictions = self.scaler.inverse_transform(predictions)

        return predictions.flatten()

    def get_model_summary(self):
        """Print model architecture"""
        if self.model:
            self.model.summary()

    def save(self, path: str):
        """
        Save trained model to disk

        Args:
            path: Base path to save model (e.g., 'models/lstm_plant1')
                  Will create: lstm_plant1_model.h5 and lstm_plant1_scaler.pkl
        """
        if not self.is_fitted:
            raise ValueError("Cannot save unfitted model")

        path_obj = Path(path)
        path_obj.parent.mkdir(parents=True, exist_ok=True)

        # Save Keras model
        model_path = f"{path}_model.h5"
        self.model.save(model_path)

        # Save scaler and metadata
        metadata_path = f"{path}_metadata.pkl"
        metadata = {
            'scaler': self.scaler,
            'last_sequence': self.last_sequence,
            'lookback': self.lookback,
            'units': self.units,
            'dropout': self.dropout,
            'epochs': self.epochs,
            'batch_size': self.batch_size,
            'is_fitted': self.is_fitted
        }
        joblib.dump(metadata, metadata_path)

        print(f"[LSTM] Model saved to {model_path}")
        print(f"[LSTM] Metadata saved to {metadata_path}")

    @classmethod
    def load(cls, path: str) -> 'LSTMForecaster':
        """
        Load trained model from disk

        Args:
            path: Base path to load model from (same as used in save)

        Returns:
            Loaded LSTMForecaster instance
        """
        # Load metadata
        metadata_path = f"{path}_metadata.pkl"
        metadata = joblib.load(metadata_path)

        # Create instance with original params
        instance = cls(
            lookback=metadata['lookback'],
            units=metadata['units'],
            dropout=metadata['dropout'],
            epochs=metadata['epochs'],
            batch_size=metadata['batch_size']
        )

        # Load Keras model
        model_path = f"{path}_model.h5"
        instance.model = keras.models.load_model(model_path)

        # Restore state
        instance.scaler = metadata['scaler']
        instance.last_sequence = metadata['last_sequence']
        instance.is_fitted = metadata['is_fitted']

        print(f"[LSTM] Model loaded from {model_path}")
        return instance
