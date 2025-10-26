import pandas as pd
import os
from pathlib import Path

# Base directory
base_dir = Path(__file__).parent

# Datasets to analyze
datasets = {
    "Main Dataset": base_dir / "data" / "Hackatlon Consumption and Estimation - Gategroup Dataset 1 de 2.xlsx",
    "Expiration Date Management": base_dir / "data" / "01_ExpirationDateManagement" / "[HackMTY2025]_ExpirationDateManagement_Dataset_v1.xlsx",
    "Consumption Prediction": base_dir / "data" / "02_ConsumptionPrediction" / "[HackMTY2025]_ConsumptionPrediction_Dataset_v1.xlsx",
    "Productivity Estimation": base_dir / "data" / "03_ProductivityEstimation" / "[HackMTY2025]_ProductivityEstimation_Dataset_v1.xlsx",
}

print("="*80)
print("HACKMTY 2025 - DATASET ANALYSIS")
print("="*80)

for name, path in datasets.items():
    print(f"\n{'='*80}")
    print(f"Dataset: {name}")
    print(f"Path: {path}")
    print(f"{'='*80}")

    if not path.exists():
        print(f"[ERROR] File not found: {path}")
        continue

    try:
        # Read Excel file
        excel_file = pd.ExcelFile(path)

        print(f"\n[INFO] Sheets: {excel_file.sheet_names}")

        # Analyze each sheet
        for sheet_name in excel_file.sheet_names:
            print(f"\n--- Sheet: {sheet_name} ---")
            df = pd.read_excel(excel_file, sheet_name=sheet_name)

            print(f"Shape: {df.shape[0]} rows × {df.shape[1]} columns")
            print(f"\nColumns: {list(df.columns)}")
            print(f"\nData Types:")
            print(df.dtypes)

            print(f"\nFirst 5 rows:")
            print(df.head())

            print(f"\nBasic Statistics:")
            print(df.describe())

            print(f"\nMissing Values:")
            print(df.isnull().sum())

    except Exception as e:
        print(f"[ERROR] Error reading {name}: {e}")

print(f"\n{'='*80}")
print("Analysis complete!")
print(f"{'='*80}")
