"""
Productivity Estimation Agent - LangGraph Implementation
Predicts drawer assembly time, generates chart data, and allows chat Q&A.
"""

import pandas as pd
import numpy as np
from typing import TypedDict, Literal, Optional, Dict, List
from langgraph.graph import StateGraph, START, END
from langgraph.graph.message import add_messages
from langchain_google_genai import ChatGoogleGenerativeAI
import yaml
from pathlib import Path
from sklearn.ensemble import RandomForestRegressor
import joblib

# NUEVO: Imports para arreglar el warning de Pandas y para Salida Estructurada
from pydantic import ConfigDict, BaseModel, Field
from typing_extensions import Annotated

from dotenv import load_dotenv
load_dotenv()

# ==================== ESTRUCTURAS DE DATOS (PYDANTIC) ====================

## NUEVO: Clases Pydantic para la salida estructurada de gráficas
class BarChart(BaseModel):
    """Define los datos para una gráfica de barras simple."""
    title: str = Field(description="Título descriptivo para la gráfica.")
    x_axis_label: str = Field(description="Etiqueta para el eje X.")
    y_axis_label: str = Field(description="Etiqueta para el eje Y.")
    categories: List[str] = Field(description="Lista de etiquetas para las barras (eje X).")
    values: List[float] = Field(description="Lista de valores numéricos para las barras (eje Y).")

class ChartData(BaseModel):
    """Contenedor para todas las gráficas generadas."""
    charts: List[BarChart] = Field(description="Una lista de objetos de gráficas de barras.")

# ==================== STATE SCHEMA ====================

## MODIFICADO ##
class ProductivityState(TypedDict):
    """Shared state for productivity estimation workflow"""
    
    # Data
    drawers_df: Optional[Annotated[pd.DataFrame, "Pandas DataFrame"]]
    
    # Model
    model: Optional[RandomForestRegressor]
    
    # Predictions
    predictions: Optional[Annotated[pd.DataFrame, "Pandas DataFrame"]]
    statistics: Optional[Dict]
    
    # LLM insights
    llm_analysis: Optional[str]
    
    # NUEVO: Campo para los datos de las gráficas
    chart_json: Optional[ChartData]
    
    # Status
    status: str
    
    # Campo para el historial del chat
    messages: Annotated[list, add_messages]

    # Configuración para permitir tipos de Pandas
    model_config = ConfigDict(arbitrary_types_allowed=True)


# ==================== WORKFLOW NODES ====================

