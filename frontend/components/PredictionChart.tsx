'use client';

import { useState, useEffect } from 'react';
import { LineChart, Line, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer } from 'recharts';
import { predictTimeSeries, type HorizonType, type TargetType, type PredictionResponse } from '@/lib/api';
import { Download, TrendingUp, Activity, RefreshCw } from 'lucide-react';

interface PredictionChartProps {
  plantId: number;
  target: TargetType;
}

export default function PredictionChart({ plantId, target }: PredictionChartProps) {
  const [horizon, setHorizon] = useState<HorizonType>('week');
  const [data, setData] = useState<PredictionResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handlePredict = async () => {
    setLoading(true);
    setError(null);

    try {
      const result = await predictTimeSeries({
        plant_id: plantId,
        target,
        horizon,
      });
      setData(result);
    } catch (err) {
      setError('Error al generar predicción. Verifica que el backend esté corriendo.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  // Auto-load predictions on mount and when parameters change
  useEffect(() => {
    handlePredict();
  }, [plantId, target, horizon]);

  const chartData = data
    ? data.dates.map((date, index) => ({
        date,
        [target]: data.predictions[index],
      }))
    : [];

  return (
    <div className="bg-gradient-to-br from-slate-800 to-slate-900 rounded-xl shadow-2xl p-6 border border-slate-700">
      <div className="flex items-center justify-between mb-4">
        <div className="flex items-center gap-3">
          <div className="p-2 bg-blue-500/20 rounded-lg border border-blue-400/50">
            <Activity className="w-5 h-5 text-blue-300" />
          </div>
          <div>
            <h3 className="text-lg font-bold text-white">
              {target === 'flights' ? 'Predicción de Vuelos' : 'Predicción de Pasajeros'}
            </h3>
            <p className="text-xs text-slate-400">XGBoost Fine-tuned</p>
          </div>
        </div>

        {data && (
          <div className="flex items-center gap-2">
            <div className="bg-green-500/20 px-3 py-1.5 rounded-lg border border-green-400/50">
              <span className="font-bold text-green-300 text-sm">MAPE: {data.metrics.test_mape}%</span>
            </div>
            <div className="bg-blue-500/20 px-3 py-1.5 rounded-lg border border-blue-400/50">
              <span className="font-bold text-blue-300 text-sm">R²: {(data.metrics.test_r2 * 100).toFixed(1)}%</span>
            </div>
          </div>
        )}
      </div>

      {/* Horizon selector - Power BI Style */}
      <div className="flex gap-2 mb-4">
        {(['day', 'week', 'month', '3months'] as HorizonType[]).map((h) => (
          <button
            key={h}
            onClick={() => setHorizon(h)}
            className={`px-4 py-2 rounded-lg font-semibold transition-all text-sm ${
              horizon === h
                ? 'bg-blue-500 text-white shadow-lg border border-blue-400'
                : 'bg-slate-700 text-slate-300 hover:bg-slate-600 border border-slate-600'
            }`}
          >
            {h === '3months' ? '3 Meses' : h === 'month' ? 'Mes' : h === 'week' ? 'Semana' : 'Día'}
          </button>
        ))}

        <button
          onClick={handlePredict}
          disabled={loading}
          className="ml-auto px-4 py-2 bg-green-600 text-white rounded-lg font-semibold hover:bg-green-700 disabled:bg-slate-700 disabled:cursor-not-allowed transition-all flex items-center gap-2 text-sm border border-green-500"
        >
          <RefreshCw className={`w-4 h-4 ${loading ? 'animate-spin' : ''}`} />
          {loading ? 'Cargando...' : 'Actualizar'}
        </button>
      </div>

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg mb-4">
          {error}
        </div>
      )}

      {/* Chart - Power BI Dark Theme */}
      {loading && !data ? (
        <div className="h-[400px] flex items-center justify-center text-slate-400 bg-slate-900/50 rounded-lg border border-slate-700">
          <div className="text-center">
            <RefreshCw className="w-12 h-12 mx-auto mb-3 opacity-50 animate-spin text-blue-400" />
            <p className="text-base font-semibold text-slate-300">Cargando predicciones...</p>
          </div>
        </div>
      ) : data && chartData.length > 0 ? (
        <div className="h-[400px] bg-gradient-to-br from-slate-900 to-slate-800 p-4 rounded-lg border border-slate-700">
          <ResponsiveContainer width="100%" height="100%">
            <LineChart data={chartData} margin={{ top: 10, right: 20, left: 10, bottom: 30 }}>
              <CartesianGrid strokeDasharray="3 3" stroke="#475569" opacity={0.3} />
              <XAxis
                dataKey="date"
                tick={{ fontSize: 11, fill: '#94a3b8' }}
                stroke="#64748b"
                height={50}
              />
              <YAxis
                tick={{ fontSize: 11, fill: '#94a3b8' }}
                stroke="#64748b"
                domain={['auto', 'auto']}
              />
              <Tooltip
                contentStyle={{
                  backgroundColor: '#1e293b',
                  border: '2px solid #3b82f6',
                  borderRadius: '8px',
                  padding: '10px',
                  color: '#e2e8f0'
                }}
                labelStyle={{ fontWeight: 'bold', color: '#cbd5e1', marginBottom: '4px' }}
                itemStyle={{ color: '#3b82f6' }}
              />
              <Line
                type="monotone"
                dataKey={target}
                stroke="#3b82f6"
                strokeWidth={3}
                dot={{ fill: '#3b82f6', r: 4, strokeWidth: 2, stroke: '#1e40af' }}
                activeDot={{ r: 6, fill: '#60a5fa', stroke: '#3b82f6', strokeWidth: 2 }}
                name={target === 'flights' ? 'Vuelos' : 'Pasajeros'}
              />
            </LineChart>
          </ResponsiveContainer>
        </div>
      ) : (
        <div className="h-[400px] flex items-center justify-center text-slate-400 bg-slate-900/50 rounded-lg border border-slate-700">
          <div className="text-center">
            <Activity className="w-12 h-12 mx-auto mb-3 opacity-30 text-slate-500" />
            <p className="text-base text-slate-400">No hay datos disponibles</p>
          </div>
        </div>
      )}
    </div>
  );
}
