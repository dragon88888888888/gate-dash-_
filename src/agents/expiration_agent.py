"""
Expiration Date Management Agent - LangGraph Implementation
Manages product expiry dates, alerts, and LOT tracking
"""

import pandas as pd
import numpy as np
from typing import TypedDict, Literal, Optional, Dict, List
from langgraph.graph import StateGraph, START, END
from langchain_google_genai import ChatGoogleGenerativeAI
from datetime import datetime, timedelta
import yaml
from pathlib import Path
from ..utils.ocr_utils import ExpiryDateScanner


# ==================== STATE SCHEMA ====================

class ExpirationState(TypedDict):
    """Shared state for expiration management workflow"""
    # Input
    alert_days_threshold: int  # Alert if product expires in X days
    scan_images: bool  # Whether to use OCR on product images

    # Data
    products_df: Optional[pd.DataFrame]
    ocr_results: Optional[List[Dict]]  # OCR scan results

    # Analysis results
    expiring_soon: Optional[pd.DataFrame]
    expired: Optional[pd.DataFrame]
    safe: Optional[pd.DataFrame]
    lot_summary: Optional[Dict]

    # LLM insights
    llm_recommendations: Optional[str]

    # Status
    status: str


# ==================== WORKFLOW NODES ====================

class ExpirationNodes:
    """Node functions for expiration management workflow"""

    def __init__(self, config: dict):
        self.llm = ChatGoogleGenerativeAI(
            model=config['gemini']['model'],
            temperature=config['gemini']['temperature']
        )
        self.ocr_scanner = ExpiryDateScanner()

    def load_products(self, state: ExpirationState) -> Dict:
        """Load expiration date data from Excel or OCR"""
        print("\n[LOAD] Loading product expiration data...")

        # Load from CSV
        df = pd.read_csv(
            "01_ExpirationDateManagement/[HackMTY2025]_ExpirationDateManagement_Dataset_v1.csv"
        )

        # Parse dates
        df['Expiry_Date'] = pd.to_datetime(df['Expiry_Date'])

        print(f"[LOAD] Loaded {len(df)} products from Excel")

        result = {
            "products_df": df,
            "status": "loaded"
        }

        # If OCR scanning requested
        if state.get('scan_images', False):
            print("\n[OCR] Scanning product images...")
            image_folder = "01_ExpirationDateManagement/product_images"

            if Path(image_folder).exists():
                ocr_results = self.ocr_scanner.batch_scan(image_folder)
                print(f"[OCR] Scanned {len(ocr_results)} images")

                # Add OCR results to state
                result['ocr_results'] = ocr_results

                # Convert OCR results to DataFrame and merge
                ocr_df = pd.DataFrame([
                    {
                        'Product_Name': f"Scanned_{i}",
                        'Expiry_Date': r['expiry_date'],
                        'LOT_Number': r.get('lot_number', 'UNKNOWN'),
                        'Source': 'OCR'
                    }
                    for i, r in enumerate(ocr_results)
                    if r['status'] == 'success'
                ])

                if not ocr_df.empty:
                    df = pd.concat([df, ocr_df], ignore_index=True)
                    result['products_df'] = df
                    print(f"[OCR] Added {len(ocr_df)} products from images")
            else:
                print(f"[OCR] Image folder not found: {image_folder}")
                result['ocr_results'] = []

        return result

    def analyze_expiration(self, state: ExpirationState) -> Dict:
        """Analyze expiration status"""
        print("\n[ANALYZE] Analyzing expiration status...")

        df = state['products_df'].copy()
        today = pd.Timestamp.now()
        threshold_date = today + timedelta(days=state['alert_days_threshold'])

        # Categorize products
        df['days_until_expiry'] = (df['Expiry_Date'] - today).dt.days

        expired = df[df['days_until_expiry'] < 0].copy()
        expiring_soon = df[
            (df['days_until_expiry'] >= 0) &
            (df['days_until_expiry'] <= state['alert_days_threshold'])
        ].copy()
        safe = df[df['days_until_expiry'] > state['alert_days_threshold']].copy()

        print(f"[ANALYZE] Expired: {len(expired)}")
        print(f"[ANALYZE] Expiring soon ({state['alert_days_threshold']} days): {len(expiring_soon)}")
        print(f"[ANALYZE] Safe: {len(safe)}")

        return {
            "expired": expired,
            "expiring_soon": expiring_soon,
            "safe": safe,
            "status": "analyzed"
        }

    def track_lots(self, state: ExpirationState) -> Dict:
        """Track LOT numbers and summarize"""
        print("\n[LOT TRACKING] Analyzing LOT numbers...")

        df = state['products_df'].copy()

        lot_summary = {
            'total_lots': df['LOT_Number'].nunique(),
            'lots_with_expiring_products': state['expiring_soon']['LOT_Number'].nunique(),
            'lots_with_expired_products': state['expired']['LOT_Number'].nunique(),
            'products_per_lot': df.groupby('LOT_Number').size().to_dict(),
            'expiry_dates_per_lot': df.groupby('LOT_Number')['Expiry_Date'].apply(list).to_dict()
        }

        print(f"[LOT TRACKING] Total LOTs: {lot_summary['total_lots']}")
        print(f"[LOT TRACKING] LOTs with expiring products: {lot_summary['lots_with_expiring_products']}")

        return {
            "lot_summary": lot_summary,
            "status": "lot_tracked"
        }

    def generate_recommendations(self, state: ExpirationState) -> Dict:
        """Get Gemini LLM recommendations"""
        print("\n[LLM] Generating recommendations...")

        prompt = f"""You are an inventory management expert for Gate Group airline catering.

EXPIRATION STATUS SUMMARY:
- Total products: {len(state['products_df'])}
- EXPIRED products: {len(state['expired'])}
- Expiring in {state['alert_days_threshold']} days: {len(state['expiring_soon'])}
- Safe products: {len(state['safe'])}

CRITICAL ITEMS EXPIRING SOON:
{state['expiring_soon'][['Product_Name', 'LOT_Number', 'days_until_expiry', 'Quantity']].head(10).to_string() if len(state['expiring_soon']) > 0 else 'None'}

EXPIRED ITEMS:
{state['expired'][['Product_Name', 'LOT_Number', 'days_until_expiry', 'Quantity']].head(5).to_string() if len(state['expired']) > 0 else 'None'}

LOT TRACKING:
- Total LOTs: {state['lot_summary']['total_lots']}
- LOTs with expiring products: {state['lot_summary']['lots_with_expiring_products']}

TASKS:
1. Prioritize which products need immediate attention
2. Recommend disposal actions for expired items
3. Suggest inventory rotation strategies
4. Identify patterns (e.g., which product types expire most frequently)
5. Provide actionable next steps for the team

Provide concise, actionable recommendations (5-7 bullet points)."""

        response = self.llm.invoke(prompt)
        recommendations = response.content

        print(f"\n{'='*80}\n[RECOMMENDATIONS]\n{'='*80}")
        print(recommendations)
        print(f"{'='*80}\n")

        return {
            "llm_recommendations": recommendations,
            "status": "recommendations_generated"
        }


