"""
Fine-tune Time Series Models to Reach MAPE < 2%
Advanced feature engineering + XGBoost + hyperparameter optimization
"""

import pandas as pd
import numpy as np
import xgboost as xgb
from sklearn.model_selection import train_test_split, GridSearchCV
from sklearn.metrics import mean_absolute_percentage_error, r2_score, mean_absolute_error, mean_squared_error
import joblib
import shap
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')
from pathlib import Path


def add_advanced_features(df, target_col):
    """
    Add lag features and rolling window features

    Args:
        df: DataFrame with enriched data
        target_col: Target variable ('flights' or 'passengers')

    Returns:
        DataFrame with advanced features
    """
    df_copy = df.copy()
    df_copy = df_copy.sort_values('date').reset_index(drop=True)

    # Lag features (previous values)
    df_copy[f'{target_col}_lag_1'] = df_copy[target_col].shift(1)  # Yesterday
    df_copy[f'{target_col}_lag_7'] = df_copy[target_col].shift(7)  # Last week
    df_copy[f'{target_col}_lag_30'] = df_copy[target_col].shift(30)  # Last month

    # Rolling window features (moving averages)
    df_copy[f'{target_col}_rolling_mean_7'] = df_copy[target_col].rolling(window=7, min_periods=1).mean()
    df_copy[f'{target_col}_rolling_mean_14'] = df_copy[target_col].rolling(window=14, min_periods=1).mean()
    df_copy[f'{target_col}_rolling_mean_30'] = df_copy[target_col].rolling(window=30, min_periods=1).mean()

    # Rolling std (volatility)
    df_copy[f'{target_col}_rolling_std_7'] = df_copy[target_col].rolling(window=7, min_periods=1).std()
    df_copy[f'{target_col}_rolling_std_30'] = df_copy[target_col].rolling(window=30, min_periods=1).std()

    # Exponential moving average
    df_copy[f'{target_col}_ema_7'] = df_copy[target_col].ewm(span=7, adjust=False).mean()
    df_copy[f'{target_col}_ema_30'] = df_copy[target_col].ewm(span=30, adjust=False).mean()

    # Difference from previous day
    df_copy[f'{target_col}_diff_1'] = df_copy[target_col].diff(1)
    df_copy[f'{target_col}_diff_7'] = df_copy[target_col].diff(7)

    # Percent change
    df_copy[f'{target_col}_pct_change_1'] = df_copy[target_col].pct_change(1)
    df_copy[f'{target_col}_pct_change_7'] = df_copy[target_col].pct_change(7)

    return df_copy


def prepare_features_advanced(df, target_col):
    """
    Prepare features with advanced feature engineering

    Args:
        df: Enriched dataframe
        target_col: Target variable

    Returns:
        X, y: Features and target
    """
    print("Adding advanced features (lag, rolling windows)...", end=" ", flush=True)

    # Add advanced features
    df_enhanced = add_advanced_features(df, target_col)

    # Time-based features
    df_enhanced['date'] = pd.to_datetime(df_enhanced['date'])
    df_enhanced['day_of_week'] = df_enhanced['date'].dt.dayofweek
    df_enhanced['month'] = df_enhanced['date'].dt.month
    df_enhanced['day_of_month'] = df_enhanced['date'].dt.day
    df_enhanced['week_of_year'] = df_enhanced['date'].dt.isocalendar().week.astype(int)
    df_enhanced['quarter'] = df_enhanced['date'].dt.quarter
    df_enhanced['is_weekend'] = (df_enhanced['day_of_week'] >= 5).astype(int)
    df_enhanced['is_month_start'] = df_enhanced['date'].dt.is_month_start.astype(int)
    df_enhanced['is_month_end'] = df_enhanced['date'].dt.is_month_end.astype(int)

    # Cyclical encoding for time features (sin/cos)
    df_enhanced['day_of_week_sin'] = np.sin(2 * np.pi * df_enhanced['day_of_week'] / 7)
    df_enhanced['day_of_week_cos'] = np.cos(2 * np.pi * df_enhanced['day_of_week'] / 7)
    df_enhanced['month_sin'] = np.sin(2 * np.pi * df_enhanced['month'] / 12)
    df_enhanced['month_cos'] = np.cos(2 * np.pi * df_enhanced['month'] / 12)

    # Exclude non-numeric and target
    exclude_cols = ['date', target_col, 'top_route']
    feature_cols = [col for col in df_enhanced.columns if col not in exclude_cols]

    # Select numeric features
    X = df_enhanced[feature_cols].select_dtypes(include=[np.number])
    y = df_enhanced[target_col]

    # Fill NaN (from lag features)
    X = X.bfill().fillna(0)

    # Replace inf with 0
    X = X.replace([np.inf, -np.inf], 0)

    print(f"{len(X.columns)} features created")

    return X, y


