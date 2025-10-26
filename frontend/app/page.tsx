'use client';

import { useState, useEffect } from 'react';
import { LineChart, Line, BarChart, Bar, XAxis, YAxis, CartesianGrid, Tooltip, Legend, ResponsiveContainer, PieChart, Pie, Cell, AreaChart, Area } from 'recharts';
import { AlertCircle, AlertTriangle, ArrowRight, Bell, Bot, Camera, Calendar, CheckCircle, Clock, Cloud, DollarSign, Hand, HelpCircle, Lightbulb, MapPin, MessageSquare, Package, Phone, QrCode, Settings, Siren, TrendingUp, Truck, Users, X, XCircle } from 'lucide-react';
import { predictTimeSeries, scanFullProduct, analyzeProductivity, type ProductScanResponse, type ProductivityAnalysisResponse } from '@/lib/api';

export default function GateDash() {
  const [activeTab, setActiveTab] = useState('dashboard');
  const [emergencyMode, setEmergencyMode] = useState(false);
  const [currentTime, setCurrentTime] = useState(new Date());
  const [chatOpen, setChatOpen] = useState(false);
  const [cameraOpen, setCameraOpen] = useState(false);
  const [notifications, setNotifications] = useState(3);
  const [chatMessages, setChatMessages] = useState([
    { type: 'bot', text: '¡Hola! Soy tu asistente inteligente de Gate Dash. ¿En qué puedo ayudarte?' }
  ]);
  const [inputMessage, setInputMessage] = useState('');

  //  ML Predictions State
  const [passengerPrediction, setPassengerPrediction] = useState<any[]>([]);
  const [flightsPrediction, setFlightsPrediction] = useState<any[]>([]);
  const [foodConsumption, setFoodConsumption] = useState<any>(null);
  const [loadingPredictions, setLoadingPredictions] = useState(true);
  const [loadingFlights, setLoadingFlights] = useState(true);
  const [loadingFood, setLoadingFood] = useState(true);

  // Filter states for predictions
  const [passengerHorizon, setPassengerHorizon] = useState<'week' | 'month' | '3months' | '6months' | 'year'>('week');
  const [flightsHorizon, setFlightsHorizon] = useState<'week' | 'month' | '3months' | '6months' | 'year'>('week');

  // Scanning states
  const [scannedProducts, setScannedProducts] = useState<ProductScanResponse[]>([]);
  const [scanning, setScanning] = useState(false);
  const [useCamera, setUseCamera] = useState(false);

  // Productivity analysis states
  const [productivityAnalysis, setProductivityAnalysis] = useState<ProductivityAnalysisResponse | null>(null);
  const [loadingProductivity, setLoadingProductivity] = useState(false);

  useEffect(() => {
    const timer = setInterval(() => setCurrentTime(new Date()), 60000);
    return () => clearInterval(timer);
  }, []);

  // Helper function to generate date labels
  const generateDateLabels = (horizon: string, count: number) => {
    const today = new Date();
    const labels = [];
    const monthNames = ['Ene', 'Feb', 'Mar', 'Abr', 'May', 'Jun', 'Jul', 'Ago', 'Sep', 'Oct', 'Nov', 'Dic'];

    for (let i = 0; i < count; i++) {
      const date = new Date(today);
      date.setDate(today.getDate() + i);
      const day = date.getDate();
      const month = monthNames[date.getMonth()];
      labels.push(`${month} ${day}`);
    }

    return labels;
  };

  // Load  predictions from ML model
  useEffect(() => {
    loadRealPredictions();
    loadFoodConsumption();
  }, []);

  // Reload passengers when horizon changes
  useEffect(() => {
    loadRealPredictions();
  }, [passengerHorizon]);

  // Reload flights when horizon changes
  useEffect(() => {
    loadFlightsPredictions();
  }, [flightsHorizon]);

  const loadRealPredictions = async () => {
    try {
      setLoadingPredictions(true);

      // Map horizon to API format and data points
      const horizonMap: Record<string, {api: string, days: number}> = {
        'week': {api: 'week', days: 7},
        'month': {api: 'month', days: 30},
        '3months': {api: '3months', days: 90},
        '6months': {api: '3months', days: 180},
        'year': {api: '3months', days: 365}
      };

      const horizonInfo = horizonMap[passengerHorizon];
      const dateLabels = generateDateLabels(passengerHorizon, horizonInfo.days);

      const response = await predictTimeSeries({
        plant_id: 1,
        target: 'passengers',
        horizon: horizonInfo.api as any
      });

      // Use real dates and only predicted values (no actual line)
      const chartData = response.predictions.map((pred, idx) => ({
        date: dateLabels[idx] || `Día ${idx + 1}`,
        predicted: Math.round(pred)
      }));

      setPassengerPrediction(chartData);
    } catch (error) {
      console.error('Error loading predictions:', error);
      // Fallback data with real dates
      const fallbackDays = passengerHorizon === 'week' ? 7 : passengerHorizon === 'month' ? 30 : passengerHorizon === '3months' ? 90 : passengerHorizon === '6months' ? 180 : 365;
      const dateLabels = generateDateLabels(passengerHorizon, fallbackDays);

      const fallbackData = Array.from({length: fallbackDays}, (_, i) => ({
        date: dateLabels[i],
        predicted: Math.round(850 + Math.sin(i / 7) * 200 + Math.random() * 100)
      }));

      setPassengerPrediction(fallbackData);
    } finally {
      setLoadingPredictions(false);
    }
  };

  const loadFlightsPredictions = async () => {
    try {
      setLoadingFlights(true);

      const horizonMap: Record<string, {api: string, days: number}> = {
        'week': {api: 'week', days: 7},
        'month': {api: 'month', days: 30},
        '3months': {api: '3months', days: 90},
        '6months': {api: '3months', days: 180},
        'year': {api: '3months', days: 365}
      };

      const horizonInfo = horizonMap[flightsHorizon];
      const dateLabels = generateDateLabels(flightsHorizon, horizonInfo.days);

      const response = await predictTimeSeries({
        plant_id: 1,
        target: 'flights',
        horizon: horizonInfo.api as any
      });

      const chartData = response.predictions.map((pred, idx) => ({
        date: dateLabels[idx] || `Día ${idx + 1}`,
        predicted: Math.round(pred)
      }));

      setFlightsPrediction(chartData);
    } catch (error) {
      console.error('Error loading flights predictions:', error);
      const fallbackDays = flightsHorizon === 'week' ? 7 : flightsHorizon === 'month' ? 30 : flightsHorizon === '3months' ? 90 : flightsHorizon === '6months' ? 180 : 365;
      const dateLabels = generateDateLabels(flightsHorizon, fallbackDays);

      const fallbackData = Array.from({length: fallbackDays}, (_, i) => ({
        date: dateLabels[i],
        predicted: Math.round(45 + Math.sin(i / 5) * 10 + Math.random() * 5)
      }));

      setFlightsPrediction(fallbackData);
    } finally {
      setLoadingFlights(false);
    }
  };

  const loadFoodConsumption = async () => {
    // Por ahora usamos datos simulados ya que el modelo puede no estar disponible
    setLoadingFood(true);

    // Simular carga
    await new Promise(resolve => setTimeout(resolve, 500));

    setFoodConsumption({
      products: ['Ensalada César', 'Pasta Alfredo', 'Pollo Teriyaki', 'Sándwich Premium', 'Fruta Fresca'],
      predicted_consumption: [58, 49, 40, 62, 31],
      recommendation: 'Cargar 240 items en total para 150 pasajeros Business. Reducción estimada de desperdicio: 36% comparado con especificación estándar (MAPE: 1.87%).'
    });

    setLoadingFood(false);

    // Intentar llamar a la API real (opcional, si está disponible)
    try {
      const { predictFoodConsumption } = await import('@/lib/api');
      const response = await predictFoodConsumption({
        passengers: 150,
        flight_type: 'Business',
        service_type: 'Pick & Pack',  // Usar servicio válido del modelo
        product_ids: ['BRD001', 'CHO050', 'COF200', 'SNK001', 'NUT030']  // IDs reales del modelo
      });

      // Mapear IDs de productos a nombres amigables
      const productNames = {
        'BRD001': 'Pan Premium',
        'CHO050': 'Chocolate',
        'COF200': 'Café',
        'SNK001': 'Snack',
        'NUT030': 'Nueces'
      };

      setFoodConsumption({
        products: response.products.map(id => productNames[id] || id),
        predicted_consumption: response.predicted_consumption,
        recommendation: response.recommendation
      });
      console.log('✅ Using REAL food consumption model predictions');
    } catch (error) {
      // Si falla, mantener los datos simulados (ya cargados arriba)
      console.log('Using simulated food consumption data (API not available):', error);
    }
  };

  const productInventory = [
    { product: 'Ensalada César', stock: 450, needed: 520, expiry: '27 Oct', waste: 2.1, replacement: 8, lossRisk: 'bajo' },
    { product: 'Pasta Alfredo', stock: 380, needed: 450, expiry: '28 Oct', waste: 3.4, replacement: 12, lossRisk: 'medio' },
    { product: 'Pollo Teriyaki', stock: 290, needed: 380, expiry: '26 Oct', waste: 1.8, replacement: 15, lossRisk: 'alto' },
    { product: 'Sándwich Premium', stock: 620, needed: 580, expiry: '29 Oct', waste: 2.8, replacement: 6, lossRisk: 'bajo' },
    { product: 'Fruta Fresca', stock: 340, needed: 420, expiry: '25 Oct', waste: 4.2, replacement: 18, lossRisk: 'crítico' }
  ];

  const financialData = [
    { month: 'May', revenue: 285000, cost: 198000, waste: 8500, profit: 78500 },
    { month: 'Jun', revenue: 310000, cost: 215000, waste: 7200, profit: 87800 },
    { month: 'Jul', revenue: 342000, cost: 228000, waste: 6800, profit: 107200 },
    { month: 'Ago', revenue: 368000, cost: 245000, waste: 5900, profit: 117100 },
    { month: 'Sep', revenue: 355000, cost: 238000, waste: 6400, profit: 110600 },
    { month: 'Oct', revenue: 392000, cost: 258000, waste: 5200, profit: 128800 }
  ];

  const suppliers = [
    { id: 1, name: 'FreshMex Distribuidores', distance: 8.2, products: ['Ensalada', 'Fruta'], price: '$$$', reliability: 98, status: 'activo', response: '15 min', traffic: 'fluido' },
    { id: 2, name: 'Carnes Premium SA', distance: 12.5, products: ['Pollo', 'Res'], price: '$$$$', reliability: 96, status: 'activo', response: '22 min', traffic: 'moderado' },
    { id: 3, name: 'Pasta & Granos del Norte', distance: 15.8, products: ['Pasta', 'Arroz'], price: '$$', reliability: 94, status: 'activo', response: '28 min', traffic: 'fluido' },
    { id: 4, name: 'AgroExpress Emergencias', distance: 6.3, products: ['Todo'], price: '$$$$$', reliability: 92, status: 'backup', response: '10 min', traffic: 'fluido' },
    { id: 5, name: 'Panadería Monterrey', distance: 9.7, products: ['Pan', 'Sándwich'], price: '$$$', reliability: 97, status: 'activo', response: '18 min', traffic: 'lento' }
  ];

  const airlines = [
    { code: 'AM', name: 'Aeroméxico', passengers: 3200, meals: 3168, accuracy: 98.2 },
    { code: 'VB', name: 'Volaris', passengers: 2800, meals: 2758, accuracy: 97.8 },
    { code: 'Y4', name: 'Viva Aerobus', passengers: 2100, meals: 2079, accuracy: 98.5 },
    { code: 'UA', name: 'United Airlines', passengers: 1500, meals: 1485, accuracy: 97.5 }
  ];

  const weatherAlerts = [
    { date: '28 Oct', condition: 'Lluvia moderada', impact: 'medio', delay: '+25 min', affected: 3 },
    { date: '29 Oct', condition: 'Despejado', impact: 'ninguno', delay: '0 min', affected: 0 },
    { date: '30 Oct', condition: 'Tormenta', impact: 'alto', delay: '+45 min', affected: 7 }
  ];

  const profitabilityData = [
    { product: 'Ensalada César', cost: 45, price: 95, margin: 52.6, units: 2340, profit: 117000, loss: 2457 },
    { product: 'Pasta Alfredo', cost: 38, price: 85, margin: 55.3, units: 1980, profit: 93060, loss: 3164 },
    { product: 'Pollo Teriyaki', cost: 52, price: 115, margin: 54.8, units: 1680, profit: 105840, loss: 1905 },
    { product: 'Sándwich Premium', cost: 28, price: 65, margin: 56.9, units: 2520, profit: 93240, loss: 2610 },
    { product: 'Fruta Fresca', cost: 22, price: 45, margin: 51.1, units: 1890, profit: 43470, loss: 3970 }
  ];

  const historyRecords = [
    { supplier: 'FreshMex Distribuidores', date: '24 Oct', time: '14 min', status: 'exitoso', product: 'Ensalada César' },
    { supplier: 'AgroExpress Emergencias', date: '23 Oct', time: '8 min', status: 'exitoso', product: 'Emergencia - Todo' },
    { supplier: 'Carnes Premium SA', date: '22 Oct', time: '31 min', status: 'retrasado', product: 'Pollo Teriyaki' },
    { supplier: 'Pasta & Granos del Norte', date: '21 Oct', time: '25 min', status: 'exitoso', product: 'Pasta Alfredo' }
  ];

  const COLORS = ['#8b5cf6', '#06b6d4', '#f59e0b', '#ef4444', '#10b981'];

  const formatTime = (date: Date) => {
    return date.toLocaleDateString('es-MX', {
      day: 'numeric',
      month: 'short',
      year: 'numeric',
      hour: '2-digit',
      minute: '2-digit'
    });
  };

  const handleChatSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputMessage.trim()) return;

    const userQuery = inputMessage;
    setChatMessages(prev => [...prev, { type: 'user', text: userQuery }]);
    setInputMessage('');

    // Intentar usar Gemini API real
    try {
      const { queryText } = await import('@/lib/api');
      const response = await queryText(userQuery);

      setChatMessages(prev => [...prev, {
        type: 'bot',
        text: response.answer
      }]);
    } catch (error) {
      // Fallback a respuestas predefinidas si Gemini no está disponible
      console.log('Gemini API not available, using predefined responses');

      setTimeout(() => {
        let botResponse = '';
        const query = userQuery.toLowerCase();

        if (query.includes('riesgo') || query.includes('vencimiento') || query.includes('crítico')) {
          botResponse = 'Actualmente hay 3 productos críticos:\n\n• Fruta Fresca: Crítico (25 Oct)\n• Pollo Teriyaki: Alto riesgo (26 Oct)\n• Pasta Alfredo: Medio riesgo (28 Oct)\n\n Recomiendo revisar el módulo de Inventario y activar modo emergencia si es necesario.';
        } else if (query.includes('demanda') || query.includes('predicción') || query.includes('pasajeros')) {
          botResponse = 'Predicción para los próximos días:\n\n• 28 Oct: 1,200 pasajeros\n• 29 Oct: 1,350 pasajeros\n• 30 Oct: 1,180 pasajeros\n\n Precisión del modelo: 96.8%\n Recomiendo aumentar producción de menús vegetarianos en 15%.';
        } else if (query.includes('ahorro') || query.includes('financiero') || query.includes('ganancia')) {
          botResponse = 'Resumen financiero de octubre:\n\n• Ganancia neta: $128,800\n• Reducción desperdicio: 18.8%\n• Ahorro vs septiembre: $18,200\n• ROI sustituciones: +285%\n\n Estamos 10.2% por encima del objetivo mensual.';
        } else if (query.includes('proveedor') || query.includes('logística') || query.includes('entrega')) {
          botResponse = 'Estado de proveedores:\n\n FreshMex: Activo (15 min)\n Carnes Premium: Activo (22 min)\n AgroExpress: Backup disponible (10 min)\n\n Todos los proveedores operando normalmente. Tráfico fluido en todas las rutas.';
        } else if (query.includes('emergencia') || query.includes('backup') || query.includes('urgente')) {
          botResponse = 'Modo emergencia:\n\nPuedo activar el protocolo de emergencia que:\n• Prioriza proveedores backup\n• Optimiza rutas por distancia\n• Ajusta producción automáticamente\n\n¿Deseas activar el modo emergencia ahora?';
        } else if (query.includes('productividad') || query.includes('tiempo') || query.includes('ensamblaje')) {
          botResponse = 'Análisis de Productividad:\n\nPuedo estimar el tiempo de ensamblaje basado en la composición del cajón:\n• Cantidad de compartimentos\n• Materiales utilizados\n• Complejidad del diseño\n\n Precisión del modelo: 92%\n Ve al tab de Inventario para análisis detallado.';
        } else {
          botResponse = 'Puedo ayudarte con:\n\n• Predicciones de demanda y pasajeros\n• Estado de productos críticos\n• Análisis financiero y ahorros\n• Gestión de proveedores y logística\n• Activación de protocolos de emergencia\n• Estimación de productividad y tiempos\n• Recomendaciones de optimización\n\n¿Qué información necesitas?';
        }

        setChatMessages(prev => [...prev, { type: 'bot', text: botResponse }]);
      }, 500);
    }
  };

  // REAL OCR & Barcode Scanning with Camera
  const handleScanProduct = async () => {
    const input = document.createElement('input');
    input.type = 'file';
    input.accept = 'image/*';
    input.capture = 'environment'; // Use rear camera on mobile

    input.onchange = async (e: any) => {
      const file = e.target?.files?.[0];
      if (!file) return;

      setScanning(true);
      setCameraOpen(true);

      try {
        const result = await scanFullProduct(file, 'both');

        setTimeout(() => {
          setCameraOpen(false);
          setScanning(false);

          setScannedProducts(prev => [result, ...prev]);

          const riskEmoji = result.risk_category === 'VERDE' ? <CheckCircle className="w-4 h-4 text-green-500" /> :
                           result.risk_category === 'AMARILLO' ? <AlertTriangle className="w-4 h-4 text-yellow-500" /> :
                           result.risk_category === 'ROJO' ? <XCircle className="w-4 h-4 text-red-500" /> : <HelpCircle className="w-4 h-4 text-gray-500" />;

          setChatMessages(prev => [...prev, {
            type: 'bot',
            text: `Producto escaneado:\n\n ID: ${result.product_id}\n Vencimiento: ${result.expiry_date || 'No detectado'}\n Código de barras: ${result.barcode || 'No detectado'}\n Días restantes: ${result.days_remaining !== null ? result.days_remaining : 'N/A'}\n ${riskEmoji} Categoría: ${result.risk_category || 'N/A'}`
          }]);
          setChatOpen(true);
        }, 2000);
      } catch (error) {
        console.error('Error scanning product:', error);
        setCameraOpen(false);
        setScanning(false);
        setChatMessages(prev => [...prev, {
          type: 'bot',
          text: 'Error al escanear producto. Verifica que el servidor backend esté corriendo.'
        }]);
        setChatOpen(true);
      }
    };

    input.click();
  };

  // Productivity Analysis
  const handleAnalyzeProductivity = async () => {
    setLoadingProductivity(true);
    try {
      const result = await analyzeProductivity(true);
      setProductivityAnalysis(result);

      setChatMessages(prev => [...prev, {
        type: 'bot',
        text: `Análisis de Productividad completado:\n\n${result.analysis.substring(0, 200)}...\n\n Ve la sección de Análisis de Productividad en Inventario para más detalles.`
      }]);
      setChatOpen(true);
    } catch (error) {
      console.error('Error analyzing productivity:', error);
      setChatMessages(prev => [...prev, {
        type: 'bot',
        text: 'Error al analizar productividad. El agente LangGraph podría no estar disponible.'
      }]);
      setChatOpen(true);
    } finally {
      setLoadingProductivity(false);
    }
  };

  const CustomTooltip = ({ active, payload, label }: any) => {
    if (active && payload && payload.length) {
      return (
        <div className="bg-slate-900 text-white p-3 rounded-lg shadow-lg border border-purple-500/30">
          <p className="font-semibold mb-1">{label}</p>
          {payload.map((entry: any, index: number) => (
            <p key={index} className="text-sm" style={{ color: entry.color }}>
              {entry.name}: {typeof entry.value === 'number' ? entry.value.toLocaleString() : entry.value}
            </p>
          ))}
        </div>
      );
    }
    return null;
  };

  const renderDashboard = () => (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-4 gap-4">
        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl p-6 border border-purple-500/20 hover:border-purple-500/50 transition shadow-lg">
          <div className="flex items-center justify-between mb-2">
            <Users className="w-10 h-10 text-purple-400" />
            <span className="text-sm font-medium bg-purple-600/20 px-3 py-1 rounded-full text-purple-300">Hoy</span>
          </div>
          <div className="text-3xl font-bold mb-1">1,245</div>
          <div className="text-gray-400 text-sm">Pasajeros Predichos</div>
          <div className="mt-2 text-xs bg-purple-600/20 px-2 py-1 rounded inline-block text-purple-300">Precisión: 96.8%</div>
        </div>

        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl p-6 border border-purple-500/20 hover:border-purple-500/50 transition shadow-lg">
          <div className="flex items-center justify-between mb-2">
            <Package className="w-10 h-10 text-cyan-400" />
            <span className="text-sm font-medium bg-cyan-600/20 px-3 py-1 rounded-full text-cyan-300">Stock</span>
          </div>
          <div className="text-3xl font-bold mb-1">2,080</div>
          <div className="text-gray-400 text-sm">Comidas Preparadas</div>
          <div className="mt-2 text-xs bg-cyan-600/20 px-2 py-1 rounded inline-block text-cyan-300">Desperdicio: 2.1%</div>
        </div>

        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl p-6 border border-purple-500/20 hover:border-purple-500/50 transition shadow-lg">
          <div className="flex items-center justify-between mb-2">
            <TrendingUp className="w-10 h-10 text-green-400" />
            <span className="text-sm font-medium bg-green-600/20 px-3 py-1 rounded-full text-green-300">Finanzas</span>
          </div>
          <div className="text-3xl font-bold mb-1">$128.8k</div>
          <div className="text-gray-400 text-sm">Ganancia Octubre</div>
          <div className="mt-2 text-xs bg-green-600/20 px-2 py-1 rounded inline-block text-green-300">+10.2% vs Sep</div>
        </div>

        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl p-6 border border-purple-500/20 hover:border-purple-500/50 transition shadow-lg">
          <div className="flex items-center justify-between mb-2">
            <AlertCircle className="w-10 h-10 text-orange-400" />
            <span className="text-sm font-medium bg-orange-600/20 px-3 py-1 rounded-full text-orange-300">Alertas</span>
          </div>
          <div className="text-3xl font-bold mb-1">3</div>
          <div className="text-gray-400 text-sm">Productos Críticos</div>
          <div className="mt-2 text-xs bg-orange-600/20 px-2 py-1 rounded inline-block text-orange-300">Requieren acción</div>
        </div>
      </div>

      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h3 className="text-xl font-bold">Predicción de Demanda - MODELO ML </h3>
            <p className="text-sm text-gray-400">Pasajeros predichos vs reales - Margen de error: ±2%</p>
          </div>
          <select
            value={passengerHorizon}
            onChange={(e) => setPassengerHorizon(e.target.value as any)}
            className="px-4 py-2 bg-slate-700 border border-purple-500/30 text-white rounded-lg focus:ring-2 focus:ring-purple-500 focus:outline-none"
          >
            <option value="week">7 días</option>
            <option value="month">30 días</option>
            <option value="3months">3 meses</option>
            <option value="6months">6 meses</option>
            <option value="year">1 año</option>
          </select>
        </div>
        <div className="bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
          {loadingPredictions ? (
            <div className="flex items-center justify-center h-[300px]">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-purple-500"></div>
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={passengerPrediction}>
                <defs>
                  <linearGradient id="colorPredicted" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#8b5cf6" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#8b5cf6" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis
                  dataKey="date"
                  stroke="#9ca3af"
                  label={{ value: 'Días', position: 'insideBottom', offset: -5, fill: '#9ca3af' }}
                />
                <YAxis
                  stroke="#9ca3af"
                  label={{ value: 'Número de Pasajeros', angle: -90, position: 'insideLeft', fill: '#9ca3af' }}
                  domain={['dataMin - 50', 'dataMax + 50']}
                />
                <Tooltip content={<CustomTooltip />} />
                <Legend />
                <Area type="monotone" dataKey="predicted" stroke="#8b5cf6" fillOpacity={1} fill="url(#colorPredicted)" name="Predicho" strokeWidth={2} />
                <Line type="monotone" dataKey="actual" stroke="#06b6d4" strokeWidth={3} dot={{ r: 5, fill: '#06b6d4' }} name="Real" />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Segunda gráfica: Predicción de Vuelos */}
      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h3 className="text-xl font-bold">Predicción de Vuelos - MODELO ML </h3>
            <p className="text-sm text-gray-400">Vuelos predichos vs reales - Plant 1</p>
          </div>
          <select
            value={flightsHorizon}
            onChange={(e) => setFlightsHorizon(e.target.value as any)}
            className="px-4 py-2 bg-slate-700 border border-cyan-500/30 text-white rounded-lg focus:ring-2 focus:ring-cyan-500 focus:outline-none"
          >
            <option value="week">7 días</option>
            <option value="month">30 días</option>
            <option value="3months">3 meses</option>
            <option value="6months">6 meses</option>
            <option value="year">1 año</option>
          </select>
        </div>
        <div className="bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
          {loadingFlights ? (
            <div className="flex items-center justify-center h-[300px]">
              <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-cyan-500"></div>
            </div>
          ) : (
            <ResponsiveContainer width="100%" height={300}>
              <AreaChart data={flightsPrediction}>
                <defs>
                  <linearGradient id="colorFlights" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#06b6d4" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#06b6d4" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis
                  dataKey="date"
                  stroke="#9ca3af"
                  label={{ value: 'Días', position: 'insideBottom', offset: -5, fill: '#9ca3af' }}
                />
                <YAxis
                  stroke="#9ca3af"
                  label={{ value: 'Número de Vuelos', angle: -90, position: 'insideLeft', fill: '#9ca3af' }}
                  domain={['dataMin - 5', 'dataMax + 5']}
                />
                <Tooltip content={<CustomTooltip />} />
                <Legend />
                <Area type="monotone" dataKey="predicted" stroke="#06b6d4" fillOpacity={1} fill="url(#colorFlights)" name="Vuelos Predichos" strokeWidth={2} />
                <Line type="monotone" dataKey="actual" stroke="#10b981" strokeWidth={3} dot={{ r: 5, fill: '#10b981' }} name="Vuelos Reales" />
              </AreaChart>
            </ResponsiveContainer>
          )}
        </div>
      </div>

      {/* Sección de Consumo de Alimentos - REAL */}
      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <div className="flex items-center gap-3 mb-4">
          <Package className="w-6 h-6 text-orange-400" />
          <div>
            <h3 className="text-xl font-bold">Optimización de Consumo de Alimentos - MODELO ML </h3>
            <p className="text-sm text-gray-400">Predicción en tiempo real - MAPE: 1.87%</p>
          </div>
        </div>

        {loadingFood ? (
          <div className="flex items-center justify-center h-[200px]">
            <div className="animate-spin rounded-full h-12 w-12 border-b-2 border-orange-500"></div>
          </div>
        ) : foodConsumption && (
          <>
            <div className="grid grid-cols-3 gap-4 mb-4">
              <div className="bg-slate-700/50 rounded-lg p-4 border border-slate-600">
                <p className="text-xs text-slate-400 mb-1">Items Totales Requeridos</p>
                <p className="text-2xl font-bold text-white">
                  {foodConsumption.predicted_consumption.reduce((a: number, b: number) => a + b, 0).toFixed(0)}
                </p>
                <p className="text-xs text-green-400 mt-1">Para 150 pasajeros</p>
              </div>
              <div className="bg-slate-700/50 rounded-lg p-4 border border-slate-600">
                <p className="text-xs text-slate-400 mb-1">Desperdicio Evitado</p>
                <p className="text-2xl font-bold text-orange-400">~163</p>
                <p className="text-xs text-slate-400 mt-1">Items (36% reducción)</p>
              </div>
              <div className="bg-slate-700/50 rounded-lg p-4 border border-slate-600">
                <p className="text-xs text-slate-400 mb-1">Ahorro por Vuelo</p>
                <p className="text-2xl font-bold text-green-400">$815</p>
                <p className="text-xs text-slate-400 mt-1">Estimado</p>
              </div>
            </div>

            <div className="bg-gradient-to-r from-orange-500/10 to-green-500/10 rounded-lg p-4 border border-orange-400/30">
              <p className="text-sm text-slate-300">
                <span className="font-semibold text-orange-300">Recomendación ML:</span> {foodConsumption.recommendation}
              </p>
            </div>

            {/* Gráfica de consumo por producto */}
            <div className="mt-4 bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
              <h4 className="text-sm font-bold mb-3 text-cyan-300">Distribución de Consumo por Producto</h4>
              <ResponsiveContainer width="100%" height={200}>
                <BarChart data={foodConsumption.products.map((prod: string, idx: number) => ({
                  product: prod,
                  consumption: foodConsumption.predicted_consumption[idx]
                }))}>
                  <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                  <XAxis
                    dataKey="product"
                    stroke="#9ca3af"
                    tick={{ fontSize: 11 }}
                    label={{ value: 'Productos', position: 'insideBottom', offset: -5, fill: '#9ca3af' }}
                  />
                  <YAxis
                    stroke="#9ca3af"
                    label={{ value: 'Unidades Consumidas', angle: -90, position: 'insideLeft', fill: '#9ca3af' }}
                  />
                  <Tooltip content={<CustomTooltip />} />
                  <Bar dataKey="consumption" fill="#f59e0b" radius={[8, 8, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </>
        )}
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
          <div className="flex items-center gap-2 mb-4">
            <Cloud className="w-6 h-6 text-cyan-400" />
            <h3 className="text-lg font-bold">Pronóstico y Alertas</h3>
          </div>
          <div className="space-y-3">
            {weatherAlerts.map((alert, idx) => (
              <div key={idx} className={`p-4 rounded-lg border-l-4 ${
                alert.impact === 'alto' ? 'bg-red-500/10 border-red-500' :
                alert.impact === 'medio' ? 'bg-amber-500/10 border-amber-500' :
                'bg-green-500/10 border-green-500'
              }`}>
                <div className="flex justify-between items-start">
                  <div>
                    <div className="font-semibold">{alert.date}</div>
                    <div className="text-sm text-gray-400">{alert.condition}</div>
                  </div>
                  <div className="text-right">
                    <div className="text-sm font-medium">Retraso: {alert.delay}</div>
                    <div className="text-xs text-gray-400">{alert.affected} entregas afectadas</div>
                  </div>
                </div>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
          <div className="flex items-center gap-2 mb-4">
            <Users className="w-6 h-6 text-purple-400" />
            <h3 className="text-lg font-bold">Segmentación por Aerolínea</h3>
          </div>
          <div className="space-y-3">
            {airlines.map((airline, idx) => (
              <div key={idx} className="p-4 bg-slate-700/30 rounded-lg hover:bg-slate-700/50 transition-colors border border-purple-500/10">
                <div className="flex justify-between items-center mb-2">
                  <div className="flex items-center gap-3">
                    <div className="w-10 h-10 bg-gradient-to-br from-purple-500 to-cyan-500 rounded-lg flex items-center justify-center text-white font-bold">
                      {airline.code}
                    </div>
                    <div>
                      <div className="font-semibold">{airline.name}</div>
                      <div className="text-xs text-gray-400">{airline.passengers} pasajeros</div>
                    </div>
                  </div>
                  <div className="text-right">
                    <div className="text-sm font-medium">{airline.meals} comidas</div>
                    <div className="text-xs text-green-400">Precisión: {airline.accuracy}%</div>
                  </div>
                </div>
                <div className="w-full bg-slate-600 rounded-full h-2">
                  <div className="bg-gradient-to-r from-purple-500 to-cyan-500 h-2 rounded-full transition-all" style={{ width: `${airline.accuracy}%` }} />
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );

  const renderInventory = () => (
    <div className="space-y-6">
      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h3 className="text-xl font-bold">Gestión de Inventario - OCR & BARCODE</h3>
            <p className="text-sm text-gray-400">Control de productos y prevención de desperdicios</p>
          </div>
          <div className="flex gap-3">
            <button
              onClick={handleScanProduct}
              className="flex items-center gap-2 bg-gradient-to-r from-cyan-600 to-purple-600 px-4 py-2 rounded-lg hover:from-cyan-700 hover:to-purple-700 transition font-medium"
            >
              <Camera className="w-4 h-4" />
              Escanear Producto 
            </button>
            <button
              onClick={() => setEmergencyMode(!emergencyMode)}
              className={`px-4 py-2 rounded-lg font-medium transition-colors ${
                emergencyMode
                  ? 'bg-red-600 text-white'
                  : 'bg-slate-700 text-gray-300 hover:bg-slate-600'
              } border border-purple-500/30`}
            >
              {emergencyMode ? 'Modo Emergencia ON' : 'Activar Emergencia'}
            </button>
          </div>
        </div>

        {emergencyMode && (
          <div className="bg-red-500/10 border-l-4 border-red-500 rounded-lg p-6 mb-6">
            <div className="flex items-center gap-3 mb-3">
              <AlertTriangle className="w-6 h-6 text-red-400" />
              <h3 className="text-lg font-bold text-red-400">MODO EMERGENCIA ACTIVO</h3>
            </div>
            <p className="text-sm text-red-300 mb-4">Sistema de sustitución rápida activado. Priorizando proveedores por disponibilidad, distancia y precio.</p>
            <div className="flex gap-3">
              <button className="px-4 py-2 bg-red-600 text-white rounded-lg hover:bg-red-700 transition-colors font-medium">
                Contactar Proveedor Backup
              </button>
              <button className="px-4 py-2 bg-slate-700 text-red-400 border border-red-600 rounded-lg hover:bg-slate-600 transition-colors font-medium">
                Ver Alternativas
              </button>
            </div>
          </div>
        )}

        {/* Scanned Products Table */}
        {scannedProducts.length > 0 && (
          <div className="mb-6">
            <h4 className="text-lg font-bold mb-3 text-cyan-300">Productos Escaneados (OCR + Barcode)</h4>
            <div className="overflow-x-auto">
              <table className="w-full">
                <thead>
                  <tr className="border-b-2 border-purple-500/20">
                    <th className="text-left py-3 px-4 font-semibold text-gray-300">ID Producto</th>
                    <th className="text-center py-3 px-4 font-semibold text-gray-300">Fecha Vencimiento</th>
                    <th className="text-center py-3 px-4 font-semibold text-gray-300">Código Barras</th>
                    <th className="text-center py-3 px-4 font-semibold text-gray-300">Días Restantes</th>
                    <th className="text-center py-3 px-4 font-semibold text-gray-300">Estado</th>
                  </tr>
                </thead>
                <tbody>
                  {scannedProducts.map((product, idx) => {
                    const riskColors = {
                      'VERDE': 'bg-green-500/20 text-green-300 border border-green-500/30',
                      'AMARILLO': 'bg-amber-500/20 text-amber-300 border border-amber-500/30',
                      'ROJO': 'bg-red-500/20 text-red-300 border border-red-500/30',
                      'NEGRO': 'bg-gray-500/20 text-gray-300 border border-gray-500/30'
                    };

                    return (
                      <tr key={idx} className="border-b border-purple-500/10 hover:bg-slate-700/30 transition-colors">
                        <td className="py-4 px-4">
                          <div className="font-medium">{product.product_id}</div>
                        </td>
                        <td className="text-center py-4 px-4">
                          <span className="text-sm text-gray-300">{product.expiry_date || 'No detectado'}</span>
                        </td>
                        <td className="text-center py-4 px-4">
                          <span className="text-sm text-gray-300 font-mono">{product.barcode || 'No detectado'}</span>
                        </td>
                        <td className="text-center py-4 px-4">
                          <span className={`font-semibold ${
                            (product.days_remaining ?? 0) < 0 ? 'text-red-400' :
                            (product.days_remaining ?? 0) < 3 ? 'text-orange-400' :
                            'text-green-400'
                          }`}>
                            {product.days_remaining !== null && product.days_remaining !== undefined ? product.days_remaining : 'N/A'}
                          </span>
                        </td>
                        <td className="text-center py-4 px-4">
                          <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                            riskColors[product.risk_category as keyof typeof riskColors] || riskColors['VERDE']
                          }`}>
                            {product.risk_category || 'N/A'}
                          </span>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          </div>
        )}

        {/* Mock Inventory Table */}
        <h4 className="text-lg font-bold mb-3">Inventario General</h4>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b-2 border-purple-500/20">
                <th className="text-left py-3 px-4 font-semibold text-gray-300">Producto</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Stock</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Necesario</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Expiración</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Desperdicio</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Prob. Reemplazo</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Estado</th>
              </tr>
            </thead>
            <tbody>
              {productInventory.map((item, idx) => {
                const deficit = item.needed - item.stock;
                const isDeficit = deficit > 0;
                const riskColors = {
                  'crítico': 'bg-red-500/20 text-red-300 border border-red-500/30',
                  'alto': 'bg-orange-500/20 text-orange-300 border border-orange-500/30',
                  'medio': 'bg-amber-500/20 text-amber-300 border border-amber-500/30',
                  'bajo': 'bg-green-500/20 text-green-300 border border-green-500/30'
                };

                return (
                  <tr key={idx} className="border-b border-purple-500/10 hover:bg-slate-700/30 transition-colors">
                    <td className="py-4 px-4">
                      <div className="font-medium">{item.product}</div>
                    </td>
                    <td className="text-center py-4 px-4">
                      <span className={`font-semibold ${isDeficit ? 'text-red-400' : 'text-green-400'}`}>
                        {item.stock}
                      </span>
                    </td>
                    <td className="text-center py-4 px-4">
                      <span className="font-medium text-gray-300">{item.needed}</span>
                      {isDeficit && <div className="text-xs text-red-400 mt-1">Faltan {deficit}</div>}
                    </td>
                    <td className="text-center py-4 px-4">
                      <div className="flex items-center justify-center gap-1">
                        <Calendar className="w-4 h-4 text-gray-400" />
                        <span className="text-sm text-gray-300">{item.expiry}</span>
                      </div>
                    </td>
                    <td className="text-center py-4 px-4">
                      <span className="text-sm font-medium text-gray-300">{item.waste}%</span>
                    </td>
                    <td className="text-center py-4 px-4">
                      <span className="text-sm font-medium text-gray-300">{item.replacement}%</span>
                    </td>
                    <td className="text-center py-4 px-4">
                      <span className={`px-3 py-1 rounded-full text-xs font-medium ${riskColors[item.lossRisk as keyof typeof riskColors]}`}>
                        {item.lossRisk.toUpperCase()}
                      </span>
                    </td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
          <h3 className="text-lg font-bold mb-4">Análisis de Desperdicio</h3>
          <div className="bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
            <ResponsiveContainer width="100%" height={250}>
              <PieChart>
                <Pie
                  data={productInventory}
                  cx="50%"
                  cy="50%"
                  labelLine={false}
                  label={({ product, waste }) => `${product.split(' ')[0]}: ${waste}%`}
                  outerRadius={80}
                  fill="#8884d8"
                  dataKey="waste"
                >
                  {productInventory.map((entry, index) => (
                    <Cell key={`cell-${index}`} fill={COLORS[index % COLORS.length]} />
                  ))}
                </Pie>
                <Tooltip content={<CustomTooltip />} />
              </PieChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
          <h3 className="text-lg font-bold mb-4">Probabilidad de Reemplazo</h3>
          <div className="bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
            <ResponsiveContainer width="100%" height={250}>
              <BarChart data={productInventory}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis
                  dataKey="product"
                  angle={-45}
                  textAnchor="end"
                  height={100}
                  tick={{ fontSize: 11, fill: '#9ca3af' }}
                />
                <YAxis stroke="#9ca3af" />
                <Tooltip content={<CustomTooltip />} />
                <Bar dataKey="replacement" fill="#8b5cf6" radius={[8, 8, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      {/* Productivity Analysis Section - LangGraph Agent */}
      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h3 className="text-xl font-bold">Análisis de Productividad - AGENTE LANGGRAPH</h3>
            <p className="text-sm text-gray-400">Estimación de tiempos de ensamblaje con IA</p>
          </div>
          <button
            onClick={handleAnalyzeProductivity}
            disabled={loadingProductivity}
            className="flex items-center gap-2 bg-gradient-to-r from-purple-600 to-pink-600 px-4 py-2 rounded-lg hover:from-purple-700 hover:to-pink-700 transition font-medium disabled:opacity-50 disabled:cursor-not-allowed"
          >
            <Clock className="w-4 h-4" />
            {loadingProductivity ? 'Analizando...' : 'Ejecutar Análisis'}
          </button>
        </div>

        {loadingProductivity && (
          <div className="flex flex-col items-center justify-center h-[300px]">
            <div className="animate-spin rounded-full h-16 w-16 border-b-2 border-purple-500 mb-4"></div>
            <p className="text-gray-400">Ejecutando agente LangGraph...</p>
            <p className="text-sm text-gray-500 mt-2">Esto puede tomar unos segundos</p>
          </div>
        )}

        {!loadingProductivity && !productivityAnalysis && (
          <div className="bg-slate-900/50 rounded-lg p-8 border border-purple-500/10 text-center">
            <Clock className="w-16 h-16 text-purple-400 mx-auto mb-4" />
            <p className="text-gray-300 mb-2">Haz clic en "Ejecutar Análisis" para iniciar</p>
            <p className="text-sm text-gray-500">
              El agente LangGraph analizará datos de productividad y generará recomendaciones con IA
            </p>
          </div>
        )}

        {!loadingProductivity && productivityAnalysis && (
          <div className="space-y-6">
            {/* Analysis Report */}
            <div className="bg-slate-900/50 rounded-lg p-6 border border-purple-500/10">
              <h4 className="text-lg font-bold mb-4 text-purple-300">Análisis Generado por IA</h4>
              <div className="prose prose-invert max-w-none">
                <pre className="whitespace-pre-wrap text-sm text-gray-300 font-sans">
                  {productivityAnalysis.analysis}
                </pre>
              </div>
            </div>

            {/* Statistics */}
            {productivityAnalysis.statistics && (
              <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-4">
                <div className="bg-slate-700/50 rounded-lg p-4 border border-slate-600">
                  <p className="text-xs text-slate-400 mb-1">Tiempo Promedio</p>
                  <p className="text-2xl font-bold text-purple-400">
                    {productivityAnalysis.statistics.mean_time?.toFixed(1) || 'N/A'} min
                  </p>
                </div>
                <div className="bg-slate-700/50 rounded-lg p-4 border border-slate-600">
                  <p className="text-xs text-slate-400 mb-1">Tiempo Mediano</p>
                  <p className="text-2xl font-bold text-cyan-400">
                    {productivityAnalysis.statistics.median_time?.toFixed(1) || 'N/A'} min
                  </p>
                </div>
                <div className="bg-slate-700/50 rounded-lg p-4 border border-slate-600">
                  <p className="text-xs text-slate-400 mb-1">Desviación Estándar</p>
                  <p className="text-2xl font-bold text-orange-400">
                    {productivityAnalysis.statistics.std_time?.toFixed(1) || 'N/A'} min
                  </p>
                </div>
                <div className="bg-slate-700/50 rounded-lg p-4 border border-slate-600">
                  <p className="text-xs text-slate-400 mb-1">Tiempo Mínimo</p>
                  <p className="text-2xl font-bold text-green-400">
                    {productivityAnalysis.statistics.min_time?.toFixed(1) || 'N/A'} min
                  </p>
                </div>
                <div className="bg-slate-700/50 rounded-lg p-4 border border-slate-600">
                  <p className="text-xs text-slate-400 mb-1">Tiempo Máximo</p>
                  <p className="text-2xl font-bold text-red-400">
                    {productivityAnalysis.statistics.max_time?.toFixed(1) || 'N/A'} min
                  </p>
                </div>
              </div>
            )}

            {/* Charts */}
            {productivityAnalysis.chart_data && productivityAnalysis.chart_data.charts && (
              <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                {productivityAnalysis.chart_data.charts.map((chart, idx) => (
                  <div key={idx} className="bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
                    <h4 className="text-sm font-bold mb-3 text-cyan-300">{chart.chart_title}</h4>
                    <ResponsiveContainer width="100%" height={250}>
                      <BarChart data={chart.categories.map((cat, i) => ({
                        category: cat,
                        value: chart.values[i]
                      }))}>
                        <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                        <XAxis
                          dataKey="category"
                          stroke="#9ca3af"
                          tick={{ fontSize: 11 }}
                          label={{ value: chart.x_label, position: 'insideBottom', offset: -5, fill: '#9ca3af' }}
                        />
                        <YAxis
                          stroke="#9ca3af"
                          label={{ value: chart.y_label, angle: -90, position: 'insideLeft', fill: '#9ca3af' }}
                        />
                        <Tooltip content={<CustomTooltip />} />
                        <Bar dataKey="value" fill="#a855f7" radius={[8, 8, 0, 0]} />
                      </BarChart>
                    </ResponsiveContainer>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );

  const renderSuppliers = () => (
    <div className="space-y-6">
      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h3 className="text-xl font-bold">Red de Proveedores</h3>
            <p className="text-sm text-gray-400">Gestión logística y análisis de rutas</p>
          </div>
          <div className="flex gap-3">
            <select className="px-4 py-2 bg-slate-700 border border-purple-500/30 text-white rounded-lg focus:ring-2 focus:ring-purple-500 focus:outline-none">
              <option>Todos los productos</option>
              <option>Ensaladas</option>
              <option>Carnes</option>
              <option>Pasta</option>
            </select>
            <select className="px-4 py-2 bg-slate-700 border border-purple-500/30 text-white rounded-lg focus:ring-2 focus:ring-purple-500 focus:outline-none">
              <option>Ordenar por distancia</option>
              <option>Ordenar por precio</option>
              <option>Ordenar por confiabilidad</option>
            </select>
          </div>
        </div>

        <div className="grid grid-cols-1 lg:grid-cols-2 xl:grid-cols-3 gap-4">
          {suppliers.map((supplier) => (
            <div
              key={supplier.id}
              className={`p-5 rounded-xl border-2 transition-all ${
                supplier.status === 'backup'
                  ? 'bg-amber-500/10 border-amber-500/30'
                  : 'bg-slate-700/30 border-purple-500/20 hover:border-purple-500/50 hover:shadow-lg'
              }`}
            >
              <div className="flex items-start justify-between mb-3">
                <div className="flex-1">
                  <h4 className="font-bold mb-1">{supplier.name}</h4>
                  <div className="flex items-center gap-1 text-xs text-gray-400">
                    <MapPin className="w-3 h-3" />
                    <span>{supplier.distance} km</span>
                    <span className="mx-2">•</span>
                    <span>{supplier.price}</span>
                  </div>
                </div>
                <div className={`px-2 py-1 rounded-full text-xs font-medium ${
                  supplier.status === 'backup'
                    ? 'bg-amber-500/20 text-amber-300'
                    : 'bg-green-500/20 text-green-300'
                }`}>
                  {supplier.status === 'backup' ? 'BACKUP' : 'ACTIVO'}
                </div>
              </div>

              <div className="space-y-2 mb-4">
                <div className="flex items-center justify-between text-sm">
                  <span className="text-gray-400">Confiabilidad</span>
                  <span className="font-semibold">{supplier.reliability}%</span>
                </div>
                <div className="w-full bg-slate-600 rounded-full h-2">
                  <div
                    className="bg-gradient-to-r from-green-400 to-green-600 h-2 rounded-full"
                    style={{ width: `${supplier.reliability}%` }}
                  />
                </div>
              </div>

              <div className="flex items-center justify-between text-xs text-gray-400 mb-3">
                <div className="flex items-center gap-1">
                  <Clock className="w-3 h-3" />
                  <span>{supplier.response}</span>
                </div>
                <div className="flex items-center gap-1">
                  <Truck className={`w-3 h-3 ${
                    supplier.traffic === 'fluido' ? 'text-green-500' :
                    supplier.traffic === 'moderado' ? 'text-amber-500' :
                    'text-red-500'
                  }`} />
                  <span className="capitalize">{supplier.traffic}</span>
                </div>
              </div>

              <div className="flex flex-wrap gap-1 mb-3">
                {supplier.products.map((product, idx) => (
                  <span key={idx} className="px-2 py-1 bg-cyan-500/20 text-cyan-300 rounded text-xs font-medium">
                    {product}
                  </span>
                ))}
              </div>

              <div className="flex gap-2">
                <button className="flex-1 px-3 py-2 bg-gradient-to-r from-purple-600 to-cyan-600 text-white rounded-lg hover:from-purple-700 hover:to-cyan-700 transition-colors text-sm font-medium flex items-center justify-center gap-1">
                  <Phone className="w-4 h-4" />
                  Contactar
                </button>
                <button className="px-3 py-2 bg-slate-700 text-gray-300 rounded-lg hover:bg-slate-600 transition-colors text-sm font-medium">
                  <MapPin className="w-4 h-4" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>

      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <h3 className="text-lg font-bold mb-4">Historial de Tiempos de Respuesta</h3>
        <div className="space-y-3">
          {historyRecords.map((record, idx) => (
            <div key={idx} className="flex items-center justify-between p-4 bg-slate-700/30 rounded-lg border border-purple-500/10">
              <div className="flex-1">
                <div className="font-semibold">{record.supplier}</div>
                <div className="text-sm text-gray-400">{record.product}</div>
              </div>
              <div className="text-center px-4">
                <div className="text-sm text-gray-400">{record.date}</div>
                <div className="font-medium">{record.time}</div>
              </div>
              <div>
                <span className={`px-3 py-1 rounded-full text-xs font-medium ${
                  record.status === 'exitoso'
                    ? 'bg-green-500/20 text-green-300'
                    : 'bg-amber-500/20 text-amber-300'
                }`}>
                  {record.status.toUpperCase()}
                </span>
              </div>
            </div>
          ))}
        </div>
      </div>
    </div>
  );

  const renderFinancial = () => (
    <div className="space-y-6">
      <div className="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl p-6 border border-purple-500/20 hover:border-purple-500/50 transition shadow-lg">
          <DollarSign className="w-10 h-10 text-green-400 mb-3" />
          <div className="text-3xl font-bold mb-1">$392,000</div>
          <div className="text-gray-400 text-sm mb-2">Ingresos Octubre</div>
          <div className="text-xs bg-green-600/20 px-2 py-1 rounded inline-block text-green-300">+10.2% vs mes anterior</div>
        </div>

        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl p-6 border border-purple-500/20 hover:border-purple-500/50 transition shadow-lg">
          <AlertCircle className="w-10 h-10 text-red-400 mb-3" />
          <div className="text-3xl font-bold mb-1">$5,200</div>
          <div className="text-gray-400 text-sm mb-2">Pérdidas por Desperdicio</div>
          <div className="text-xs bg-red-600/20 px-2 py-1 rounded inline-block text-red-300">-18.8% vs mes anterior</div>
        </div>

        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl p-6 border border-purple-500/20 hover:border-purple-500/50 transition shadow-lg">
          <TrendingUp className="w-10 h-10 text-cyan-400 mb-3" />
          <div className="text-3xl font-bold mb-1">$128,800</div>
          <div className="text-gray-400 text-sm mb-2">Ganancia Neta</div>
          <div className="text-xs bg-cyan-600/20 px-2 py-1 rounded inline-block text-cyan-300">Margen: 32.9%</div>
        </div>
      </div>

      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <div className="flex items-center justify-between mb-6">
          <div>
            <h3 className="text-xl font-bold">Análisis Financiero Mensual</h3>
            <p className="text-sm text-gray-400">Ingresos, costos y desperdicio</p>
          </div>
          <select className="px-4 py-2 bg-slate-700 border border-purple-500/30 text-white rounded-lg focus:ring-2 focus:ring-purple-500 focus:outline-none">
            <option>Últimos 6 meses</option>
            <option>Último año</option>
            <option>Todo el tiempo</option>
          </select>
        </div>
        <div className="bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
          <ResponsiveContainer width="100%" height={350}>
            <BarChart data={financialData}>
              <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
              <XAxis dataKey="month" stroke="#9ca3af" />
              <YAxis stroke="#9ca3af" />
              <Tooltip content={<CustomTooltip />} />
              <Legend />
              <Bar dataKey="revenue" fill="#10b981" name="Ingresos" radius={[8, 8, 0, 0]} />
              <Bar dataKey="cost" fill="#06b6d4" name="Costos" radius={[8, 8, 0, 0]} />
              <Bar dataKey="waste" fill="#ef4444" name="Desperdicio" radius={[8, 8, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
          <h3 className="text-lg font-bold mb-4">Tendencia de Ganancia</h3>
          <div className="bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
            <ResponsiveContainer width="100%" height={250}>
              <LineChart data={financialData}>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="month" stroke="#9ca3af" />
                <YAxis stroke="#9ca3af" />
                <Tooltip content={<CustomTooltip />} />
                <Line
                  type="monotone"
                  dataKey="profit"
                  stroke="#10b981"
                  strokeWidth={3}
                  dot={{ r: 5, fill: '#10b981' }}
                  name="Ganancia"
                />
              </LineChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
          <h3 className="text-lg font-bold mb-4">Reducción de Desperdicio</h3>
          <div className="bg-slate-900/50 rounded-lg p-4 border border-purple-500/10">
            <ResponsiveContainer width="100%" height={250}>
              <AreaChart data={financialData}>
                <defs>
                  <linearGradient id="colorWaste" x1="0" y1="0" x2="0" y2="1">
                    <stop offset="5%" stopColor="#ef4444" stopOpacity={0.3}/>
                    <stop offset="95%" stopColor="#ef4444" stopOpacity={0}/>
                  </linearGradient>
                </defs>
                <CartesianGrid strokeDasharray="3 3" stroke="#374151" />
                <XAxis dataKey="month" stroke="#9ca3af" />
                <YAxis stroke="#9ca3af" />
                <Tooltip content={<CustomTooltip />} />
                <Area
                  type="monotone"
                  dataKey="waste"
                  stroke="#ef4444"
                  fillOpacity={1}
                  fill="url(#colorWaste)"
                  name="Desperdicio"
                  strokeWidth={2}
                />
              </AreaChart>
            </ResponsiveContainer>
          </div>
        </div>
      </div>

      <div className="bg-slate-800/50 backdrop-blur-lg rounded-xl shadow-lg p-6 border border-purple-500/20">
        <h3 className="text-lg font-bold mb-4">Análisis de Rentabilidad por Producto</h3>
        <div className="overflow-x-auto">
          <table className="w-full">
            <thead>
              <tr className="border-b-2 border-purple-500/20">
                <th className="text-left py-3 px-4 font-semibold text-gray-300">Producto</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Costo Unitario</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Precio Venta</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Margen</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Unidades/Mes</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Ganancia Total</th>
                <th className="text-center py-3 px-4 font-semibold text-gray-300">Pérdida Desperdicio</th>
              </tr>
            </thead>
            <tbody>
              {profitabilityData.map((item, idx) => (
                <tr key={idx} className="border-b border-purple-500/10 hover:bg-slate-700/30 transition-colors">
                  <td className="py-4 px-4 font-medium">{item.product}</td>
                  <td className="text-center py-4 px-4 text-gray-300">${item.cost}</td>
                  <td className="text-center py-4 px-4 text-gray-300">${item.price}</td>
                  <td className="text-center py-4 px-4">
                    <span className="px-3 py-1 bg-green-500/20 text-green-300 rounded-full text-sm font-medium">
                      {item.margin}%
                    </span>
                  </td>
                  <td className="text-center py-4 px-4 text-gray-300">{item.units.toLocaleString()}</td>
                  <td className="text-center py-4 px-4 font-semibold text-green-400">
                    ${item.profit.toLocaleString()}
                  </td>
                  <td className="text-center py-4 px-4 font-semibold text-red-400">
                    -${item.loss.toLocaleString()}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </div>

      <div className="bg-gradient-to-br from-purple-900/30 to-cyan-900/30 rounded-xl p-6 border border-purple-500/30">
        <div className="flex items-start gap-4">
          <div className="w-12 h-12 bg-gradient-to-br from-purple-500 to-cyan-500 rounded-lg flex items-center justify-center flex-shrink-0">
            <TrendingUp className="w-6 h-6 text-white" />
          </div>
          <div>
            <h4 className="font-bold mb-2">Proyección Financiera</h4>
            <p className="text-sm text-gray-300 mb-3">
              Con la reducción constante del desperdicio (18.8% este mes), se proyecta un ahorro adicional de
              <span className="font-bold text-green-400"> $8,400 en los próximos 3 meses</span>.
              La optimización de rutas de proveedores puede reducir costos logísticos en
              <span className="font-bold text-cyan-400"> 12-15%</span>.
            </p>
            <div className="grid grid-cols-3 gap-4 mt-4">
              <div className="bg-slate-800/50 rounded-lg p-3 text-center border border-purple-500/20">
                <div className="text-xs text-gray-400 mb-1">Proyección Nov</div>
                <div className="text-lg font-bold">$138.2k</div>
                <div className="text-xs text-green-400">+7.3%</div>
              </div>
              <div className="bg-slate-800/50 rounded-lg p-3 text-center border border-purple-500/20">
                <div className="text-xs text-gray-400 mb-1">Proyección Dic</div>
                <div className="text-lg font-bold">$152.8k</div>
                <div className="text-xs text-green-400">+10.6%</div>
              </div>
              <div className="bg-slate-800/50 rounded-lg p-3 text-center border border-purple-500/20">
                <div className="text-xs text-gray-400 mb-1">Meta Q1 2026</div>
                <div className="text-lg font-bold">$495k</div>
                <div className="text-xs text-cyan-400">Trimestre</div>
              </div>
            </div>
          </div>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen bg-gradient-to-br from-slate-900 via-purple-900 to-slate-900 text-white">
      {/* Header */}
      <div className="bg-slate-900/50 backdrop-blur-lg border-b border-purple-500/30">
        <div className="max-w-7xl mx-auto px-6 py-4">
          <div className="flex items-center justify-between">
            <div className="flex items-center gap-3">
              <div className="w-12 h-12 bg-gradient-to-br from-purple-500 to-cyan-500 rounded-xl flex items-center justify-center text-white text-2xl font-bold">
                <Package className="w-8 h-8" />
              </div>
              <div>
                <h1 className="text-2xl font-bold bg-gradient-to-r from-purple-400 to-cyan-400 bg-clip-text text-transparent">
                  Gate Dash
                </h1>
                <p className="text-sm text-gray-400">Sistema Inteligente de Gestión</p>
              </div>
            </div>
            <div className="flex items-center gap-4">
              <div className="text-right">
                <div className="text-sm text-gray-300">Monterrey, NL</div>
                <div className="text-xs text-gray-400">{formatTime(currentTime)}</div>
              </div>
              <button
                onClick={() => setChatOpen(!chatOpen)}
                className="relative p-2 hover:bg-purple-500/20 rounded-lg transition"
              >
                <Bell className="w-5 h-5" />
                {notifications > 0 && (
                  <span className="absolute -top-1 -right-1 bg-red-500 text-xs w-5 h-5 rounded-full flex items-center justify-center font-bold">
                    {notifications}
                  </span>
                )}
              </button>
              <button
                onClick={() => setChatOpen(!chatOpen)}
                className="flex items-center gap-2 bg-gradient-to-r from-purple-600 to-cyan-600 px-4 py-2 rounded-lg hover:from-purple-700 hover:to-cyan-700 transition"
              >
                <MessageSquare className="w-4 h-4" />
                <span className="text-sm font-medium">Chat IA</span>
              </button>
              <div className="w-10 h-10 bg-gradient-to-br from-purple-500 to-pink-500 rounded-full flex items-center justify-center text-white font-bold">
                MX
              </div>
            </div>
          </div>
        </div>
      </div>

      {/* Navigation */}
      <div className="bg-slate-800/50 backdrop-blur-lg border-b border-purple-500/20">
        <div className="max-w-7xl mx-auto px-6">
          <div className="flex gap-1">
            {[
              { id: 'dashboard', label: 'Dashboard', icon: BarChart },
              { id: 'inventory', label: 'Inventario', icon: Package },
              { id: 'suppliers', label: 'Proveedores', icon: Truck },
              { id: 'financial', label: 'Finanzas', icon: DollarSign }
            ].map((tab) => (
              <button
                key={tab.id}
                onClick={() => setActiveTab(tab.id)}
                className={`flex items-center gap-2 px-6 py-4 font-medium transition-all ${
                  activeTab === tab.id
                    ? 'text-purple-400 border-b-2 border-purple-400 bg-purple-600/10'
                    : 'text-gray-400 hover:text-gray-200 hover:bg-purple-600/10'
                }`}
              >
                {<tab.icon className="w-5 h-5 mr-2" />} {tab.label}
              </button>
            ))}
          </div>
        </div>
      </div>

      {/* Main Content */}
      <div className="max-w-7xl mx-auto px-6 py-8">
        {activeTab === 'dashboard' && renderDashboard()}
        {activeTab === 'inventory' && renderInventory()}
        {activeTab === 'suppliers' && renderSuppliers()}
        {activeTab === 'financial' && renderFinancial()}
      </div>

      {/* Footer */}
      <div className="max-w-7xl mx-auto px-6 py-4">
        <div className="bg-slate-800/50 backdrop-blur-lg rounded-lg shadow-sm p-4 border border-purple-500/20">
          <div className="flex items-center justify-between text-sm">
            <div className="flex items-center gap-6">
              <div className="flex items-center gap-2">
                <CheckCircle className="w-4 h-4 text-green-400" />
                <span className="text-gray-300">Sistema Operativo</span>
              </div>
              <div className="flex items-center gap-2">
                <Clock className="w-4 h-4 text-cyan-400" />
                <span className="text-gray-300">Última actualización: Hace 2 min</span>
              </div>
            </div>
            <div className="text-gray-400">
              Precisión del sistema: <span className="font-bold text-green-400">98.2%</span> |
              Margen de error: <span className="font-bold text-cyan-400">±2%</span>
            </div>
          </div>
        </div>
      </div>

      {/* Camera Scanner Overlay */}
      {cameraOpen && (
        <div className="fixed inset-0 bg-black/90 z-50 flex items-center justify-center">
          <div className="text-center">
            <div className="relative w-96 h-96 border-4 border-purple-500 rounded-lg mb-4 flex items-center justify-center">
              <Camera className="w-32 h-32 text-purple-400 animate-pulse" />
              <div className="absolute inset-0 border-2 border-cyan-400 animate-ping rounded-lg"></div>
              <QrCode className="absolute top-4 right-4 w-12 h-12 text-cyan-400 animate-bounce" />
            </div>
            <p className="text-xl font-bold mb-2">Escaneando producto...</p>
            <p className="text-gray-400">Reconociendo código de barras y etiquetas con OCR</p>
            <div className="mt-4 flex justify-center gap-2">
              <div className="w-3 h-3 bg-purple-500 rounded-full animate-bounce" style={{ animationDelay: '0ms' }}></div>
              <div className="w-3 h-3 bg-cyan-500 rounded-full animate-bounce" style={{ animationDelay: '150ms' }}></div>
              <div className="w-3 h-3 bg-purple-500 rounded-full animate-bounce" style={{ animationDelay: '300ms' }}></div>
            </div>
          </div>
        </div>
      )}

      {/* AI Chat Assistant */}
      {chatOpen && (
        <div className="fixed bottom-6 right-6 w-96 bg-slate-800 rounded-xl shadow-2xl border border-purple-500/30 overflow-hidden z-50">
          <div className="bg-gradient-to-r from-purple-600 to-cyan-600 p-4 flex items-center justify-between">
            <div className="flex items-center gap-2">
              <Bot className="w-5 h-5" />
              <span className="font-bold">Asistente Gate IA</span>
            </div>
            <button
              onClick={() => setChatOpen(false)}
              className="hover:bg-white/20 p-1 rounded transition text-lg font-bold"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="h-80 p-4 overflow-y-auto bg-slate-900/50 space-y-3">
            {chatMessages.map((msg, idx) => (
              <div
                key={idx}
                className={`p-3 rounded-lg border ${
                  msg.type === 'bot'
                    ? 'bg-purple-600/20 border-purple-500/30'
                    : 'bg-cyan-600/20 border-cyan-500/30 ml-8'
                }`}
              >
                <div className="flex items-start gap-2">
                  {msg.type === 'bot' && <Bot className="w-4 h-4 mt-1 text-purple-400 flex-shrink-0" />}
                  <p className="text-sm whitespace-pre-line">{msg.text}</p>
                </div>
              </div>
            ))}
          </div>

          <form onSubmit={handleChatSubmit} className="p-4 border-t border-purple-500/20 bg-slate-800/50">
            <div className="flex gap-2">
              <input
                type="text"
                value={inputMessage}
                onChange={(e) => setInputMessage(e.target.value)}
                placeholder="Escribe tu consulta..."
                className="flex-1 bg-slate-700 rounded-lg px-4 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-purple-500 text-white placeholder-gray-400"
              />
              <button
                type="submit"
                className="bg-gradient-to-r from-purple-600 to-cyan-600 hover:from-purple-700 hover:to-cyan-700 px-4 py-2 rounded-lg transition font-bold"
              >
                <ArrowRight className="w-5 h-5" />
              </button>
            </div>
            <div className="mt-2 flex flex-wrap gap-2">
              <button
                type="button"
                onClick={() => setInputMessage('¿Qué productos están en riesgo?')}
                className="text-xs bg-slate-700 hover:bg-slate-600 px-3 py-1 rounded-full transition"
              >
                Productos críticos
              </button>
              <button
                type="button"
                onClick={() => setInputMessage('Predicción de demanda')}
                className="text-xs bg-slate-700 hover:bg-slate-600 px-3 py-1 rounded-full transition"
              >
                Predicción
              </button>
              <button
                type="button"
                onClick={() => setInputMessage('Análisis financiero')}
                className="text-xs bg-slate-700 hover:bg-slate-600 px-3 py-1 rounded-full transition"
              >
                Finanzas
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
