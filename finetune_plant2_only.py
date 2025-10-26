"""Quick script to fine-tune Plant 2 only"""
from finetune_models import train_xgboost_with_tuning

print("\n" + "="*80)
print("FINE-TUNING PLANT 2 ONLY")
print("="*80)

result = train_xgboost_with_tuning(
    plant_id=2,
    target_variable="flights",
    tune_hyperparams=False  # Skip tuning to save time
)

print("\n" + "="*80)
print(f"[FINAL] Plant 2 - flights: MAPE={result['metrics']['test']['mape']*100:.2f}% | R²={result['metrics']['test']['r2']:.4f}")
print("="*80)
