# Gate Group Smart Intelligence - Backend API

FastAPI backend que sirve predicciones ML, consultas con Gemini AI, y exportación PDF.

## Features

- **Time Series Predictions** - Predicciones de vuelos y pasajeros
- **Food Consumption Predictions** - Reduce desperdicio de alimentos
- **Gemini AI Integration** - Consultas por texto y audio
- **PDF Export** - Reportes descargables

## Setup

### 1. Configurar API Key de Gemini

```bash
# Windows
set GEMINI_API_KEY=your_gemini_api_key_here

# Linux/Mac
export GEMINI_API_KEY=your_gemini_api_key_here
```

O crear archivo `.env`:
```
GEMINI_API_KEY=your_key_here
```

### 2. Iniciar el servidor

```bash
cd backend
python run.py
```

El servidor correrá en: `http://localhost:8000`

## API Endpoints

### Health Check
```bash
GET /health
```

### Predictions

**Predicción de Series de Tiempo**
```bash
POST /api/predict
{
  "plant_id": 1,
  "target": "flights",
  "horizon": "week"
}
```

**Predicción de Consumo de Alimentos**
```bash
POST /api/food-consumption
{
  "passengers": 150,
  "flight_type": "Business",
  "service_type": "Bistro",
  "product_ids": ["SNK001", "BVG002"]
}
```

### AI Queries

**Consulta de Texto**
```bash
POST /api/query/text
{
  "query": "¿Cuál es la predicción para la próxima semana?"
}
```

**Consulta de Audio con Live API** (Native Audio - IMPLEMENTADO)
```bash
POST /api/live/audio/query
# Multipart form-data con archivo audio
# Usa Live API con WebSockets para procesamiento nativo
```

**WebSocket Audio Streaming** (Tiempo Real)
```bash
WS /api/ws/audio
# Conexión WebSocket bidireccional
# Cliente envia audio chunks (16-bit PCM, 16kHz)
# Servidor responde con texto en tiempo real
```

**Status de Live API**
```bash
GET /api/live/status
# Verifica que Live API esté configurada y funcionando
```

> **Implementación de Audio Nativo:**
> El modelo `gemini-2.5-flash-native-audio-preview-09-2025` ahora está completamente integrado.
> Ver `backend/api/gemini_live.py` para la implementación.
> Formato de audio requerido: 16-bit PCM, 16kHz, mono
> Documentación: https://ai.google.dev/gemini-api/docs/live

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

## Documentation

Documentación interactiva (Swagger UI): `http://localhost:8000/docs`

## Models Status

```bash
GET /api/models/status
```

Returns:
- Plant 1 Flights: 2.59% MAPE
- Plant 1 Passengers: 1.61% MAPE ✓
- Plant 2 Flights: 4.04% MAPE
- Food Consumption: 1.87% MAPE ✓

## Architecture

```
backend/
├── api/
│   ├── main.py          # FastAPI app
│   ├── prediction.py    # Prediction endpoints
│   ├── gemini.py        # Gemini AI integration
│   └── pdf_export.py    # PDF generation
├── models/
│   └── loader.py        # Model loader (caching)
├── run.py               # Startup script
└── README.md
```

## Tech Stack

- **FastAPI** - Modern Python API framework
- **XGBoost** - ML models
- **Gemini 2.5 Flash** - AI queries with native audio
- **ReportLab** - PDF generation