class ProductivityNodes:
    """Node functions for productivity estimation workflow"""

    def __init__(self, config: dict):
        self.llm = ChatGoogleGenerativeAI(
            model=config['gemini']['model'],
            temperature=config['gemini']['temperature']
        )
        self.model_path = "models/productivity_estimator.pkl"
        
        ## NUEVO: LLM con salida estructurada para gráficas
        self.structured_llm = self.llm.with_structured_output(ChartData)

    # --- Nodos del Pipeline de Datos (Sin cambios) ---

    def load_drawers(self, state: ProductivityState) -> Dict:
        """Load drawer composition data"""
        print("\n[LOAD] Loading drawer data...")
        df = pd.read_csv(
            "03_ProductivityEstimation/[HackMTY2025]_ProductivityEstimation_Dataset_v1.csv"
        )
        print(f"[LOAD] Loaded {len(df)} drawers")
        return {"drawers_df": df, "status": "loaded"}

    def prepare_features(self, state: ProductivityState) -> Dict:
        """Engineer features for prediction"""
        print("\n[FEATURES] Engineering features...")
        df = state['drawers_df'].copy()
        df['is_business'] = (df['Flight_Type'] == 'Business').astype(int)
        df['is_economy'] = (df['Flight_Type'] == 'Economy').astype(int)
        category_dummies = pd.get_dummies(df['Drawer_Category'], prefix='category')
        df = pd.concat([df, category_dummies], axis=1)
        df['item_diversity_ratio'] = df['Unique_Item_Types'] / df['Total_Items']
        df['complexity_score'] = (
            df['Total_Items'] * 0.5 +
            df['Unique_Item_Types'] * 2.0 +
            df['item_diversity_ratio'] * 10.0
        )
        print(f"[FEATURES] Created {len(df.columns)} features")
        return {"drawers_df": df, "status": "features_ready"}

    def estimate_time(self, state: ProductivityState) -> Dict:
        """Estimate assembly time using heuristic or trained model"""
        print("\n[ESTIMATE] Calculating assembly times...")
        df = state['drawers_df'].copy()
        model = None
        
        # ... (Lógica de carga de modelo y heurística sin cambios) ...
        if Path(self.model_path).exists():
            try:
                model = joblib.load(self.model_path)
                print(f"[ESTIMATE] Loaded model from {self.model_path}")
            except: pass

        if model is None:
            print("[ESTIMATE] Using heuristic-based estimation")
            base_time = 2.0
            time_per_item = 0.3
            complexity_multiplier = df['item_diversity_ratio'] * 1.5
            df['assembly_time_minutes'] = (
                base_time +
                (df['Total_Items'] * time_per_item) +
                (df['Unique_Item_Types'] * 0.5) +
                complexity_multiplier
            )
            df.loc[df['is_business'] == 1, 'assembly_time_minutes'] *= 1.2
            np.random.seed(42)
            noise = np.random.normal(0, 0.5, len(df))
            df['assembly_time_minutes'] += noise
            df['assembly_time_minutes'] = df['assembly_time_minutes'].clip(lower=1.0)
        else:
            print("[ESTIMATE] Using trained ML model")
            feature_cols = [col for col in df.columns if col not in [
                'Drawer_ID', 'Flight_Type', 'Drawer_Category', 'Item_List'
            ]]
            X = df[feature_cols]
            df['assembly_time_minutes'] = model.predict(X)

        stats = {
            'mean_time': df['assembly_time_minutes'].mean(),
            'median_time': df['assembly_time_minutes'].median(),
            'min_time': df['assembly_time_minutes'].min(),
            'max_time': df['assembly_time_minutes'].max(),
            'std_time': df['assembly_time_minutes'].std(),
            'total_time_hours': df['assembly_time_minutes'].sum() / 60
        }
        print(f"[ESTIMATE] Average assembly time: {stats['mean_time']:.2f} minutes")
        print(f"[ESTIMATE] Total time for all drawers: {stats['total_time_hours']:.2f} hours")
        
        return {
            "predictions": df,
            "statistics": stats,
            "model": model,
            "status": "estimated"
        }

    # --- Nodos de Análisis (Corren en paralelo) ---

    def analyze_productivity(self, state: ProductivityState) -> Dict:
        """Get Gemini LLM insights on productivity"""
        print("\n[LLM_ANALYZE] Analyzing productivity patterns...")
        df = state['predictions']
        stats = state['statistics']
        
        slowest = df.nlargest(5, 'assembly_time_minutes')[
            ['Drawer_ID', 'Flight_Type', 'Drawer_Category', 'Total_Items',
             'Unique_Item_Types', 'assembly_time_minutes']
        ]
        fastest = df.nsmallest(5, 'assembly_time_minutes')[
            ['Drawer_ID', 'Flight_Type', 'Drawer_Category', 'Total_Items',
             'Unique_Item_Types', 'assembly_time_minutes']
        ]
        category_avg = df.groupby('Drawer_Category')['assembly_time_minutes'].mean().sort_values(ascending=False)
        
        ## ================== PROMPT MODIFICADO ==================
        prompt = f"""
        Eres un Director de Optimización de Operaciones en Gate Group. Tu trabajo es reportar los hallazgos clave de productividad.
        
        DATOS DE CONTEXTO:
        Estadísticas Generales: {stats}
        Cajones Más Lentos: {slowest.to_string()}
        Cajones Más Rápidos: {fastest.to_string()}
        Tiempo Promedio por Categoría: {category_avg.to_string()}

        INSTRUCCIONES DE REPORTE:
        1. Identifica el patrón principal (qué impacta más el tiempo).
        2. Identifica los cuellos de botella claros.
        3. Comenta sobre la variabilidad de los tiempos.
        4. Recomienda mejoras de productividad específicas.
        5. Recomienda niveles de personal (basado en 'total_time_hours').

        FORMATO DE SALIDA (MUY IMPORTANTE):
        - Escribe el reporte directamente.
        - NO uses frases introductorias como "Aquí tienes un análisis...", "Basado en los datos..." o "Para Gate Group...".
        - Empieza la respuesta directamente con el primer hallazgo.
        - Usa títulos descriptivos para cada punto (ej. "Patrón Principal:", "Cuellos de Botella:", "Recomendación de Personal:").
        - El reporte debe estar en español.
        """
        ## ================== FIN DEL PROMPT MODIFICADO ==================

        response = self.llm.invoke(prompt)
        analysis = response.content
        print(f"\n{'='*80}\n[PRODUCTIVITY ANALYSIS]\n{'='*80}")
        print(analysis)
        print(f"{'='*80}\n")
        
        return {
            "llm_analysis": analysis,
            "status": "analysis_complete",
            "messages": []  # Inicializa el historial de chat
        }

    ## NUEVO NODO DE GRÁFICAS ##
    def generate_charts(self, state: ProductivityState) -> Dict:
        """Generate JSON data for charts using structured output."""
        print("\n[LLM_CHARTS] Generating chart data...")
        stats = state['statistics']
        df = state['predictions']
        
        # Preparamos los datos para el prompt
        category_avg = df.groupby('Drawer_Category')['assembly_time_minutes'].mean().round(2)
        flight_type_avg = df.groupby('Flight_Type')['assembly_time_minutes'].mean().round(2)
        
        prompt = f"""
        Basado en los siguientes datos de ensamblaje, genera 2 gráficas de barras en formato JSON.
        
        1. Una gráfica de barras para "Tiempo Promedio por Categoría".
           Datos de Categoría: {category_avg.to_dict()}
           
        2. Una gráfica de barras para "Tiempo Promedio por Tipo de Vuelo".
           Datos de Tipo de Vuelo: {flight_type_avg.to_dict()}
        """
        
        try:
            # Usamos el LLM con salida estructurada
            chart_data = self.structured_llm.invoke(prompt)
            print("[LLM_CHARTS] JSON de gráficas generado exitosamente.")
            return {"chart_json": chart_data}
        except Exception as e:
            print(f"[LLM_CHARTS] Error al generar JSON: {e}")
            return {"chart_json": None}

    ## NODO DE CHAT CORREGIDO ##
    def respond_to_chat(self, state: ProductivityState) -> Dict:
        """Responder a una pregunta del usuario usando el análisis como contexto"""
        print("\n[CHAT] Respondiendo a la pregunta del usuario...")
        
        # Obtenemos TODO el contexto
        contexto = f"""
        Contexto del Análisis de Productividad (Resumen):
        {state['llm_analysis']}
        
        Estadísticas Clave:
        {state['statistics']}
        
        Datos de Predicción (Muestra):
        {state['predictions'].sample(5).to_string()}
        
        Datos de Gráficas (JSON):
        {state.get('chart_json').model_dump_json(indent=2) if state.get('chart_json') else 'No disponible'}
        """
        
        prompt_messages = [
            {
                "role": "system",
                "content": "Eres un asistente experto en análisis de productividad. "
                           "Acabas de presentar el siguiente análisis a un usuario. "
                           "Ahora, responde sus preguntas basándote *únicamente* en este contexto.\n\n"
                           f"[CONTEXTO]\n{contexto}\n[/CONTEXTO]"
            }
        ]
        
        # Añadimos los mensajes del historial (incluyendo la nueva pregunta del usuario)
        for msg in state['messages']:
            role = "user" if msg.type == "human" else "model"
            prompt_messages.append({"role": role, "content": msg.content})

        ## CORRECCIÓN DEL BUG ##
        # La llamada anterior estaba mal (invoke dentro de invoke)
        response = self.llm.invoke(prompt_messages)
        
        return {"messages": [response]}
    
    ## NUEVO NODO DE UNIÓN (JOIN) ##
    def join_node(self, state: ProductivityState) -> Dict:
        """Nodo vacío que sirve como punto de unión después del análisis en paralelo."""
        print("\n[JOIN] Análisis y generación de gráficas completados.")
        return {}


