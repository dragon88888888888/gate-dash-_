"""
FastAPI Backend for Gate Group Smart Intelligence Dashboard
Serves predictions, Gemini AI queries, and PDF exports
"""

from fastapi import FastAPI, HTTPException, UploadFile, File
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel
from typing import Optional, Literal
import os

app = FastAPI(
    title="Gate Group Smart Intelligence API",
    description="Consumption prediction and AI-powered insights",
    version="1.0.0"
)

# CORS configuration for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:3000"],  # Next.js default port
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Request/Response Models
class PredictionRequest(BaseModel):
    plant_id: int  # 1 or 2
    target: Literal["flights", "passengers"]
    horizon: Literal["day", "week", "month", "3months"]

class PredictionResponse(BaseModel):
    plant_id: int
    target: str
    horizon: str
    predictions: list[float]
    dates: list[str]
    metrics: dict
    visualization_url: Optional[str] = None

class FoodConsumptionRequest(BaseModel):
    passengers: int
    flight_type: Literal["Business", "Economy"]
    service_type: str
    product_ids: list[str]

class FoodConsumptionResponse(BaseModel):
    products: list[str]
    predicted_consumption: list[float]
    recommendation: str

class TextQueryRequest(BaseModel):
    query: str

class AudioQueryRequest(BaseModel):
    audio_base64: str  # Audio file in base64

class QueryResponse(BaseModel):
    answer: str
    audio_response_url: Optional[str] = None  # URL to audio response

class PDFExportRequest(BaseModel):
    plant_id: int
    target: str
    predictions: list[float]
    dates: list[str]
    include_metrics: bool = True


# Health check
@app.get("/")
async def root():
    return {
        "message": "Gate Group Smart Intelligence API",
        "status": "active",
        "endpoints": {
            "predictions": "/api/predict",
            "food_consumption": "/api/food-consumption",
            "text_query": "/api/query/text",
            "audio_query": "/api/query/audio",
            "pdf_export": "/api/export/pdf"
        }
    }

@app.get("/health")
async def health_check():
    return {"status": "healthy"}


# Import routers (will be created separately)
from .prediction import router as prediction_router
from .gemini import router as gemini_router

# voice_chat depends on optional `speech_recognition`. Import it only if available
try:
    from .voice_chat import router as voice_router
except ModuleNotFoundError:
    voice_router = None

from .gemini_live import router as gemini_live_router
from .pdf_export import router as pdf_router

# inventory router for OCR and barcode scanning
try:
    from .inventory import router as inventory_router
    inventory_available = True
except Exception as e:
    print(f"⚠ inventory router not loaded: {e}")
    inventory_available = False

# productivity router for LangGraph agent
try:
    from .productivity import router as productivity_router
    productivity_available = True
except Exception as e:
    print(f"⚠ productivity router not loaded: {e}")
    productivity_available = False

app.include_router(prediction_router, prefix="/api", tags=["Predictions"])
app.include_router(gemini_router, prefix="/api", tags=["AI Queries (Text)"])
if voice_router:
    app.include_router(voice_router, prefix="/api", tags=["AI Queries (Voice - STT+TTS)"])
else:
    print("⚠ voice_chat router not loaded (missing dependency 'speech_recognition'). Skipping STT/TTS endpoints.")

app.include_router(gemini_live_router, prefix="/api", tags=["Live Audio (Native)"])
app.include_router(pdf_router, prefix="/api", tags=["Export"])

if inventory_available:
    app.include_router(inventory_router, prefix="/api/inventory", tags=["Inventory - OCR & Barcode"])
else:
    print("⚠ inventory router not loaded. OCR and barcode scanning endpoints unavailable.")

if productivity_available:
    app.include_router(productivity_router, prefix="/api/productivity", tags=["Productivity Analysis"])
else:
    print("⚠ productivity router not loaded. Productivity analysis endpoints unavailable.")
