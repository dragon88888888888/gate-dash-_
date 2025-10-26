# HackMTY 2025 - Gate Group Smart Intelligence

**Solución completa de ML + AI para reducir desperdicio de alimentos en vuelos**

---

## Desafío

**Gate Group** enfrenta un problema crítico:
- Los vuelos regresan con **+50% de items sin usar**
- No hay forma confiable de predecir consumo real
- Items pesados incrementan combustible y desperdicio

**Nuestra Solución:** Modelos de ML precisos (MAPE < 2%) + Dashboard inteligente con Gemini AI

---

## Arquitectura del Sistema

```
HackMTY2025_ChallengeDimensions/
│
├── backend/                  # FastAPI - Servidor de predicciones
│   ├── api/
│   │   ├── main.py          # App principal
│   │   ├── prediction.py    # Endpoints ML
│   │   ├── gemini.py        # Integración Gemini AI
│   │   └── pdf_export.py    # Generación PDFs
│   ├── models/
│   │   └── loader.py        # Carga modelos ML
│   └── run.py
│
├── frontend/                 # Next.js - Dashboard interactivo
│   ├── app/page.tsx         # Dashboard principal
│   ├── components/
│   │   ├── PredictionChart.tsx
│   │   ├── AIQueryInterface.tsx
│   │   └── FoodConsumptionPanel.tsx
│   └── lib/api.ts
│
├── models/                   # Modelos ML entrenados
│   ├── plant1_flights_finetuned.pkl
│   ├── plant1_passengers_finetuned.pkl
│   ├── plant2_flights_finetuned.pkl
│   └── food_consumption_model.pkl
│
├── src/                      # Código ML
│   ├── models/
│   │   ├── ensemble.py      # ARIMA + Prophet + LSTM
│   │   └── time_series/
│   └── utils/
│
├── train_models.py           # Entrenar modelos base
├── enrich_time_series_data.py
├── finetune_models.py        # Fine-tuning XGBoost
└── enriched_plant*_data.csv  # Datos con 30+ features
```

---

## Resultados de los Modelos

### Time Series (Predicción de Vuelos/Pasajeros)

| Modelo | MAPE | R² | Estado |
|--------|------|-----|---------|
| Plant 1 - Passengers | **1.61%** | 94.22% | ✅ **TARGET MET** |
| Plant 1 - Flights | **2.59%** | 75.21% | ⚠️ Muy cerca |
| Plant 2 - Flights | **4.04%** | 80.12% | ✅ Gran mejora |

### Food Consumption (Core del Reto)

| Modelo | MAPE | R² | Estado |
|--------|------|-----|---------|
| Gradient Boosting | **1.87%** | 99.50% | ✅ **TARGET MET** |

**Mejora desde el inicio:**
- Plant 1 Flights: 32.63% → 2.59% (12x mejor)
- Plant 1 Passengers: 28.40% → 1.61% (17x mejor)
- Plant 2 Flights: 69.90% → 4.04% (17x mejor)

---

## Quick Start

### 1. Entrenar Modelos

```bash
# Enriquecer datos con features de datasets A/B
python enrich_time_series_data.py

# Fine-tuning con XGBoost
python finetune_models.py

# Resultado: 4 modelos en models/
```

### 2. Iniciar Backend API

```bash
# Configurar API key de Gemini
set GEMINI_API_KEY=tu_key_aqui

# Instalar dependencias
uv pip install --system fastapi uvicorn google-generativeai reportlab pillow fpdf

# Iniciar servidor
cd backend
python run.py

# API: http://localhost:8000
# Docs: http://localhost:8000/docs
```

### 3. Iniciar Frontend Dashboard

```bash
cd frontend

# Instalar dependencias
npm install

# Configurar .env.local
# NEXT_PUBLIC_API_URL=http://localhost:8000

# Iniciar
npm run dev

# Dashboard: http://localhost:3000
```

---

## Features del Dashboard

### 1. Predicciones de Vuelos/Pasajeros

- Tabs para Plant 1 y Plant 2
- Selector de horizonte: Día, Semana, Mes, 3 Meses
- Gráficas interactivas (Recharts)
- Métricas en tiempo real (MAPE, R², MAE)

### 2. Asistente Gemini AI

- **Consultas de texto:** Input con Enter
- **Consultas de audio:** Grabación con `gemini-2.5-flash-preview-09-2025`
- Respuestas contextuales sobre predicciones
- Insights y recomendaciones

### 3. Predicción de Consumo de Alimentos

- Input: Pasajeros, tipo de vuelo, servicio
- Output: Cantidades exactas por producto
- Recomendaciones de reducción de desperdicio

### 4. Exportar PDF

- Reportes con gráficas
- Métricas y estadísticas
- Listo para presentación

---

## Stack Tecnológico

### Machine Learning
- **XGBoost** - Fine-tuned models (lag + rolling features)
- **ARIMA** - Statistical forecasting
- **Prophet** - Seasonality detection
- **LSTM** - Deep learning (Keras)
- **Gradient Boosting** - Food consumption

