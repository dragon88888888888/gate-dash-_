# Gate Group Smart Intelligence - Dashboard

Dashboard interactivo Next.js para visualización de predicciones ML y consultas con Gemini AI.

## Features

- **Gráficas de Predicción** - Vuelos y pasajeros (día/semana/mes/3meses)
- **Gemini AI Interface** - Texto y audio con `gemini-2.5-flash-preview-09-2025`
- **Food Consumption Panel** - Reduce desperdicio prediciendo cantidades exactas
- **PDF Export** - Reportes descargables
- **Tailwind CSS** - Diseño moderno y responsive

## Setup

### 1. Instalar dependencias

```bash
npm install
```

### 2. Configurar variables

Crea `.env.local`:
```
NEXT_PUBLIC_API_URL=http://localhost:8000
```

### 3. Iniciar servidor

```bash
npm run dev
```

Dashboard: http://localhost:3000

## Estructura

```
frontend/
├── app/page.tsx              # Dashboard principal
├── components/
│   ├── PredictionChart.tsx   # Gráficas de predicción
│   ├── AIQueryInterface.tsx  # Gemini (texto + audio)
│   └── FoodConsumptionPanel.tsx
├── lib/
│   ├── api.ts               # Cliente API
│   └── utils.ts
└── .env.local
```

## Uso

### Predicciones

1. Selecciona Plant 1/2
2. Elige horizonte (día/semana/mes)
3. Clic "Predecir"
4. Visualiza gráfica + métricas

### Gemini AI

- **Texto:** Escribe pregunta → Enter
- **Audio:** Clic "Audio" → Habla → Detener

### Consumo de Alimentos

1. Ingresa pasajeros, tipo de vuelo
2. IDs de productos
3. Clic "Predecir Consumo"

## Requiere Backend

Backend FastAPI debe estar corriendo en `http://localhost:8000`

Ver: `../backend/README.md`

## Tech Stack

- Next.js 14 + TypeScript
- Tailwind CSS
- Recharts
- Axios
- Lucide Icons

## HackMTY 2025

Gate Group Challenge - Smart Intelligence
