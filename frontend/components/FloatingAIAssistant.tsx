'use client';

import { useState, useRef, useEffect } from 'react';
import { Mic, MicOff, Send, Sparkles, X, Minimize2 } from 'lucide-react';
import { queryText } from '@/lib/api';

const API_URL =  'http://localhost:8080';
const WS_URL = API_URL.replace('http', 'ws');

export default function FloatingAIAssistant() {
  const [isOpen, setIsOpen] = useState(false);
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState('');
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [playingAudio, setPlayingAudio] = useState(false);
  const [isTalking, setIsTalking] = useState(false);

  const wsRef = useRef<WebSocket | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);
  const playbackAudioContextRef = useRef<AudioContext | null>(null);

  const playAudioPCM = async (pcmData: Uint8Array, sampleRate: number) => {
    // Initialize playback audio context if not already
    if (!playbackAudioContextRef.current) {
      playbackAudioContextRef.current = new AudioContext({ sampleRate });
    }

    const audioContext = playbackAudioContextRef.current;

    // Convert PCM bytes to Float32Array
    const int16Array = new Int16Array(pcmData.buffer);
    const float32Array = new Float32Array(int16Array.length);
    for (let i = 0; i < int16Array.length; i++) {
      float32Array[i] = int16Array[i] / 32768.0; // Convert to -1.0 to 1.0 range
    }

    // Create audio buffer
    const audioBuffer = audioContext.createBuffer(1, float32Array.length, sampleRate);
    audioBuffer.getChannelData(0).set(float32Array);

    // Play the buffer
    const source = audioContext.createBufferSource();
    source.buffer = audioBuffer;
    source.connect(audioContext.destination);
    source.start(0);
  };

  const handleTextQuery = async () => {
    if (!query.trim()) return;

    setLoading(true);
    setError(null);
    setAnswer('');

    try {
      const result = await queryText(query);
      setAnswer(result.answer);
    } catch (err) {
      setError('Error al consultar. Verifica que GEMINI_API_KEY esté configurada.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const startWebSocketStreaming = () => {
    if (wsRef.current) return;

    setStreaming(true);
    setError(null);
    setAnswer('');
    setPlayingAudio(false);

    const ws = new WebSocket(`${WS_URL}/api/ws/audio`);

    ws.onopen = () => {
      console.log('WebSocket connected');
      ws.send('START');
      startAudioCapture(ws);
    };

    ws.onmessage = async (event) => {
      const data = JSON.parse(event.data);

      if (data.error) {
        setError(data.error);
        stopWebSocketStreaming();
        return;
      }

      if (data.type === 'text') {
        setAnswer((prev) => prev + data.content);
      }

      if (data.type === 'audio') {
        try {
          const mime = data.mime_type || '';

          // If the proxy sent a WAV/MP3/ogg blob (base64), play it with an <audio> element
          if (mime.includes('wav') || mime.includes('mpeg') || mime.includes('ogg') || mime.includes('mp3')) {
            const raw = atob(data.content || '');
            const arr = new Uint8Array(raw.length);
            for (let i = 0; i < raw.length; i++) arr[i] = raw.charCodeAt(i);
            const blob = new Blob([arr.buffer], { type: mime });
            const url = URL.createObjectURL(blob);
            const audio = new Audio(url);
            setPlayingAudio(true);
            setAnswer('🔊 Reproduciendo respuesta de voz...');
            audio.onended = () => {
              setPlayingAudio(false);
              URL.revokeObjectURL(url);
            };
            try { await audio.play(); } catch (err) { console.error('Audio play error:', err); }
            return;
          }

          // Fallback: if proxy sent raw PCM base64, keep legacy playback
          const audioData = Uint8Array.from(atob(data.content || ''), c => c.charCodeAt(0));
          await playAudioPCM(audioData, 24000);

          if (!playingAudio) {
            setPlayingAudio(true);
            setAnswer('🔊 Reproduciendo respuesta de voz...');
          }
        } catch (err) {
          console.error('Error playing audio:', err);
        }
      }
    };

    ws.onerror = (err) => {
      console.error('WebSocket error:', err);
      setError('Error de conexión WebSocket');
      stopWebSocketStreaming();
    };

    ws.onclose = () => {
      console.log('WebSocket closed');
      setStreaming(false);
      setIsTalking(false);
      setPlayingAudio(false);
      wsRef.current = null;
    };

    wsRef.current = ws;
  };

  const startAudioCapture = async (ws: WebSocket) => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: {
          sampleRate: 16000,
          channelCount: 1,
          echoCancellation: true,
          noiseSuppression: true,
        }
      });

      const audioContext = new AudioContext({ sampleRate: 16000 });
      audioContextRef.current = audioContext;

      const source = audioContext.createMediaStreamSource(stream);
      const processor = audioContext.createScriptProcessor(4096, 1, 1);

      source.connect(processor);
      processor.connect(audioContext.destination);

      processor.onaudioprocess = (e) => {
        if (ws.readyState === WebSocket.OPEN) {
          const inputData = e.inputBuffer.getChannelData(0);

          // Convert to 16-bit PCM
          const pcmData = new Int16Array(inputData.length);
          for (let i = 0; i < inputData.length; i++) {
            const s = Math.max(-1, Math.min(1, inputData[i]));
            pcmData[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
          }

          // Send as ArrayBuffer
          ws.send(pcmData.buffer);
        }
      };

      setRecording(true);

      // Store references for cleanup
      (stream as any)._processor = processor;
      (stream as any)._source = source;
      (stream as any)._audioContext = audioContext;

      // Store tracks for cleanup
      stream.getTracks().forEach(track => {
        (stream as any)._tracks = stream.getTracks();
      });

    } catch (err) {
      setError('No se pudo acceder al micrófono');
      console.error(err);
      stopWebSocketStreaming();
    }
  };

  const stopWebSocketStreaming = () => {
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send('END_TURN');
      wsRef.current.close();
    }

    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }

    if (playbackAudioContextRef.current) {
      playbackAudioContextRef.current.close();
      playbackAudioContextRef.current = null;
    }

    wsRef.current = null;
    setRecording(false);
    setStreaming(false);
    setPlayingAudio(false);
  };

  useEffect(() => {
    return () => {
      stopWebSocketStreaming();
    };
  }, []);

  return (
    <>
      {/* Floating Button */}
      {!isOpen && (
        <button
          onClick={() => setIsOpen(true)}
          className="fixed bottom-8 right-8 bg-gradient-to-r from-purple-600 to-blue-600 text-white p-5 rounded-full shadow-2xl hover:scale-110 transition-all z-50 border-4 border-purple-400 animate-pulse"
        >
          <Sparkles className="w-8 h-8" />
        </button>
      )}

      {/* Floating Assistant Window */}
      {isOpen && (
        <div className="fixed bottom-8 left-1/2 transform -translate-x-1/2 w-[800px] bg-gradient-to-br from-slate-900 to-slate-800 rounded-2xl shadow-2xl z-50 border-2 border-purple-500">
          {/* Header */}
          <div className="bg-gradient-to-r from-purple-600 to-blue-600 p-4 rounded-t-2xl flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="p-2 bg-white/20 rounded-lg">
                <Sparkles className="w-6 h-6 text-white" />
              </div>
              <div>
                <h3 className="text-lg font-bold text-white">Asistente Gemini AI</h3>
                <p className="text-xs text-purple-100">Pregunta sobre predicciones, MAPE, o el modelo</p>
              </div>
            </div>
            <div className="flex items-center gap-2">
              <button
                onClick={() => setIsOpen(false)}
                className="p-2 hover:bg-white/20 rounded-lg transition-all"
              >
                <Minimize2 className="w-5 h-5 text-white" />
              </button>
              <button
                onClick={() => setIsOpen(false)}
                className="p-2 hover:bg-white/20 rounded-lg transition-all"
              >
                <X className="w-5 h-5 text-white" />
              </button>
            </div>
          </div>

          {/* Content */}
          <div className="p-6">
            {/* Input Area */}
            <div className="flex gap-3 mb-4">
              <input
                type="text"
                value={query}
                onChange={(e) => setQuery(e.target.value)}
                onKeyDown={(e) => e.key === 'Enter' && handleTextQuery()}
                placeholder="Escribe tu consulta aquí..."
                className="flex-1 px-4 py-3 bg-slate-700 text-white border-2 border-slate-600 rounded-xl focus:outline-none focus:ring-2 focus:ring-purple-500 focus:border-transparent"
                disabled={loading || streaming}
              />

              <button
                onClick={handleTextQuery}
                disabled={loading || streaming || !query.trim()}
                className="px-6 py-3 bg-blue-600 text-white rounded-xl hover:bg-blue-700 disabled:bg-slate-700 disabled:cursor-not-allowed transition-all shadow-lg flex items-center gap-2 font-semibold"
              >
                <Send className="w-5 h-5" />
              </button>

              <button
                onMouseDown={() => {
                  if (!streaming) {
                    startWebSocketStreaming();
                    setIsTalking(true);
                  }
                }}
                onMouseUp={() => {
                  if (isTalking && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                    wsRef.current.send('END_TURN');
                    setIsTalking(false);
                  }
                }}
                onMouseLeave={() => {
                  if (isTalking && wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
                    wsRef.current.send('END_TURN');
                    setIsTalking(false);
                  }
                }}
                disabled={loading || playingAudio}
                className={`px-6 py-3 rounded-xl transition-all shadow-lg flex items-center gap-2 font-semibold select-none ${
                  isTalking
                    ? 'bg-red-600 hover:bg-red-700 text-white animate-pulse scale-110'
                    : streaming
                    ? 'bg-green-600 text-white'
                    : 'bg-purple-600 hover:bg-purple-700 text-white'
                }`}
              >
                {isTalking ? (
                  <>
                    <Mic className="w-5 h-5" />
                    Hablando...
                  </>
                ) : streaming ? (
                  <>
                    <MicOff className="w-5 h-5" />
                    Escuchando...
                  </>
                ) : (
                  <>
                    <Mic className="w-5 h-5" />
                    Mantén para hablar
                  </>
                )}
              </button>
            </div>

            {/* Status */}
            {isTalking && (
              <div className="bg-red-500/20 border-2 border-red-400 text-red-200 px-4 py-3 rounded-xl mb-4 flex items-center gap-3">
                <div className="flex gap-1">
                  <div className="w-2 h-2 bg-red-400 rounded-full animate-pulse"></div>
                  <div className="w-2 h-2 bg-red-400 rounded-full animate-pulse delay-75"></div>
                  <div className="w-2 h-2 bg-red-400 rounded-full animate-pulse delay-150"></div>
                </div>
                <span className="font-semibold">
                  🎤 Grabando tu voz... Suelta el botón para enviar
                </span>
              </div>
            )}

            {streaming && !isTalking && !playingAudio && (
              <div className="bg-green-500/20 border-2 border-green-400 text-green-200 px-4 py-3 rounded-xl mb-4 flex items-center gap-3">
                <div className="flex gap-1">
                  <div className="w-2 h-2 bg-green-400 rounded-full animate-pulse"></div>
                  <div className="w-2 h-2 bg-green-400 rounded-full animate-pulse delay-75"></div>
                  <div className="w-2 h-2 bg-green-400 rounded-full animate-pulse delay-150"></div>
                </div>
                <span className="font-semibold">
                  ⏳ Procesando tu consulta...
                </span>
              </div>
            )}

            {playingAudio && (
              <div className="bg-purple-500/20 border-2 border-purple-400 text-purple-200 px-4 py-3 rounded-xl mb-4 flex items-center gap-3">
                <div className="flex gap-1">
                  <div className="w-2 h-2 bg-purple-400 rounded-full animate-pulse"></div>
                  <div className="w-2 h-2 bg-purple-400 rounded-full animate-pulse delay-75"></div>
                  <div className="w-2 h-2 bg-purple-400 rounded-full animate-pulse delay-150"></div>
                </div>
                <span className="font-semibold">
                  🔊 Gemini está respondiendo por voz...
                </span>
              </div>
            )}

            {/* Error */}
            {error && (
              <div className="bg-red-500/20 border-2 border-red-400 text-red-200 px-4 py-3 rounded-xl mb-4 font-semibold">
                {error}
              </div>
            )}

            {/* Loading */}
            {loading && (
              <div className="bg-purple-500/20 border-2 border-purple-400 text-purple-200 px-4 py-3 rounded-xl mb-4">
                <div className="flex items-center gap-3">
                  <div className="animate-spin rounded-full h-5 w-5 border-b-2 border-purple-400"></div>
                  <span className="font-semibold">Gemini está procesando tu consulta...</span>
                </div>
              </div>
            )}

            {/* Answer */}
            {answer && !loading && (
              <div className="bg-gradient-to-br from-purple-900/50 to-blue-900/50 border-2 border-purple-500 rounded-xl p-5 shadow-xl">
                <div className="flex items-center gap-2 mb-3">
                  <Sparkles className="w-5 h-5 text-purple-300" />
                  <p className="text-sm font-bold text-purple-200 uppercase tracking-wide">Respuesta de Gemini:</p>
                </div>
                <p className="text-white whitespace-pre-wrap leading-relaxed">{answer}</p>
              </div>
            )}

            {/* Placeholder */}
            {!answer && !loading && !error && !streaming && (
              <div className="text-center py-8 text-slate-400">
                <Sparkles className="w-12 h-12 mx-auto mb-3 opacity-30" />
                <p className="text-sm">Escribe una pregunta o usa el micrófono para consultar por audio</p>
                <p className="text-xs mt-2 text-slate-500">Ejemplos: "¿Cuál es la predicción para mañana?" o "¿Cómo funciona el modelo?"</p>
              </div>
            )}
          </div>
        </div>
      )}
    </>
  );
}