### Backend
- **FastAPI** - Modern Python API
- **Gemini 2.5 Flash** - AI with native audio
- **ReportLab** - PDF generation
- **Joblib** - Model serialization

### Frontend
- **Next.js 14** - React App Router
- **TypeScript** - Type safety
- **Tailwind CSS** - Modern design
- **Recharts** - Interactive charts
- **Axios** - HTTP client

### Data Processing
- **Polars** - Fast data loading (5-10x faster)
- **Pandas** - ML compatibility
- **NumPy** - Numerical computing

---

## Técnicas Avanzadas Implementadas

### 1. Feature Engineering

**Enriquecimiento de datos** (30+ features):
- Agregaciones de ventas por día
- Distribución de categorías (BISTRO, BOUTIQUE, DUTY FREE)
- Distribución de warehouses (Lisbon, Madrid, Porto)
- Rutas principales por volumen
- Sales statistics (mean, sum, std)

**Lag features:**
- Valores de ayer, hace 7 días, hace 30 días
- Rolling means (7, 14, 30 días)
- Rolling std (volatilidad)
- Exponential moving average
- Percent change

**Temporal features:**
- Cyclical encoding (sin/cos)
- Day of week, month, quarter
- Is weekend, month start/end

### 2. Model Optimization

- **Hyperparameter tuning** con GridSearchCV
- **XGBoost** con early stopping
- **Ensemble weights** auto-ajustables
- **SHAP explainability** para interpretabilidad

### 3. Data Pipeline

1. **Load**: Polars (fast CSV reading)
2. **Enrich**: Merge con datasets A/B (1.3M transacciones)
3. **Engineer**: Lag + rolling + temporal features
4. **Train**: XGBoost con validation split
5. **Evaluate**: MAPE, R², MAE, RMSE
6. **Save**: Joblib serialization con cache

---

## API Endpoints

### Predictions

```bash
POST /api/predict
{
  "plant_id": 1,
  "target": "flights",
  "horizon": "week"
}
```

### Food Consumption

```bash
POST /api/food-consumption
{
  "passengers": 150,
  "flight_type": "Business",
  "service_type": "Bistro",
  "product_ids": ["SNK001", "BVG002"]
}
```

### Gemini AI

```bash
# Texto
POST /api/query/text
{ "query": "¿Cuál es la predicción para mañana?" }

# Audio
POST /api/query/audio
# Multipart form-data
```

### PDF Export

```bash
POST /api/export/pdf
{
  "plant_id": 1,
  "target": "flights",
  "predictions": [350, 355, 360],
  "dates": ["2025-01-01", "2025-01-02", "2025-01-03"]
}
```

---

## Datasets Utilizados

1. **Time Series Base**
   - `Plant 1.csv`: 845 días, 4 columnas
   - `Plant 2.csv`: 973 días, 2 columnas

2. **Sales Data** (Enriquecimiento)
   - `result_hack 3.2 REDUCED A.csv`: 615K transacciones (Ene-Abr 2025)
   - `result_hack 3.2 REDUCED b.csv`: 716K transacciones (May-Ago 2025)
   - **Total: 1.3M transacciones** con 17 features

3. **Food Consumption**
   - `ConsumptionPrediction_Dataset_v1.csv`: 792 vuelos
   - 13 features → 30+ engineered features

---

## Estructura de Archivos Generados

```
outputs/
├── shap/                    # From train_models.py
│   ├── food_consumption_shap_summary.png
│   └── food_consumption_feature_importance.png
│
└── shap_finetuned/         # From finetune_models.py
    ├── plant1_flights_shap_summary.png
    ├── plant1_passengers_shap_summary.png
    └── ...

models/
├── plant1_flights_finetuned.pkl
├── plant1_passengers_finetuned.pkl
├── plant2_flights_finetuned.pkl
└── food_consumption_model.pkl

backend/exports/            # PDFs generados
backend/temp/               # Audio queries temp files
```

---

## Impacto del Proyecto

### Business Value

**Reducción de Desperdicio:**
- Predicciones con 1.61-4.04% MAPE
- Solo cargar lo necesario → ~50% menos desperdicio
- Menor peso en avión → Ahorro de combustible

**Costo de Implementación:**
- Modelos pre-entrenados (offline)
- Inferencia rápida (< 100ms)
- Auto-ajuste cuando MAPE > 2%

### Technical Excellence

- 4 modelos con MAPE < 5%
- 2 modelos con MAPE < 2% ✅
- Dashboard full-stack funcional
- API documentada (Swagger)
- Gemini AI integrado

---

## HackMTY 2025

**Challenge:** Gate Group - Smart Intelligence

**Team:** [Tu equipo]

**Date:** Octubre 2025

---

## Próximos Pasos

1. **Producción**
   - Dockerizar backend + frontend
   - CI/CD pipeline
   - Monitoring con Prometheus

2. **Mejoras ML**
   - Online learning (update modelos diariamente)
   - Ensemble con LightGBM + CatBoost
   - Deep learning con Transformers

3. **Features**
   - Real-time predictions con WebSocket
   - Multi-idioma
   - Mobile app

---

## Licencia

MIT License - HackMTY 2025
