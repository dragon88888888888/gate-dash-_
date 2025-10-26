import axios from 'axios';

// API base URL
const API_BASE_URL = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

const api = axios.create({
  baseURL: API_BASE_URL,
  headers: {
    'Content-Type': 'application/json',
  },
});

// Types
export type HorizonType = 'day' | 'week' | 'month' | '3months';
export type TargetType = 'flights' | 'passengers';
export type FlightType = 'Business' | 'Economy';

export interface PredictionRequest {
  plant_id: number;
  target: TargetType;
  horizon: HorizonType;
}

export interface PredictionResponse {
  plant_id: number;
  target: string;
  horizon: string;
  predictions: number[];
  dates: string[];
  metrics: {
    test_mape: number;
    test_r2: number;
    test_mae: number;
  };
}

export interface FoodConsumptionRequest {
  passengers: number;
  flight_type: FlightType;
  service_type: string;
  product_ids: string[];
}

export interface FoodConsumptionResponse {
  products: string[];
  predicted_consumption: number[];
  recommendation: string;
}

export interface TextQueryRequest {
  query: string;
}

export interface QueryResponse {
  answer: string;
  audio_response_url?: string;
}

// API functions
export const predictTimeSeries = async (request: PredictionRequest): Promise<PredictionResponse> => {
  const response = await api.post('/api/predict', request);
  return response.data;
};

export const predictFoodConsumption = async (request: FoodConsumptionRequest): Promise<FoodConsumptionResponse> => {
  const response = await api.post('/api/food-consumption', request);
  return response.data;
};

export const queryText = async (query: string): Promise<QueryResponse> => {
  const response = await api.post('/api/query/text', { query });
  return response.data;
};

export const queryAudio = async (audioFile: File): Promise<QueryResponse> => {
  const formData = new FormData();
  formData.append('audio_file', audioFile);

  const response = await api.post('/api/query/audio', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

export const exportPDF = async (data: {
  plant_id: number;
  target: string;
  predictions: number[];
  dates: string[];
}): Promise<Blob> => {
  const response = await api.post('/api/export/pdf', data, {
    responseType: 'blob',
  });
  return response.data;
};

export const getModelsStatus = async () => {
  const response = await api.get('/api/models/status');
  return response.data;
};

// ============================================
// Inventory Management - OCR & Barcode Scanning
// ============================================

export interface OCRResponse {
  success: boolean;
  expiry_date?: string;
  confidence?: number;
  original_text?: string;
  message: string;
}

export interface BarcodeResponse {
  success: boolean;
  barcode_data?: string;
  barcode_type?: string;
  message: string;
}

export interface ProductScanResponse {
  product_id: string;
  product_name?: string;
  expiry_date?: string;
  barcode?: string;
  days_remaining?: number;
  risk_category?: string;
  scan_timestamp: string;
}

/**
 * Scan product image to detect expiry date using OCR
 */
export const scanExpiryDate = async (imageFile: File): Promise<OCRResponse> => {
  const formData = new FormData();
  formData.append('image', imageFile);

  const response = await api.post('/api/inventory/scan/ocr', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

/**
 * Scan barcode from product image
 */
export const scanBarcode = async (imageFile: File): Promise<BarcodeResponse> => {
  const formData = new FormData();
  formData.append('image', imageFile);

  const response = await api.post('/api/inventory/scan/barcode', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

/**
 * Full product scan - detects both expiry date and barcode
 */
export const scanFullProduct = async (
  imageFile: File,
  scanType: 'ocr' | 'barcode' | 'both' = 'both'
): Promise<ProductScanResponse> => {
  const formData = new FormData();
  formData.append('image', imageFile);
  formData.append('scan_type', scanType);

  const response = await api.post('/api/inventory/scan/full-product', formData, {
    headers: {
      'Content-Type': 'multipart/form-data',
    },
  });
  return response.data;
};

/**
 * Check if scanning modules are available on the backend
 */
export const getScanStatus = async () => {
  const response = await api.get('/api/inventory/scan/status');
  return response.data;
};

// ============================================
// Productivity Analysis - LangGraph Agent
// ============================================

export interface ProductivityAnalysisResponse {
  analysis: string;
  statistics: {
    mean_time?: number;
    median_time?: number;
    std_time?: number;
    min_time?: number;
    max_time?: number;
    total_drawers?: number;
  };
  chart_data?: {
    charts: Array<{
      chart_title: string;
      x_label: string;
      y_label: string;
      categories: string[];
      values: number[];
    }>;
  };
  status: string;
}

export interface ProductivityChatResponse {
  answer: string;
}

/**
 * Run productivity analysis using LangGraph agent
 */
export const analyzeProductivity = async (
  includeCharts: boolean = true
): Promise<ProductivityAnalysisResponse> => {
  const response = await api.post('/api/productivity/analyze', {
    num_drawers: 10,
    include_charts: includeCharts
  });
  return response.data;
};

/**
 * Chat with productivity agent about the analysis
 */
export const chatProductivity = async (
  question: string
): Promise<ProductivityChatResponse> => {
  const response = await api.post('/api/productivity/chat', {
    question
  });
  return response.data;
};

/**
 * Check if productivity agent is available
 */
export const getProductivityStatus = async () => {
  const response = await api.get('/api/productivity/status');
  return response.data;
};

export default api;
