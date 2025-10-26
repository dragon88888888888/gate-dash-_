"""
Voice Chat API - Simplified approach using STT + Gemini + TTS
"""

import os
import base64
import tempfile
import wave
from pathlib import Path
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, UploadFile, File, HTTPException
from google import genai
from google.genai import types
import speech_recognition as sr

router = APIRouter()

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
TEXT_MODEL_ID = "models/gemini-2.0-flash-exp"
TTS_MODEL_ID = "models/gemini-2.5-flash-preview-tts"

SYSTEM_CONTEXT = """You are an AI assistant for Gate Group's Smart Intelligence Dashboard.

Your role is to help analyze and explain:
- Flight and passenger predictions
- Food consumption forecasts to reduce waste
- Performance metrics (MAPE, R², MAE, RMSE)

Be concise, helpful, and focus on actionable insights. Answer in Spanish.
"""


def transcribe_audio(audio_bytes: bytes) -> str:
    """Convert audio bytes to text using speech recognition"""
    # Save to temp WAV file
    with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
        temp_path = temp_file.name
        temp_file.write(audio_bytes)

    try:
        recognizer = sr.Recognizer()
        with sr.AudioFile(temp_path) as source:
            audio_data = recognizer.record(source)
            # Use Google Speech Recognition (free)
            text = recognizer.recognize_google(audio_data, language="es-ES")
            return text
    finally:
        Path(temp_path).unlink()


def get_gemini_response(text: str) -> str:
    """Get text response from Gemini"""
    client = genai.Client(api_key=GEMINI_API_KEY)

    response = client.models.generate_content(
        model=TEXT_MODEL_ID,
        contents=f"{SYSTEM_CONTEXT}\n\nUser: {text}\n\nAssistant:",
    )

    return response.text


def text_to_speech(text: str) -> bytes:
    """Convert text to speech using Gemini TTS"""
    client = genai.Client(api_key=GEMINI_API_KEY)

    response = client.models.generate_content(
        model=TTS_MODEL_ID,
        contents=f"Say in a friendly tone: {text}",
        config=types.GenerateContentConfig(
            response_modalities=["AUDIO"],
            speech_config=types.SpeechConfig(
                voice_config=types.VoiceConfig(
                    prebuilt_voice_config=types.PrebuiltVoiceConfig(
                        voice_name='Kore',
                    )
                )
            ),
        )
    )

    # Extract audio data
    audio_data = response.candidates[0].content.parts[0].inline_data.data
    return audio_data


@router.post("/voice/query")
async def voice_query(audio_file: UploadFile = File(...)):
    """
    Process voice query:
    1. Convert audio to text (STT)
    2. Get response from Gemini
    3. Convert response to speech (TTS)
    4. Return audio
    """
    if not GEMINI_API_KEY:
        raise HTTPException(status_code=500, detail="GEMINI_API_KEY not configured")

    try:
        # Read audio file
        audio_bytes = await audio_file.read()

        # Step 1: Transcribe audio to text
        print("🎤 Transcribing audio...")
        user_text = transcribe_audio(audio_bytes)
        print(f"📝 User said: {user_text}")

        # Step 2: Get Gemini response
        print("🤖 Getting Gemini response...")
        response_text = get_gemini_response(user_text)
        print(f"💬 Gemini response: {response_text[:100]}...")

        # Step 3: Convert to speech
        print("🔊 Converting to speech...")
        audio_response = text_to_speech(response_text)
        print(f"✅ Generated {len(audio_response)} bytes of audio")

        return {
            "user_text": user_text,
            "response_text": response_text,
            "audio": base64.b64encode(audio_response).decode(),
            "mime_type": "audio/pcm;rate=24000"
        }

    except Exception as e:
        print(f"❌ Error: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@router.websocket("/ws/voice")
async def websocket_voice_chat(websocket: WebSocket):
    """
    WebSocket endpoint for voice chat
    Receives audio, transcribes, gets response, and sends back TTS audio
    """
    await websocket.accept()

    if not GEMINI_API_KEY:
        await websocket.send_json({"error": "GEMINI_API_KEY not configured"})
        await websocket.close()
        return

    audio_buffer = bytearray()

    try:
        while True:
            message = await websocket.receive()

            if "bytes" in message:
                # Accumulate audio
                audio_buffer.extend(message["bytes"])
                print(f"📡 Received {len(message['bytes'])} bytes (total: {len(audio_buffer)})")

            elif "text" in message:
                text = message["text"]

                if text == "END_TURN" and len(audio_buffer) > 0:
                    print(f"🎤 Processing {len(audio_buffer)} bytes of audio...")

                    try:
                        # Convert buffer to WAV
                        with tempfile.NamedTemporaryFile(suffix=".wav", delete=False) as temp_file:
                            temp_path = temp_file.name
                            with wave.open(temp_path, "wb") as wf:
                                wf.setnchannels(1)
                                wf.setsampwidth(2)
                                wf.setframerate(16000)
                                wf.writeframes(bytes(audio_buffer))

                        # Transcribe
                        user_text = transcribe_audio(Path(temp_path).read_bytes())
                        print(f"📝 User: {user_text}")
                        await websocket.send_json({"type": "transcript", "text": user_text})

                        # Get response
                        response_text = get_gemini_response(user_text)
                        print(f"💬 Gemini: {response_text[:100]}...")
                        await websocket.send_json({"type": "text", "content": response_text})

                        # Convert to speech
                        audio_response = text_to_speech(response_text)
                        print(f"🔊 Sending {len(audio_response)} bytes of audio")
                        await websocket.send_json({
                            "type": "audio",
                            "content": base64.b64encode(audio_response).decode(),
                            "mime_type": "audio/pcm;rate=24000"
                        })

                        # Clean up
                        Path(temp_path).unlink()
                        audio_buffer.clear()

                    except Exception as e:
                        print(f"❌ Error processing: {e}")
                        await websocket.send_json({"type": "error", "message": str(e)})
                        audio_buffer.clear()

                elif text == "START":
                    audio_buffer.clear()
                    print("▶️ Started new recording")

    except WebSocketDisconnect:
        print("Client disconnected")
    except Exception as e:
        print(f"Error: {e}")
        try:
            await websocket.send_json({"error": str(e)})
        except:
            pass
    finally:
        try:
            await websocket.close()
        except:
            pass
