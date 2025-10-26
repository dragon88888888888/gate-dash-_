"""
Gemini Live API - Native Audio Implementation Example
Model: gemini-2.5-flash-native-audio-preview-09-2025

This file shows how to properly use the native audio model with WebSockets.
For production, replace the simple file upload approach in gemini.py with this implementation.

Requirements:
    pip install google-genai librosa soundfile asyncio

Documentation:
    https://ai.google.dev/gemini-api/docs/live
"""

import asyncio
import os
import librosa
import soundfile as sf
from google import genai

# Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
MODEL_ID = "models/gemini-2.5-flash-native-audio-preview-09-2025"


async def process_audio_with_live_api(audio_file_path: str, prompt: str) -> str:
    """
    Process audio using Gemini Live API with WebSockets

    Args:
        audio_file_path: Path to audio file
        prompt: Text prompt/context for the audio

    Returns:
        AI response as text
    """

    # Initialize client
    client = genai.Client(api_key=GEMINI_API_KEY)

    # Configure for audio response
    config = {
        "response_modalities": ["AUDIO"],  # or ["TEXT"] for text-only
    }

    # Load and convert audio to required format
    # Native audio requires: 16-bit PCM, 16kHz, mono
    audio_data, sample_rate = librosa.load(audio_file_path, sr=16000, mono=True)

    # Convert to 16-bit PCM
    audio_pcm = (audio_data * 32767).astype('int16')

    # Create Live API session
    async with client.aio.live.connect(model=MODEL_ID, config=config) as session:

        # Send text prompt
        await session.send(prompt, end_of_turn=False)

        # Send audio data
        # Note: For large files, chunk the audio
        chunk_size = 16000  # 1 second chunks
        for i in range(0, len(audio_pcm), chunk_size):
            chunk = audio_pcm[i:i+chunk_size]
            await session.send({
                "data": chunk.tobytes(),
                "mime_type": "audio/pcm"
            })

        # End turn
        await session.send(end_of_turn=True)

        # Receive responses
        response_text = ""
        async for response in session.receive():
            if response.text:
                response_text += response.text

            # If audio response is enabled, you'd also receive audio data here
            if hasattr(response, 'audio'):
                # Save or process audio response
                pass

        return response_text


async def text_query_with_live_api(query: str) -> str:
    """
    Simple text query using Live API

    Args:
        query: User's question

    Returns:
        AI response
    """
    client = genai.Client(api_key=GEMINI_API_KEY)

    config = {
        "response_modalities": ["TEXT"],
    }

    async with client.aio.live.connect(model=MODEL_ID, config=config) as session:
        await session.send(query, end_of_turn=True)

        response_text = ""
        async for response in session.receive():
            if response.text:
                response_text += response.text

        return response_text


# FastAPI Integration Example

from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel

router = APIRouter()


class LiveAudioQueryRequest(BaseModel):
    prompt: str = "Analyze this audio and answer the question"


@router.post("/query/audio/live")
async def query_audio_live(
    audio_file: UploadFile = File(...),
    request: LiveAudioQueryRequest = LiveAudioQueryRequest()
):
    """
    Process audio query using Gemini Live API

    This is the CORRECT implementation for native audio model
    """
    try:
        # Save uploaded file temporarily
        temp_path = f"backend/temp/audio_live_{audio_file.filename}"

        with open(temp_path, "wb") as f:
            f.write(await audio_file.read())

        # Process with Live API
        response = await process_audio_with_live_api(temp_path, request.prompt)

        # Clean up
        os.remove(temp_path)

        return {
            "answer": response,
            "model": MODEL_ID
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Live API error: {str(e)}")


# WebSocket endpoint example for real-time audio streaming

from fastapi import WebSocket

@router.websocket("/ws/audio")
async def websocket_audio_stream(websocket: WebSocket):
    """
    WebSocket endpoint for real-time audio streaming with Gemini

    This allows bidirectional audio communication:
    - Client sends audio chunks
    - Server streams back AI audio responses
    """
    await websocket.accept()

    client = genai.Client(api_key=GEMINI_API_KEY)

    config = {
        "response_modalities": ["AUDIO"],
    }

    async with client.aio.live.connect(model=MODEL_ID, config=config) as session:
        try:
            while True:
                # Receive audio chunk from client
                data = await websocket.receive_bytes()

                # Send to Gemini
                await session.send({
                    "data": data,
                    "mime_type": "audio/pcm"
                })

                # Stream responses back to client
                async for response in session.receive():
                    if hasattr(response, 'audio'):
                        await websocket.send_bytes(response.audio)
                    if response.text:
                        await websocket.send_text(response.text)

        except Exception as e:
            print(f"WebSocket error: {e}")
        finally:
            await websocket.close()


# Usage Notes:

"""
To integrate this into the main FastAPI app:

1. Update backend/api/main.py:
   from .gemini_live_api_example import router as live_router
   app.include_router(live_router, prefix="/api/live", tags=["Live API"])

2. Update frontend to use WebSocket:
   const ws = new WebSocket('ws://localhost:8000/api/live/ws/audio');

3. Stream audio from browser microphone:
   navigator.mediaDevices.getUserMedia({ audio: true })
   .then(stream => {
       const mediaRecorder = new MediaRecorder(stream);
       mediaRecorder.ondataavailable = (e) => {
           ws.send(e.data);
       };
   });

4. Receive and play audio responses in real-time

See documentation: https://ai.google.dev/gemini-api/docs/live
"""
