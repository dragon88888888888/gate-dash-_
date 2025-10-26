"""
Train Time Series Models with Enriched Features
Uses Gradient Boosting with 30+ features from sales data
"""

import pandas as pd
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import train_test_split
from sklearn.metrics import mean_absolute_percentage_error, r2_score, mean_absolute_error, mean_squared_error
import joblib
import shap
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')
from pathlib import Path


def prepare_features(df, target_col):
    """
    Prepare features for ML model

    Args:
        df: Enriched dataframe with all features
        target_col: Target variable ('flights' or 'passengers')

    Returns:
        X, y: Features and target
    """
    # Exclude non-numeric and target columns
    exclude_cols = ['date', target_col, 'top_route']  # top_route is categorical

    # Select only numeric features
    feature_cols = [col for col in df.columns if col not in exclude_cols]
    X = df[feature_cols].select_dtypes(include=[np.number])
    y = df[target_col]

    # Add time-based features
    df_copy = df.copy()
    df_copy['date'] = pd.to_datetime(df_copy['date'])
    df_copy['day_of_week'] = df_copy['date'].dt.dayofweek
    df_copy['month'] = df_copy['date'].dt.month
    df_copy['day_of_month'] = df_copy['date'].dt.day
    df_copy['week_of_year'] = df_copy['date'].dt.isocalendar().week.astype(int)

    # Add to features
    X['day_of_week'] = df_copy['day_of_week']
    X['month'] = df_copy['month']
    X['day_of_month'] = df_copy['day_of_month']
    X['week_of_year'] = df_copy['week_of_year']

    # Fill any remaining NaN
    X = X.fillna(0)

    return X, y


