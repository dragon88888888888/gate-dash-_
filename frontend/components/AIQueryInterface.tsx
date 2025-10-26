'use client';

import { useState, useRef } from 'react';
import { queryText, queryAudio } from '@/lib/api';
import { Send, Mic, MicOff, Sparkles } from 'lucide-react';

export default function AIQueryInterface() {
  const [query, setQuery] = useState('');
  const [answer, setAnswer] = useState('');
  const [loading, setLoading] = useState(false);
  const [recording, setRecording] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const mediaRecorderRef = useRef<MediaRecorder | null>(null);
  const audioChunksRef = useRef<Blob[]>([]);

  const handleTextQuery = async () => {
    if (!query.trim()) return;

    setLoading(true);
    setError(null);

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

  const startRecording = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true });
      const mediaRecorder = new MediaRecorder(stream);

      mediaRecorderRef.current = mediaRecorder;
      audioChunksRef.current = [];

      mediaRecorder.addEventListener('dataavailable', (event) => {
        audioChunksRef.current.push(event.data);
      });

      mediaRecorder.addEventListener('stop', async () => {
        const audioBlob = new Blob(audioChunksRef.current, { type: 'audio/wav' });
        const audioFile = new File([audioBlob], 'audio.wav', { type: 'audio/wav' });

        setLoading(true);
        setError(null);

        try {
          const result = await queryAudio(audioFile);
          setAnswer(result.answer);
        } catch (err) {
          setError('Error al procesar audio. Verifica la configuración del backend.');
          console.error(err);
        } finally {
          setLoading(false);
        }

        // Stop all tracks
        stream.getTracks().forEach((track) => track.stop());
      });

      mediaRecorder.start();
      setRecording(true);
    } catch (err) {
      setError('No se pudo acceder al micrófono. Verifica los permisos del navegador.');
      console.error(err);
    }
  };

  const stopRecording = () => {
    if (mediaRecorderRef.current && recording) {
      mediaRecorderRef.current.stop();
      setRecording(false);
    }
  };

  return (
    <div className="bg-gradient-to-br from-purple-50 to-blue-50 rounded-lg shadow-lg p-6">
      <div className="flex items-center gap-2 mb-4">
        <Sparkles className="w-6 h-6 text-purple-600" />
        <h2 className="text-2xl font-bold text-gray-800">Asistente Gemini AI</h2>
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
          disabled={loading || recording}
        />

        <button
          onClick={handleTextQuery}
          disabled={loading || recording || !query.trim()}
          className="px-6 py-3 bg-purple-600 text-white rounded-lg hover:bg-purple-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-all shadow-md flex items-center gap-2"
        >
          <Send className="w-4 h-4" />
          Enviar
        </button>

        <button
          onClick={recording ? stopRecording : startRecording}
          disabled={loading}
          className={`px-6 py-3 rounded-lg transition-all shadow-md flex items-center gap-2 ${
            recording
              ? 'bg-red-600 hover:bg-red-700 text-white animate-pulse'
              : 'bg-blue-600 hover:bg-blue-700 text-white'
          }`}
        >
          {recording ? (
            <>
              <MicOff className="w-4 h-4" />
              Detener
            </>
          ) : (
            <>
              <Mic className="w-4 h-4" />
              Audio
            </>
          )}
        </button>
      </div>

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
          <p className="text-sm text-gray-500 mb-2 font-semibold">Respuesta de Gemini:</p>
          <p className="text-gray-800 whitespace-pre-wrap">{answer}</p>
        </div>
      )}

      {!answer && !loading && !error && (
        <div className="text-center text-gray-400 py-8">
          <Sparkles className="w-12 h-12 mx-auto mb-2 opacity-50" />
          <p>Haz una pregunta por texto o audio para comenzar</p>
        </div>
      )}
    </div>
  );
}
