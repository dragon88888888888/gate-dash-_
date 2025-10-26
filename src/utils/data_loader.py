"""
Data Loader Module
Handles loading and initial preprocessing of all datasets
Uses Polars for fast data processing, converts to Pandas when needed for ML libraries
"""

import polars as pl
import pandas as pd
import numpy as np
from pathlib import Path
from typing import Dict, Tuple, Union
import yaml

class DataLoader:
    """Centralized data loading for all challenges using Polars"""

    def __init__(self, config_path: str = "config/config.yaml", use_polars: bool = True):
        self.config = self._load_config(config_path)
        self.base_path = Path(__file__).parent.parent.parent
        self.use_polars = use_polars

    def _load_config(self, config_path: str) -> Dict:
        """Load configuration file"""
        with open(config_path, 'r') as f:
            return yaml.safe_load(f)

    def load_time_series_data(self, return_pandas: bool = False) -> Tuple[Union[pl.DataFrame, pd.DataFrame], Union[pl.DataFrame, pd.DataFrame]]:
        """
        Load main time series dataset for consumption prediction
        Returns: (plant1_df, plant2_df) as Polars DataFrames (or Pandas if specified)
        """
        # Use CSV files converted from multi-sheet Excel
        file_path_plant1 = self.base_path / "Hackatlon Consumption and Estimation - Gategroup Dataset 1 de 2_Plant 1.csv"
        file_path_plant2 = self.base_path / "Hackatlon Consumption and Estimation - Gategroup Dataset 1 de 2_Plant 2.csv"

        if self.use_polars:
            # Load Plant 1 with Polars (much faster for large files)
            plant1 = pl.read_csv(file_path_plant1)
            plant1 = plant1.with_columns([
                pl.col('day').cast(pl.Utf8).str.strptime(pl.Date, format='%Y%m%d').alias('day')
            ]).sort('day')

            # Load Plant 2
            plant2 = pl.read_csv(file_path_plant2)
            plant2 = plant2.with_columns([
                pl.col('day').cast(pl.Date)
            ]).sort('day')

            print(f"[OK] Loaded Plant 1 (Polars CSV): {plant1.shape}")
            print(f"[OK] Loaded Plant 2 (Polars CSV): {plant2.shape}")

            # Convert to Pandas if needed for ML libraries
            if return_pandas:
                plant1_pd = plant1.to_pandas().set_index('day')
                plant2_pd = plant2.to_pandas().set_index('day')
                return plant1_pd, plant2_pd

            return plant1, plant2
        else:
            # Fallback to Pandas
            plant1 = pd.read_csv(file_path_plant1)
            plant1['day'] = pd.to_datetime(plant1['day'], format='%Y%m%d')
            plant1.set_index('day', inplace=True)
            plant1.sort_index(inplace=True)

            plant2 = pd.read_csv(file_path_plant2)
            plant2['day'] = pd.to_datetime(plant2['day'])
            plant2.set_index('day', inplace=True)
            plant2.sort_index(inplace=True)

            return plant1, plant2

    def load_expiration_data(self, return_pandas: bool = False) -> Union[pl.DataFrame, pd.DataFrame]:
        """Load expiration date management dataset with Polars"""
        file_path = self.base_path / "01_ExpirationDateManagement" / "[HackMTY2025]_ExpirationDateManagement_Dataset_v1.csv"

        if self.use_polars:
            df = pl.read_csv(file_path)
            df = df.with_columns([
                pl.col('Expiry_Date').str.strptime(pl.Date, format='%Y-%m-%d')
            ])
            print(f"[OK] Loaded Expiration Data (Polars CSV): {df.shape}")

            if return_pandas:
                return df.to_pandas()
            return df
        else:
            df = pd.read_csv(file_path)
            df['Expiry_Date'] = pd.to_datetime(df['Expiry_Date'])
            return df

    def load_consumption_data(self, return_pandas: bool = False) -> Union[pl.DataFrame, pd.DataFrame]:
        """Load consumption prediction dataset with Polars"""
        file_path = self.base_path / "02_ConsumptionPrediction" / "[HackMTY2025]_ConsumptionPrediction_Dataset_v1.csv"

        if self.use_polars:
            df = pl.read_csv(file_path)
            df = df.with_columns([
                pl.col('Date').str.strptime(pl.Date, format='%Y-%m-%d')
            ])
            print(f"[OK] Loaded Consumption Data (Polars CSV): {df.shape}")

            if return_pandas:
                return df.to_pandas()
            return df
        else:
            df = pd.read_csv(file_path)
            df['Date'] = pd.to_datetime(df['Date'])
            return df

    def load_productivity_data(self, return_pandas: bool = False) -> Union[pl.DataFrame, pd.DataFrame]:
        """Load productivity estimation dataset with Polars"""
        file_path = self.base_path / "03_ProductivityEstimation" / "[HackMTY2025]_ProductivityEstimation_Dataset_v1.csv"

        if self.use_polars:
            df = pl.read_csv(file_path)
            print(f"[OK] Loaded Productivity Data (Polars CSV): {df.shape}")

            if return_pandas:
                return df.to_pandas()
            return df
        else:
            df = pd.read_csv(file_path)
            return df

    def load_sales_data(self, return_pandas: bool = False) -> Union[pl.DataFrame, pd.DataFrame]:
        """
        Load and merge sales datasets A and B (result_hack 3.2 REDUCED)

        Dataset A: Jan-Apr 2025 (615K transactions)
        Dataset B: May-Aug 2025 (716K transactions)

        Returns:
            Combined sales dataframe with all transactions
        """
        file_a = self.base_path / "result_hack 3.2 REDUCED A.csv"
        file_b = self.base_path / "result_hack 3.2 REDUCED b.csv"

        if self.use_polars:
            # Load both datasets with Polars
            df_a = pl.read_csv(file_a)
            df_b = pl.read_csv(file_b)

            # Merge
            df = pl.concat([df_a, df_b])

            # Parse dates
            df = df.with_columns([
                pl.col('FECHA').str.strptime(pl.Date, format='%Y-%m-%d'),
                pl.col('DEPARTUTE LOCAL TIME').str.strptime(pl.Datetime, format='%Y-%m-%d %H:%M:%S'),
                pl.col('ARRIVAL LOCAL TIME').str.strptime(pl.Datetime, format='%Y-%m-%d %H:%M:%S')
            ])

            print(f"[OK] Loaded Sales Data (Polars CSV): {df.shape}")
            print(f"[OK] Date range: {df['FECHA'].min()} to {df['FECHA'].max()}")

            if return_pandas:
                return df.to_pandas()
            return df
        else:
            # Load with Pandas
            df_a = pd.read_csv(file_a)
            df_b = pd.read_csv(file_b)

            # Merge
            df = pd.concat([df_a, df_b], ignore_index=True)

            # Parse dates
            df['FECHA'] = pd.to_datetime(df['FECHA'])
            df['DEPARTUTE LOCAL TIME'] = pd.to_datetime(df['DEPARTUTE LOCAL TIME'])
            df['ARRIVAL LOCAL TIME'] = pd.to_datetime(df['ARRIVAL LOCAL TIME'])

            print(f"[OK] Loaded Sales Data (Pandas CSV): {df.shape}")
            print(f"[OK] Date range: {df['FECHA'].min()} to {df['FECHA'].max()}")

            return df

    def prepare_train_test_split(
        self,
        df: pd.DataFrame,
        test_size: float = 0.2
    ) -> Tuple[pd.DataFrame, pd.DataFrame]:
        """
        Split time series data into train and test sets
        Preserves temporal order
        """
        split_idx = int(len(df) * (1 - test_size))
        train = df.iloc[:split_idx]
        test = df.iloc[split_idx:]

        return train, test