# ==================== AGENT CLASS ====================

class ExpirationDateAgent:
    """LangGraph agent for expiration date management"""

    def __init__(self, config_path: str = "config/config.yaml"):
        with open(config_path, 'r') as f:
            self.config = yaml.safe_load(f)

        self.nodes = ExpirationNodes(self.config)
        self.graph = build_expiration_graph(self.nodes)

    def run(self, alert_days_threshold: int = 30, scan_images: bool = False) -> ExpirationState:
        """
        Execute expiration management workflow

        Args:
            alert_days_threshold: Alert if product expires within X days
            scan_images: Use OCR to scan product images (requires images in folder)

        Returns:
            Final state with analysis and recommendations
        """

        print(f"\n{'='*80}")
        print(f"[EXPIRATION AGENT] Starting analysis")
        print(f"[CONFIG] Alert threshold: {alert_days_threshold} days")
        print(f"[CONFIG] OCR scanning: {'Enabled' if scan_images else 'Disabled'}")
        print(f"{'='*80}")

        initial_state = ExpirationState(
            alert_days_threshold=alert_days_threshold,
            scan_images=scan_images,
            products_df=None,
            ocr_results=None,
            expiring_soon=None,
            expired=None,
            safe=None,
            lot_summary=None,
            llm_recommendations=None,
            status="initialized"
        )

        final_state = self.graph.invoke(initial_state)

        print(f"\n{'='*80}")
        print(f"[EXPIRATION AGENT] Analysis complete")
        print(f"[STATUS] {final_state['status']}")
        print(f"{'='*80}\n")

        return final_state

    def get_critical_alerts(self, result: ExpirationState) -> pd.DataFrame:
        """Extract critical alerts for immediate action"""
        return pd.concat([
            result['expired'].assign(priority='CRITICAL - EXPIRED'),
            result['expiring_soon'].assign(priority='HIGH - EXPIRING SOON')
        ]).sort_values('days_until_expiry')


# ==================== GRAPH CONSTRUCTION ====================

def build_expiration_graph(nodes: ExpirationNodes) -> StateGraph:
    """
    Build LangGraph workflow for expiration management

    Flow:
    START -> load_products -> analyze -> track_lots -> recommendations -> END
    """

    workflow = StateGraph(ExpirationState)

    # Add nodes
    workflow.add_node("load_products", nodes.load_products)
    workflow.add_node("analyze", nodes.analyze_expiration)
    workflow.add_node("track_lots", nodes.track_lots)
    workflow.add_node("recommendations", nodes.generate_recommendations)

    # Add edges (linear workflow)
    workflow.add_edge(START, "load_products")
    workflow.add_edge("load_products", "analyze")
    workflow.add_edge("analyze", "track_lots")
    workflow.add_edge("track_lots", "recommendations")
    workflow.add_edge("recommendations", END)

    return workflow.compile()
