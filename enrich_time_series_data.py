"""
Enrich Time Series Data with Features from Sales Datasets A/B
Creates aggregated daily features to improve time series model performance
"""

import pandas as pd
import numpy as np
from pathlib import Path

def load_and_merge_sales_data():
    """Load and merge sales datasets A and B"""
    print("\n[LOAD] Loading sales datasets A and B...")

    df_a = pd.read_csv("result_hack 3.2 REDUCED A.csv")
    df_b = pd.read_csv("result_hack 3.2 REDUCED b.csv")

    # Merge
    df = pd.concat([df_a, df_b], ignore_index=True)

    # Parse date
    df['FECHA'] = pd.to_datetime(df['FECHA'])

    print(f"[OK] Loaded {len(df):,} transactions")
    print(f"[OK] Date range: {df['FECHA'].min()} to {df['FECHA'].max()}")

    return df


def create_daily_aggregates(sales_df):
    """
    Aggregate sales data by day to create enriched features

    Returns:
        DataFrame with daily aggregated features
    """
    print("\n[AGGREGATE] Creating daily features...")

    # Group by date
    daily_agg = sales_df.groupby('FECHA').agg({
        'FLIGHT KEY': 'nunique',  # Number of unique flights per day
        'PASSENGERS': 'sum',       # Total passengers per day
        'SALES': ['mean', 'sum', 'std'],  # Sales statistics
        'LOST SALES': ['mean', 'sum'],     # Lost sales
    }).reset_index()

    # Flatten multi-level columns
    daily_agg.columns = ['date', 'num_flights', 'total_passengers',
                         'avg_sales', 'total_sales', 'std_sales',
                         'avg_lost_sales', 'total_lost_sales']

    # Category distribution (BISTRO, BOUTIQUE, DUTY FREE)
    category_pivot = sales_df.groupby(['FECHA', 'CATEGORY']).size().unstack(fill_value=0)
    category_pivot = category_pivot.div(category_pivot.sum(axis=1), axis=0)  # Normalize to percentages
    category_pivot = category_pivot.add_prefix('pct_category_').reset_index()
    category_pivot.columns = ['date'] + [col.lower() for col in category_pivot.columns[1:]]

    # Warehouse distribution (Lisbon, Madrid)
    warehouse_pivot = sales_df.groupby(['FECHA', 'WAREHOUSE']).size().unstack(fill_value=0)
    warehouse_pivot = warehouse_pivot.div(warehouse_pivot.sum(axis=1), axis=0)
    warehouse_pivot = warehouse_pivot.add_prefix('pct_warehouse_').reset_index()
    warehouse_pivot.columns = ['date'] + [col.lower() for col in warehouse_pivot.columns[1:]]

    # Top routes (origin-destination pairs)
    sales_df['route'] = sales_df['ORIGEN'] + '-' + sales_df['DESTINO']
    route_counts = sales_df.groupby(['FECHA', 'route']).size().reset_index(name='count')

    # Get top route per day
    top_routes = route_counts.loc[route_counts.groupby('FECHA')['count'].idxmax()]
    top_routes = top_routes[['FECHA', 'route', 'count']].rename(
        columns={'FECHA': 'date', 'route': 'top_route', 'count': 'top_route_flights'}
    )

    # Merge all aggregates
    enriched = daily_agg.merge(category_pivot, on='date', how='left')
    enriched = enriched.merge(warehouse_pivot, on='date', how='left')
    enriched = enriched.merge(top_routes, on='date', how='left')

    # Fill NaN with 0
    enriched = enriched.fillna(0)

    print(f"[OK] Created {len(enriched.columns)} features per day")
    print(f"[OK] Date range: {enriched['date'].min()} to {enriched['date'].max()}")

    return enriched


def merge_with_plant_data(enriched_daily, plant_df, plant_id):
    """
    Merge enriched daily features with plant time series data

    Args:
        enriched_daily: Aggregated daily features from sales data
        plant_df: Plant time series data (flights, passengers)
        plant_id: 1 or 2

    Returns:
        Merged DataFrame with all features
    """
    print(f"\n[MERGE] Merging with Plant {plant_id} data...")

    # Plant df already has 'date' column from main()
    # Just ensure it's a datetime
    plant_df['date'] = pd.to_datetime(plant_df['date'])

    # Merge on date
    merged = plant_df.merge(enriched_daily, on='date', how='left')

    # Handle missing values (dates in plant data but not in sales data)
    # Forward fill to propagate last known values
    merged = merged.fillna(method='ffill').fillna(0)

    print(f"[OK] Merged data shape: {merged.shape}")
    print(f"[OK] Features: {list(merged.columns)}")

    return merged


def save_enriched_data(merged_df, plant_id):
    """Save enriched data to CSV"""
    output_path = f"enriched_plant{plant_id}_data.csv"
    merged_df.to_csv(output_path, index=False)
    print(f"[SAVE] Saved to {output_path}")
    return output_path


def main():
    """Main enrichment pipeline"""

    print("="*80)
    print("TIME SERIES DATA ENRICHMENT")
    print("="*80)

    # Load sales data
    sales_df = load_and_merge_sales_data()

    # Create daily aggregates
    enriched_daily = create_daily_aggregates(sales_df)

    # Load plant data
    print("\n[LOAD] Loading plant time series data...")
    plant1_df = pd.read_csv("Hackatlon Consumption and Estimation - Gategroup Dataset 1 de 2_Plant 1.csv")
    plant2_df = pd.read_csv("Hackatlon Consumption and Estimation - Gategroup Dataset 1 de 2_Plant 2.csv")

    # Parse dates
    plant1_df['day'] = pd.to_datetime(plant1_df['day'], format='%Y%m%d')
    plant2_df['day'] = pd.to_datetime(plant2_df['day'])

    # Rename 'day' to 'date' for consistency
    plant1_df = plant1_df.rename(columns={'day': 'date'})
    plant2_df = plant2_df.rename(columns={'day': 'date'})

    print(f"[OK] Plant 1: {plant1_df.shape}")
    print(f"[OK] Plant 2: {plant2_df.shape}")

    # Merge with enriched data
    plant1_enriched = merge_with_plant_data(enriched_daily, plant1_df, plant_id=1)
    plant2_enriched = merge_with_plant_data(enriched_daily, plant2_df, plant_id=2)

    # Save enriched datasets
    path1 = save_enriched_data(plant1_enriched, plant_id=1)
    path2 = save_enriched_data(plant2_enriched, plant_id=2)

    print("\n" + "="*80)
    print("ENRICHMENT COMPLETE")
    print("="*80)
    print(f"\n[OUTPUT FILES]")
    print(f"- {path1}")
    print(f"- {path2}")
    print(f"\n[NEXT STEP]")
    print("Use these enriched datasets to train time series models with improved MAPE")
    print("="*80 + "\n")

    # Display sample
    print("\n[SAMPLE] Plant 1 Enriched Data (first 3 rows):")
    print(plant1_enriched.head(3))
    print(f"\nTotal features: {len(plant1_enriched.columns)}")


if __name__ == "__main__":
    main()
