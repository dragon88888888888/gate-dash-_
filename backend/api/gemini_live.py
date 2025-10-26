"""
Gemini Live API - Native Audio with WebSockets
Model: gemini-2.5-flash-native-audio-preview-09-2025
"""

import asyncio
import os
import base64
from pathlib import Path
from datetime import datetime
from typing import Optional

from fastapi import APIRouter, WebSocket, WebSocketDisconnect, HTTPException, UploadFile, File
from pydantic import BaseModel
import librosa
import soundfile as sf
from google import genai
from google.genai import types

router = APIRouter()

# Configuration
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY", "")
# Use regular Gemini model for text responses
TEXT_MODEL_ID = "models/gemini-2.0-flash-exp"
# Use TTS model for voice responses
TTS_MODEL_ID = "models/gemini-2.5-flash-preview-tts"
# Native audio Live model (used for realtime native audio sessions)
MODEL_ID = "models/gemini-2.5-flash-native-audio-preview-09-2025"

# System context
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

Gate Group Challenge: Reduce food waste by predicting exact consumption needs.

Be concise, helpful, and focus on actionable insights.
"""


class AudioQueryRequest(BaseModel):
    context: Optional[str] = SYSTEM_CONTEXT


async def convert_audio_to_pcm(audio_file_path: str) -> bytes:
    """
    Convert audio file to 16-bit PCM at 16kHz (required format for Live API)

    Args:
        audio_file_path: Path to audio file

    Returns:
        PCM audio data as bytes
    """
    # Load audio and resample to 16kHz mono
    audio_data, _ = librosa.load(audio_file_path, sr=16000, mono=True)

    # Convert to 16-bit PCM
    audio_pcm = (audio_data * 32767).astype('int16')

    return audio_pcm.tobytes()


@router.post("/live/audio/query")
async def query_audio_live(
    audio_file: UploadFile = File(...),
    context: str = SYSTEM_CONTEXT
):
    """
    Process audio query using Gemini Live API

    This uses the native audio model for best quality responses
    """
    if not GEMINI_API_KEY:
        raise HTTPException(
            status_code=500,
            detail="GEMINI_API_KEY not configured"
        )

    try:
        # Save uploaded file temporarily
        temp_dir = Path("backend/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_path = temp_dir / f"audio_live_{timestamp}.wav"

        with open(temp_path, "wb") as f:
            f.write(await audio_file.read())

        # Convert to PCM format
        pcm_data = await convert_audio_to_pcm(str(temp_path))

        # Initialize Gemini client
        client = genai.Client(api_key=GEMINI_API_KEY)

        # Configure for audio response (native-audio model requirement)
        config = types.LiveConnectConfig(
            response_modalities=["AUDIO"],
            system_instruction=context,
        )

        # Connect to Live API
        async with client.aio.live.connect(model=MODEL_ID, config=config) as session:
            # Send audio with proper format
            await session.send_realtime_input(
                audio=types.Blob(
                    data=pcm_data,
                    mime_type="audio/pcm;rate=16000"
                )
            )

            # Receive response
            response_text = ""
            async for response in session.receive():
                # Check for text in server_content
                if hasattr(response, 'server_content') and response.server_content:
                    if hasattr(response.server_content, 'model_turn') and response.server_content.model_turn:
                        for part in response.server_content.model_turn.parts:
                            if hasattr(part, 'text') and part.text:
                                response_text += part.text

        # Clean up temp file
        temp_path.unlink()

        return {
            "answer": response_text,
            "model": MODEL_ID
        }

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Live API error: {str(e)}")


@router.websocket("/ws/audio")
async def websocket_audio_stream(websocket: WebSocket):
    """
    WebSocket endpoint for real-time audio streaming

    Protocol:
    1. Client connects
    2. Client sends audio chunks (16-bit PCM, 16kHz)
    3. Server streams back text responses in real-time
    """
    await websocket.accept()

    if not GEMINI_API_KEY:
        await websocket.send_json({"error": "GEMINI_API_KEY not configured"})
        await websocket.close()
        return

    client = genai.Client(api_key=GEMINI_API_KEY)

    # Configuration for Live API with audio input and audio output
    # Note: The native-audio model requires AUDIO as response modality
    config = types.LiveConnectConfig(
        response_modalities=["AUDIO"],  # Native audio model requires audio output
        system_instruction=SYSTEM_CONTEXT,
        # Enable server-side turn detection
        speech_config=types.SpeechConfig(
            voice_config=types.VoiceConfig(
                prebuilt_voice_config=types.PrebuiltVoiceConfig(
                    voice_name="Puck"
                )
            )
        )
    )

    try:
        print("🔌 Connecting to Gemini Live API...")
        print(f"   Model: {MODEL_ID}")
        print(f"   Config: response_modalities={config.response_modalities}")
        async with client.aio.live.connect(model=MODEL_ID, config=config) as session:
            print("✅ Connected to Gemini Live API with system instruction")

            # Create tasks for bidirectional communication
            async def receive_from_client():
                """Receive audio from client and forward to Gemini"""
                audio_buffer = bytearray()
                buffer_threshold = 16000 * 2  # 1 second of 16-bit audio at 16kHz = 32000 bytes
                turn_ended = False

                try:
                    while not turn_ended:
                        try:
                            # Receive from WebSocket
                            message = await websocket.receive()
                        except RuntimeError as e:
                            if "disconnect" in str(e):
                                print("🔌 WebSocket disconnected, stopping receive")
                                break
                            raise

                        if "bytes" in message and not turn_ended:
                            # Audio data - accumulate in buffer
                            audio_chunk = message["bytes"]
                            audio_buffer.extend(audio_chunk)
                            print(f"📡 Received audio chunk: {len(audio_chunk)} bytes (buffer: {len(audio_buffer)} bytes)")

                            # Send when we have enough data (1 second worth)
                            if len(audio_buffer) >= buffer_threshold:
                                print(f"📤 Sending {len(audio_buffer)} bytes to Gemini...")

                                # Gemini Live API expects audio as Blob with sample rate in MIME type
                                # Format: 16-bit PCM, 16kHz, mono
                                try:
                                    await session.send_realtime_input(
                                        audio=types.Blob(
                                            data=bytes(audio_buffer),
                                            mime_type="audio/pcm;rate=16000"
                                        )
                                    )
                                    print(f"✅ Sent to Gemini")
                                    audio_buffer.clear()
                                except Exception as e:
                                    print(f"❌ Error sending audio: {e}")
                                    import traceback
                                    traceback.print_exc()

                        elif "text" in message:
                            # Control messages
                            text = message["text"]
                            print(f"📝 Received text message: {text}")

                            if text == "END_TURN":
                                # Send any remaining audio in buffer
                                if len(audio_buffer) > 0:
                                    print(f"📤 Sending final {len(audio_buffer)} bytes to Gemini...")
                                    try:
                                        await session.send_realtime_input(
                                            audio=types.Blob(
                                                data=bytes(audio_buffer),
                                                mime_type="audio/pcm;rate=16000"
                                            )
                                        )
                                        audio_buffer.clear()
                                    except Exception as e:
                                        print(f"❌ Error sending final audio: {e}")

                                # Send 500ms of silence to signal end of speech
                                # 16-bit, 16kHz = 16000 samples/sec * 2 bytes = 32000 bytes/sec
                                # 500ms = 16000 bytes of zeros
                                silence = bytes(16000)  # 0.5 seconds of silence
                                print(f"🔇 Sending {len(silence)} bytes of silence to signal end...")
                                try:
                                    await session.send_realtime_input(
                                        audio=types.Blob(
                                            data=silence,
                                            mime_type="audio/pcm;rate=16000"
                                        )
                                    )
                                    print("✅ Silence sent")
                                except Exception as e:
                                    print(f"❌ Error sending silence: {e}")

                                # Stop receiving audio from client
                                # Gemini will detect silence and start processing
                                turn_ended = True
                                print("⏸️ Finished sending audio, waiting for Gemini to detect silence and respond...")

                            elif text == "START":
                                print("▶️ Client ready to send audio")
                                audio_buffer.clear()

                except WebSocketDisconnect:
                    print("❌ Client disconnected from receive_from_client")
                except Exception as e:
                    print(f"❌ Error in receive_from_client: {e}")
                    import traceback
                    traceback.print_exc()

            async def send_to_client():
                """Receive responses from Gemini and send to client"""
                try:
                    async for response in session.receive():
                        print(f"📥 Received response from Gemini: {type(response)}")

                        # Debug: check what data we have
                        print(f"   response.data type: {type(response.data) if hasattr(response, 'data') else 'no data attr'}")
                        print(f"   response.data value: {response.data if hasattr(response, 'data') and response.data else 'None or empty'}")
                        print(f"   response.data length: {len(response.data) if hasattr(response, 'data') and response.data else 0}")

                        # According to official example: response.data contains audio bytes directly
                        if response.data is not None:
                            print(f"🔊 Received audio data: {len(response.data)} bytes")
                            await websocket.send_json({
                                "type": "audio",
                                "content": base64.b64encode(response.data).decode(),
                                "mime_type": "audio/pcm;rate=24000"
                            })
                        else:
                            print(f"   No audio data in this response")

                except Exception as e:
                    print(f"❌ Error sending to client: {e}")
                    import traceback
                    traceback.print_exc()

            # Run both tasks concurrently
            await asyncio.gather(
                receive_from_client(),
                send_to_client()
            )

    except WebSocketDisconnect:
        print("Client disconnected")

    except Exception as e:
        print(f"WebSocket error: {e}")
        try:
            await websocket.send_json({"error": str(e)})
        except:
            pass  # Already disconnected

    finally:
        try:
            await websocket.close()
        except:
            pass  # Already closed


@router.get("/live/status")
async def live_api_status():
    """Check if Live API is configured and available"""
    if not GEMINI_API_KEY:
        return {
            "status": "error",
            "message": "GEMINI_API_KEY not configured"
        }

    try:
        client = genai.Client(api_key=GEMINI_API_KEY)

        # Try a simple connection
        config = {"response_modalities": ["TEXT"]}
        async with client.aio.live.connect(model=MODEL_ID, config=config) as session:
            await session.send("test", end_of_turn=True)

            # Receive any response
            async for _ in session.receive():
                break

        return {
            "status": "ok",
            "model": MODEL_ID,
            "message": "Live API is configured and working"
        }

    except Exception as e:
        return {
            "status": "error",
            "message": f"Live API error: {str(e)}"
        }
