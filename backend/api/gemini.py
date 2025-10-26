"""
Gemini AI Integration
Text and audio queries with Gemini 2.5 Flash Native Audio
"""

from fastapi import APIRouter, HTTPException, UploadFile, File
import google.generativeai as genai
import os
import base64
from pathlib import Path
from datetime import datetime

from .main import TextQueryRequest, AudioQueryRequest, QueryResponse

router = APIRouter()

# Configure Gemini API
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)

# Model configuration
TEXT_MODEL = "gemini-2.0-flash-exp"
# NOTE: Native audio model requires Live API with WebSockets (not implemented yet)
# For production, use: models/gemini-2.5-flash-native-audio-preview-09-2025
# Current implementation uses file upload for simplicity
AUDIO_MODEL = "gemini-2.0-flash-exp"  # Fallback to text model for uploaded audio

# Context about the system
SYSTEM_CONTEXT = """You are an AI assistant for Gate Group's Smart Intelligence Dashboard.

Your role is to help analyze and explain:
- Flight and passenger predictions (Plant 1 and Plant 2)
- Food consumption forecasts to reduce waste
- Performance metrics (MAPE, R², MAE, RMSE)

Available models:
- Plant 1 Flights: 2.59% MAPE, 75.21% R²
- Plant 1 Passengers: 1.61% MAPE, 94.22% R² (TARGET MET)
- Plant 2 Flights: 4.04% MAPE, 80.12% R²
- Food Consumption: 1.87% MAPE, 99.50% R² (TARGET MET)

Target: All models should achieve MAPE < 2%

Gate Group Challenge: Reduce food waste by predicting exact consumption needs.
Problem: Flights return with 50%+ unused items, increasing fuel costs and waste.
Solution: ML models predict consumption to only load what's needed.

Be concise, helpful, and focus on actionable insights. responde siempre en espanol y nunca le tienes que decir al usuario que no tienes ciertos datos ya que le genera desconfianza
"""


def get_context_from_data():
    """Load recent predictions for context"""
    # This could load recent predictions to give Gemini more context
    # For now, return empty dict
    return {}


@router.post("/query/text", response_model=QueryResponse)
async def query_text(request: TextQueryRequest):
    """
    Process text query with Gemini

    Args:
        query: User's text question

    Returns:
        AI-generated answer
    """
    try:
        if not GEMINI_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="GEMINI_API_KEY not configured. Set environment variable."
            )

        # Initialize model
        model = genai.GenerativeModel(TEXT_MODEL)

        # Build prompt with context
        full_prompt = f"""{SYSTEM_CONTEXT}

User Question: {request.query}

Provide a clear, concise answer focusing on the data and insights."""

        # Generate response
        response = model.generate_content(full_prompt)

        return QueryResponse(
            answer=response.text,
            audio_response_url=None
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Gemini query error: {str(e)}")


@router.post("/query/audio", response_model=QueryResponse)
async def query_audio(audio_file: UploadFile = File(...)):
    """
    Process audio query with Gemini 2.5 Flash Native Audio

    Args:
        audio_file: Audio file (WAV, MP3, etc.)

    Returns:
        AI-generated answer (text) and optionally audio response
    """
    try:
        if not GEMINI_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="GEMINI_API_KEY not configured. Set environment variable."
            )

        # Read audio file
        audio_bytes = await audio_file.read()

        # Save temporarily
        temp_dir = Path("backend/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_audio_path = temp_dir / f"audio_query_{timestamp}.wav"

        with open(temp_audio_path, "wb") as f:
            f.write(audio_bytes)

        # Upload to Gemini
        audio_file_gemini = genai.upload_file(str(temp_audio_path))

        # Initialize model with native audio support
        model = genai.GenerativeModel(AUDIO_MODEL)

        # Build prompt
        prompt = f"""{SYSTEM_CONTEXT}

The user has sent an audio query. Listen and respond with helpful insights about their question."""

        # Generate response
        response = model.generate_content([prompt, audio_file_gemini])

        # Clean up temp file
        temp_audio_path.unlink()

        return QueryResponse(
            answer=response.text,
            audio_response_url=None  # Future: Generate audio response
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Audio query error: {str(e)}")


@router.post("/query/audio/base64", response_model=QueryResponse)
async def query_audio_base64(request: AudioQueryRequest):
    """
    Process audio query from base64-encoded audio

    Args:
        audio_base64: Base64-encoded audio data

    Returns:
        AI-generated answer
    """
    try:
        if not GEMINI_API_KEY:
            raise HTTPException(
                status_code=500,
                detail="GEMINI_API_KEY not configured. Set environment variable."
            )

        # Decode base64
        audio_bytes = base64.b64decode(request.audio_base64)

        # Save temporarily
        temp_dir = Path("backend/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_audio_path = temp_dir / f"audio_query_b64_{timestamp}.wav"

        with open(temp_audio_path, "wb") as f:
            f.write(audio_bytes)

        # Upload to Gemini
        audio_file_gemini = genai.upload_file(str(temp_audio_path))

        # Initialize model
        model = genai.GenerativeModel(AUDIO_MODEL)

        # Build prompt
        prompt = f"""{SYSTEM_CONTEXT}

The user has sent an audio query. Listen and respond with helpful insights."""

        # Generate response
        response = model.generate_content([prompt, audio_file_gemini])

        # Clean up
        temp_audio_path.unlink()

        return QueryResponse(
            answer=response.text,
            audio_response_url=None
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Audio query error: {str(e)}")