# ==================== GRAPH CONSTRUCTION ====================

## MODIFICADO ##
def build_productivity_graph(nodes: ProductivityNodes) -> StateGraph:
    """
    Build LangGraph workflow with parallel analysis and chat.
    """
    workflow = StateGraph(ProductivityState)

    # Añadir TODOS los nodos
    workflow.add_node("load", nodes.load_drawers)
    workflow.add_node("features", nodes.prepare_features)
    workflow.add_node("estimate", nodes.estimate_time)
    workflow.add_node("analyze", nodes.analyze_productivity)
    workflow.add_node("generate_charts", nodes.generate_charts) # Nuevo
    workflow.add_node("join_analysis", nodes.join_node)       # Nuevo
    workflow.add_node("chat", nodes.respond_to_chat)

    # ROUTER CONDICIONAL: Decide qué hacer al inicio
    def route_start(state: ProductivityState):
        if state.get("llm_analysis") is None:
            print("[ROUTER] Análisis no encontrado. Ejecutando pipeline completo...")
            return "load"
        else:
            print("[ROUTER] Análisis encontrado. Pasando al chat...")
            return "chat"

    workflow.add_conditional_edges(
        START,
        route_start,
        {"load": "load", "chat": "chat"}
    )

    # --- Rama 1: Pipeline de Análisis ---
    workflow.add_edge("load", "features")
    workflow.add_edge("features", "estimate")
    
    # ¡NUEVA BIFURCACIÓN EN PARALELO!
    # Después de 'estimate', corremos 'analyze' Y 'generate_charts'
    workflow.add_edge("estimate", "analyze")
    workflow.add_edge("estimate", "generate_charts")

    # ¡NUEVA UNIÓN (JOIN)!
    # Esperamos a que AMBOS, 'analyze' y 'generate_charts', terminen
    # y luego vamos al nodo 'join_analysis'.
    workflow.add_edge(["analyze", "generate_charts"], "join_analysis")
    
    # El pipeline termina después de unirse
    workflow.add_edge("join_analysis", END)

    # --- Rama 2: Chat ---
    workflow.add_edge("chat", END)

    return workflow.compile()


# ==================== PUNTO DE ENTRADA PARA LANGGRAPH DEV ====================

print("Cargando configuración y construyendo grafo...")

try:
    with open("config/config.yaml", 'r') as f:
        config = yaml.safe_load(f)
except FileNotFoundError:
    print("ADVERTENCIA: 'config/config.yaml' no encontrado. Usando config por defecto.")
    config = {
        'gemini': {'model': 'gemini-1.5-flash', 'temperature': 0.3}
    }

nodes_instance = ProductivityNodes(config)

# Asegúrate de que la variable se llame 'app' para langgraph dev
graph = build_productivity_graph(nodes_instance)

print("Grafo 'app' construido y listo para 'langgraph dev'.")