def train_model_with_enriched_data(plant_id, target_variable):
    """Train Gradient Boosting model with enriched features"""

    print(f"\n{'='*80}")
    print(f"PLANT {plant_id} - {target_variable.upper()} (ENRICHED)")
    print('='*80)

    # Load enriched data
    df = pd.read_csv(f"enriched_plant{plant_id}_data.csv")
    print(f"Loaded enriched data: {df.shape}")

    # Prepare features
    print("Preparing features...", end=" ", flush=True)
    X, y = prepare_features(df, target_variable)
    print(f"{len(X.columns)} features")

    # Train/val/test split (70/10/20)
    print("Splitting data...", end=" ", flush=True)
    X_temp, X_test, y_temp, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, shuffle=False  # Don't shuffle time series
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_temp, y_temp, test_size=0.125, random_state=42, shuffle=False
    )
    print(f"Train={len(X_train)} | Val={len(X_val)} | Test={len(X_test)}")

    # Train Gradient Boosting
    print("Training Gradient Boosting...", end=" ", flush=True)
    model = GradientBoostingRegressor(
        n_estimators=300,
        learning_rate=0.05,
        max_depth=6,
        min_samples_split=5,
        min_samples_leaf=2,
        random_state=42,
        verbose=0
    )
    model.fit(X_train, y_train)
    print("DONE")

    # Evaluate on validation set
    print("\nValidation:")
    y_val_pred = model.predict(X_val)
    val_mape = mean_absolute_percentage_error(y_val, y_val_pred)
    val_r2 = r2_score(y_val, y_val_pred)
    val_mae = mean_absolute_error(y_val, y_val_pred)
    val_rmse = np.sqrt(mean_squared_error(y_val, y_val_pred))
    val_accuracy = max(0, val_r2 * 100)

    print(f"  Accuracy: {val_accuracy:.2f}%")
    print(f"  MAPE (error): {val_mape*100:.2f}%")
    print(f"  MAE: {val_mae:.2f} | RMSE: {val_rmse:.2f}")

    # Evaluate on test set
    print("\nTest:")
    y_test_pred = model.predict(X_test)
    test_mape = mean_absolute_percentage_error(y_test, y_test_pred)
    test_r2 = r2_score(y_test, y_test_pred)
    test_mae = mean_absolute_error(y_test, y_test_pred)
    test_rmse = np.sqrt(mean_squared_error(y_test, y_test_pred))
    test_accuracy = max(0, test_r2 * 100)

    print(f"  Accuracy: {test_accuracy:.2f}%")
    print(f"  MAPE (error): {test_mape*100:.2f}%")
    print(f"  MAE: {test_mae:.2f} | RMSE: {test_rmse:.2f}")

    # Check target
    if test_mape <= 0.02:
        print(f"  [OK] TARGET MET (MAPE < 2%)")
    else:
        print(f"  [WARN] MAPE {test_mape*100:.2f}% exceeds 2% target")

    # SHAP Explainability
    print("\nGenerating SHAP explainability...", end=" ", flush=True)
    try:
        explainer = shap.TreeExplainer(model)
        sample_size = min(100, len(X_test))
        X_test_sample = X_test.iloc[:sample_size]
        shap_values = explainer.shap_values(X_test_sample)

        # Save SHAP summary plot
        plt.figure(figsize=(12, 8))
        shap.summary_plot(shap_values, X_test_sample, show=False)
        plt.tight_layout()

        Path("outputs/shap").mkdir(parents=True, exist_ok=True)
        shap_path = f"outputs/shap/plant{plant_id}_{target_variable}_shap_summary.png"
        plt.savefig(shap_path, dpi=300, bbox_inches='tight')
        plt.close()

        # Save feature importance
        feature_importance = pd.DataFrame({
            'feature': X.columns,
            'importance': model.feature_importances_
        }).sort_values('importance', ascending=False)

        plt.figure(figsize=(10, 8))
        top_features = feature_importance.head(20)
        plt.barh(range(len(top_features)), top_features['importance'])
        plt.yticks(range(len(top_features)), top_features['feature'])
        plt.xlabel('Feature Importance')
        plt.title(f'Plant {plant_id} - {target_variable.capitalize()} - Top 20 Features')
        plt.gca().invert_yaxis()
        plt.tight_layout()

        importance_path = f"outputs/shap/plant{plant_id}_{target_variable}_feature_importance.png"
        plt.savefig(importance_path, dpi=300, bbox_inches='tight')
        plt.close()

        print("DONE")
    except Exception as e:
        print(f"FAILED: {e}")

    # Save model
    print("Saving model...", end=" ", flush=True)
    Path("models").mkdir(exist_ok=True)

    model_data = {
        'model': model,
        'feature_cols': X.columns.tolist(),
        'metrics': {
            'validation': {'mape': val_mape, 'r2': val_r2, 'mae': val_mae, 'rmse': val_rmse},
            'test': {'mape': test_mape, 'r2': test_r2, 'mae': test_mae, 'rmse': test_rmse}
        }
    }

    model_path = f"models/plant{plant_id}_{target_variable}_enriched.pkl"
    joblib.dump(model_data, model_path)
    print(f"SAVED to {model_path}")

    return model_data


def main():
    """Train all enriched models"""

    print("\n" + "="*80)
    print("ENRICHED TIME SERIES MODEL TRAINING")
    print("="*80)
    print("\nUsing 30+ features from sales data A/B")
    print("Model: Gradient Boosting Regressor")
    print("="*80)

    # Training configurations
    configs = [
        {"plant": 1, "variable": "flights"},
        {"plant": 1, "variable": "passengers"},
        {"plant": 2, "variable": "flights"},
    ]

    results = []

    for config in configs:
        model_data = train_model_with_enriched_data(
            plant_id=config['plant'],
            target_variable=config['variable']
        )
        results.append({
            'plant': config['plant'],
            'variable': config['variable'],
            'test_mape': model_data['metrics']['test']['mape'],
            'test_r2': model_data['metrics']['test']['r2']
        })

    # Summary
    print("\n" + "="*80)
    print("TRAINING COMPLETE - SUMMARY")
    print("="*80)

    for result in results:
        status = "[OK]" if result['test_mape'] <= 0.02 else "[WARN]"
        print(f"{status} Plant {result['plant']} - {result['variable']}: "
              f"MAPE={result['test_mape']*100:.2f}% | R²={result['test_r2']:.4f}")

    print("\n[OUTPUT FILES]")
    print("- models/plant*_*_enriched.pkl")
    print("- outputs/shap/plant*_*_shap_summary.png")
    print("- outputs/shap/plant*_*_feature_importance.png")
    print("\nModels ready for agent consumption!")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
