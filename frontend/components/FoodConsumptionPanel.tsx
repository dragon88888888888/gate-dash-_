'use client';

import { useState } from 'react';
import { predictFoodConsumption, type FlightType } from '@/lib/api';
import { UtensilsCrossed, Users, Plane } from 'lucide-react';

export default function FoodConsumptionPanel() {
  const [passengers, setPassengers] = useState(150);
  const [flightType, setFlightType] = useState<FlightType>('Business');
  const [serviceType, setServiceType] = useState('Bistro');
  const [productIds, setProductIds] = useState<string[]>(['SNK001', 'BVG002', 'HOT001']);
  const [result, setResult] = useState<{
    products: string[];
    predicted_consumption: number[];
    recommendation: string;
  } | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const handlePredict = async () => {
    setLoading(true);
    setError(null);

    try {
      const prediction = await predictFoodConsumption({
        passengers,
        flight_type: flightType,
        service_type: serviceType,
        product_ids: productIds,
      });
      setResult(prediction);
    } catch (err) {
      setError('Error al predecir consumo. Verifica que el backend esté corriendo.');
      console.error(err);
    } finally {
      setLoading(false);
    }
  };

  return (
    <div className="bg-white rounded-lg shadow-lg p-6">
      <div className="flex items-center gap-2 mb-4">
        <UtensilsCrossed className="w-6 h-6 text-orange-600" />
        <h2 className="text-2xl font-bold text-gray-800">Predicción de Consumo de Alimentos</h2>
      </div>

      <p className="text-sm text-gray-600 mb-6">
        Reduce desperdicio prediciendo la cantidad exacta de alimentos necesarios
      </p>

      {/* Inputs */}
      <div className="grid grid-cols-2 gap-4 mb-6">
        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            <Users className="w-4 h-4 inline mr-1" />
            Pasajeros
          </label>
          <input
            type="number"
            value={passengers}
            onChange={(e) => setPassengers(parseInt(e.target.value) || 0)}
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-orange-500"
            min="1"
          />
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            <Plane className="w-4 h-4 inline mr-1" />
            Tipo de Vuelo
          </label>
          <select
            value={flightType}
            onChange={(e) => setFlightType(e.target.value as FlightType)}
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-orange-500"
          >
            <option value="Business">Business</option>
            <option value="Economy">Economy</option>
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">Tipo de Servicio</label>
          <select
            value={serviceType}
            onChange={(e) => setServiceType(e.target.value)}
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-orange-500"
          >
            <option value="Bistro">Bistro</option>
            <option value="Boutique">Boutique</option>
            <option value="Duty Free">Duty Free</option>
          </select>
        </div>

        <div>
          <label className="block text-sm font-medium text-gray-700 mb-2">
            Productos (IDs separados por coma)
          </label>
          <input
            type="text"
            value={productIds.join(', ')}
            onChange={(e) => setProductIds(e.target.value.split(',').map((id) => id.trim()))}
            className="w-full px-4 py-2 border border-gray-300 rounded-lg focus:outline-none focus:ring-2 focus:ring-orange-500"
            placeholder="SNK001, BVG002, HOT001"
          />
        </div>
      </div>

      <button
        onClick={handlePredict}
        disabled={loading}
        className="w-full px-6 py-3 bg-orange-600 text-white rounded-lg font-medium hover:bg-orange-700 disabled:bg-gray-400 disabled:cursor-not-allowed transition-all shadow-md"
      >
        {loading ? 'Calculando...' : 'Predecir Consumo'}
      </button>

      {/* Error */}
      {error && (
        <div className="bg-red-50 border border-red-200 text-red-700 px-4 py-3 rounded-lg mt-4">
          {error}
        </div>
      )}

      {/* Results */}
      {result && (
        <div className="mt-6 space-y-4">
          <div className="bg-green-50 border border-green-200 rounded-lg p-4">
            <p className="text-sm font-medium text-green-800 mb-2">Recomendación:</p>
            <p className="text-green-700">{result.recommendation}</p>
          </div>

          <div className="bg-gray-50 border border-gray-200 rounded-lg p-4">
            <p className="text-sm font-medium text-gray-700 mb-3">Consumo Predicho por Producto:</p>
            <div className="space-y-2">
              {result.products.map((product, index) => (
                <div key={product} className="flex justify-between items-center">
                  <span className="font-mono text-sm">{product}</span>
                  <span className="font-bold text-orange-600">
                    {result.predicted_consumption[index].toFixed(2)} unidades
                  </span>
                </div>
              ))}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
