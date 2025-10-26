'use client';

import { useState, useRef, useEffect } from 'react';
import { queryText } from '@/lib/api';
import { Send, Mic, MicOff, Sparkles, Zap } from 'lucide-react';

const API_URL = 'http://localhost:8080';
const WS_URL = API_URL.replace('http', 'ws');

export default function AIQueryInterfaceLive() {
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState('');
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const [streaming, setStreaming] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const wsRef = useRef<WebSocket | null>(null);
  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioContextRef = useRef<AudioContext | null>(null);

  const handleTextQuery = async () => {
    if (!query.trim()) return;

    setLoading(true);
    setError(null);
    setAnswer('');

    try {
      const result = await queryText(query);
      setAnswer(result.answer);
    } catch (err) {
      setError('Error al consultar Gemini. Verifica que GEMINI_API_KEY esté configurada.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  const startWebSocketStreaming = () => {
    if (wsRef.current) return; // Already connected

    setStreaming(true);
    setError(null);
    setAnswer('');

    // Create WebSocket connection
    const ws = new WebSocket(`${WS_URL}/api/ws/audio`);

    ws.onopen = () => {
      console.log('WebSocket connected');
      ws.send('START');
      startAudioCapture(ws);
    };

    ws.onmessage = (event) => {
      const data = JSON.parse(event.data);

      if (data.error) {
        setError(data.error);
        stopWebSocketStreaming();
        return;
      }

      if (data.type === 'text') {
        setAnswer((prev) => prev + data.content);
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
    };

    wsRef.current = ws;
  };

  const startAudioCapture = async (ws: WebSocket) => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });

      // Create AudioContext for processing
      const audioContext = new AudioContext({ sampleRate: 16000 });
      audioContextRef.current = audioContext;

      const source = audioContext.createMediaStreamSource(stream);
      const processor = audioContext.createScriptProcessor(4096, 1, 1);

      source.connect(processor);
      processor.connect(audioContext.destination);

      processor.onaudioprocess = (e) => {
        if (ws.readyState === WebSocket.OPEN) {
          const inputData = e.inputBuffer.getChannelData(0);

          // Convert Float32Array to Int16Array (16-bit PCM)
          const pcmData = new Int16Array(inputData.length);
          for (let i = 0; i < inputData.length; i++) {
            const s = Math.max(-1, Math.min(1, inputData[i]));
            pcmData[i] = s < 0 ? s * 0x8000 : s * 0x7fff;
          }

          // Send to WebSocket
          ws.send(pcmData.buffer);
        }
      };

      setRecording(true);

      // Store references for cleanup
      (stream as any)._processor = processor;
      (stream as any)._source = source;
      (stream as any)._stream = stream;

    } catch (err) {
      setError('No se pudo acceder al micrófono');
      console.error(err);
      stopWebSocketStreaming();
    }
  };

  const stopWebSocketStreaming = () => {
    // Send end turn signal
    if (wsRef.current && wsRef.current.readyState === WebSocket.OPEN) {
      wsRef.current.send('END_TURN');
      wsRef.current.close();
    }

    // Stop audio processing
    if (audioContextRef.current) {
      audioContextRef.current.close();
      audioContextRef.current = null;
    }

    wsRef.current = null;
    setRecording(false);
    setStreaming(false);
  };

  // Cleanup on unmount
  useEffect(() => {
    return () => {
      stopWebSocketStreaming();
    };
  }, []);

  return (
    <div className="bg-gradient-to-br from-purple-50 to-blue-50 rounded-lg shadow-lg p-6">
      <div className="flex items-center gap-2 mb-4">
        <Sparkles className="w-6 h-6 text-purple-600" />
        <h2 className="text-2xl font-bold text-gray-800">Asistente Gemini AI</h2>
        <Zap className="w-5 h-5 text-yellow-500" title="Live API con Audio Nativo" />
      </div>


      {/* Input area */}
      <div className="flex gap-2 mb-4">
        <input
          type="text"
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          onKeyDown={(e) => e.key === 'Enter' && handleTextQuery()}
          placeholder="Pregunta sobre las predicciones..."
          className="flex-1 px-4 py-3 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-purple-500"
          disabled={loading || streaming}
        />

        <button
          onClick={handleTextQuery}
          disabled={loading || streaming || !query.trim()}
          className="px-6 py-3 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-all shadow-md flex items-center gap-2"
        >
          <Send className="w-4 h-4" />
          Enviar
        </button>

        <button
          onClick={streaming ? stopWebSocketStreaming : startWebSocketStreaming}
          disabled={loading}
          className={`px-6 py-3 rounded-lg transition-all shadow-md flex items-center gap-2 ${
            streaming
              ? 'bg-red-600 hover:bg-red-700 text-white animate-pulse'
              : 'bg-blue-600 hover:bg-blue-700 text-white'
          }`}
        >
          {streaming ? (
            <>
              <MicOff className="w-4 h-4" />
              Detener
            </>
          ) : (
            <>
              <Mic className="w-4 h-4" />
              Audio Live
            </>
          )}
        </button>
      </div>

      {/* Status indicators */}
      {streaming && (
        <div className="bg-blue-50 border border-blue-200 text-blue-700 px-4 py-2 rounded-lg mb-4 flex items-center gap-2">
          <div className="flex gap-1">
            <div className="w-2 h-2 bg-blue-600 rounded-full animate-pulse"></div>
            <div className="w-2 h-2 bg-blue-600 rounded-full animate-pulse delay-75"></div>
            <div className="w-2 h-2 bg-blue-600 rounded-full animate-pulse delay-150"></div>
          </div>
          <span>{recording ? 'Escuchando tu audio en tiempo real...' : 'Conectando a Live API...'}</span>
        </div>
      )}

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg mb-4">
          {error}
        </div>
      )}

      {/* Loading */}
      {loading && (
        <div className="bg-blue-50 border border-blue-200 text-blue-700 px-4 py-3 rounded-lg mb-4">
          <div className="flex items-center gap-2">
            <div className="animate-spin rounded-full h-4 w-4 border-b-2 border-blue-700"></div>
            <span>Gemini está procesando tu consulta...</span>
          </div>
        </div>
      )}

      {/* Answer */}
      {answer && !loading && (
        <div className="bg-white border border-purple-200 rounded-lg p-4 shadow-sm">
          <p className="text-sm text-gray-500 mb-2 font-semibold flex items-center gap-2">
            <Sparkles className="w-4 h-4" />
            Respuesta de Gemini:
          </p>
          <p className="text-gray-800 whitespace-pre-wrap">{answer}</p>
        </div>
      )}

      {!answer && !loading && !error && !streaming && (
        <div className="text-center text-gray-400 py-8">
          <Sparkles className="w-12 h-12 mx-auto mb-2 opacity-50" />
          <p className="mb-1">Haz una pregunta por texto o audio live para comenzar</p>
          <p className="text-xs">El botón "Audio Live" usa WebSocket para streaming en tiempo real</p>
        </div>
      )}
    </div>
  );
}