def train_xgboost_with_tuning(plant_id, target_variable, tune_hyperparams=True):
    """Train XGBoost with advanced features and optional hyperparameter tuning"""

    print(f"\n{'='*80}")
    print(f"PLANT {plant_id} - {target_variable.upper()} (FINE-TUNED)")
    print('='*80)

    # Load enriched data
    df = pd.read_csv(f"enriched_plant{plant_id}_data.csv")
    print(f"Loaded enriched data: {df.shape}")

    # Prepare features with advanced engineering
    X, y = prepare_features_advanced(df, target_variable)

    # Train/val/test split (70/10/20)
    print("Splitting data...", end=" ", flush=True)
    X_temp, X_test, y_temp, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42, shuffle=False
    )
    X_train, X_val, y_train, y_val = train_test_split(
        X_temp, y_temp, test_size=0.125, random_state=42, shuffle=False
    )
    print(f"Train={len(X_train)} | Val={len(X_val)} | Test={len(X_test)}")

    if tune_hyperparams:
        print("Hyperparameter tuning (this may take a few minutes)...", end=" ", flush=True)

        # Define parameter grid
        param_grid = {
            'n_estimators': [300, 500, 800],
            'learning_rate': [0.01, 0.05, 0.1],
            'max_depth': [4, 6, 8],
            'min_child_weight': [1, 3, 5],
            'subsample': [0.8, 0.9, 1.0],
            'colsample_bytree': [0.8, 0.9, 1.0]
        }

        # XGBoost model
        xgb_model = xgb.XGBRegressor(
            objective='reg:squarederror',
            random_state=42,
            verbosity=0
        )

        # Grid search with cross-validation
        grid_search = GridSearchCV(
            estimator=xgb_model,
            param_grid=param_grid,
            cv=3,
            scoring='neg_mean_absolute_percentage_error',
            n_jobs=-1,
            verbose=0
        )

        grid_search.fit(X_train, y_train)
        model = grid_search.best_estimator_

        print(f"DONE")
        print(f"Best params: {grid_search.best_params_}")

    else:
        print("Training XGBoost...", end=" ", flush=True)

        # Use optimized default parameters
        model = xgb.XGBRegressor(
            n_estimators=500,
            learning_rate=0.05,
            max_depth=6,
            min_child_weight=3,
            subsample=0.9,
            colsample_bytree=0.9,
            objective='reg:squarederror',
            random_state=42,
            verbosity=0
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
        improvement = ((val_mape - test_mape) / val_mape) * 100
        if improvement > 0:
            print(f"  [INFO] Model is {improvement:.1f}% better on test than validation")

    # SHAP Explainability
    print("\nGenerating SHAP explainability...", end=" ", flush=True)
    try:
        explainer = shap.TreeExplainer(model)
        sample_size = min(100, len(X_test))
        X_test_sample = X_test.iloc[:sample_size]
        shap_values = explainer.shap_values(X_test_sample)

        # Save SHAP summary plot
        plt.figure(figsize=(12, 8))
        shap.summary_plot(shap_values, X_test_sample, show=False, max_display=20)
        plt.tight_layout()

        Path("outputs/shap_finetuned").mkdir(parents=True, exist_ok=True)
        shap_path = f"outputs/shap_finetuned/plant{plant_id}_{target_variable}_shap_summary.png"
        plt.savefig(shap_path, dpi=300, bbox_inches='tight')
        plt.close()

        # Save feature importance
        importance_dict = model.get_booster().get_score(importance_type='weight')
        feature_importance = pd.DataFrame({
            'feature': importance_dict.keys(),
            'importance': importance_dict.values()
        }).sort_values('importance', ascending=False)

        plt.figure(figsize=(10, 8))
        top_features = feature_importance.head(20)
        plt.barh(range(len(top_features)), top_features['importance'])
        plt.yticks(range(len(top_features)), top_features['feature'])
        plt.xlabel('Feature Importance (Weight)')
        plt.title(f'Plant {plant_id} - {target_variable.capitalize()} - Top 20 Features (XGBoost)')
        plt.gca().invert_yaxis()
        plt.tight_layout()

        importance_path = f"outputs/shap_finetuned/plant{plant_id}_{target_variable}_feature_importance.png"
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

    model_path = f"models/plant{plant_id}_{target_variable}_finetuned.pkl"
    joblib.dump(model_data, model_path)
    print(f"SAVED to {model_path}")

    return model_data


def main():
    """Fine-tune all models"""

    print("\n" + "="*80)
    print("FINE-TUNED TIME SERIES MODELS")
    print("="*80)
    print("\nUsing:")
    print("- Advanced features: lag, rolling windows, cyclical encoding")
    print("- Model: XGBoost with optimized hyperparameters")
    print("- Target: MAPE < 2%")
    print("="*80)

    # Training configurations
    configs = [
        {"plant": 1, "variable": "flights", "tune": True},
        {"plant": 1, "variable": "passengers", "tune": True},
        {"plant": 2, "variable": "flights", "tune": False},  # Skip tuning for Plant 2 (less data)
    ]

    results = []

    for config in configs:
        model_data = train_xgboost_with_tuning(
            plant_id=config['plant'],
            target_variable=config['variable'],
            tune_hyperparams=config['tune']
        )
        results.append({
            'plant': config['plant'],
            'variable': config['variable'],
            'test_mape': model_data['metrics']['test']['mape'],
            'test_r2': model_data['metrics']['test']['r2']
        })

    # Summary
    print("\n" + "="*80)
    print("FINE-TUNING COMPLETE - FINAL RESULTS")
    print("="*80)

    target_met_count = 0
    for result in results:
        status = "[OK]" if result['test_mape'] <= 0.02 else "[WARN]"
        if result['test_mape'] <= 0.02:
            target_met_count += 1

        print(f"{status} Plant {result['plant']} - {result['variable']}: "
              f"MAPE={result['test_mape']*100:.2f}% | R²={result['test_r2']:.4f}")

    print(f"\n[SUMMARY] {target_met_count}/{len(results)} models met MAPE < 2% target")

    print("\n[OUTPUT FILES]")
    print("- models/plant*_*_finetuned.pkl")
    print("- outputs/shap_finetuned/plant*_*_shap_summary.png")
    print("- outputs/shap_finetuned/plant*_*_feature_importance.png")
    print("\nFine-tuned models ready for production!")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
