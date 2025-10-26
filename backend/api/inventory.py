"""
Inventory Management API - OCR & Barcode Scanning
Integrates functionality from Gate_group modules
"""

from fastapi import APIRouter, UploadFile, File, HTTPException
from pydantic import BaseModel
from typing import Optional, List, Dict
import os
import sys
from datetime import datetime
from pathlib import Path

router = APIRouter()

# Add Gate_group modules to path
GATE_GROUP_PATH = Path(__file__).parent.parent.parent / "Gate_group"
sys.path.insert(0, str(GATE_GROUP_PATH))

# Import Gate_group modules
try:
    from modules.ocr_module import ExpiryDateOCR
    from modules.barcode_reader import BarcodeReader
    OCR_AVAILABLE = True
except ImportError as e:
    print(f"⚠️ Warning: Gate_group modules not available: {e}")
    OCR_AVAILABLE = False

# Initialize modules (lazy loading)
_ocr_instance = None
_barcode_reader_instance = None

def get_ocr():
    """Lazy initialization of OCR module"""
    global _ocr_instance
    if _ocr_instance is None and OCR_AVAILABLE:
        _ocr_instance = ExpiryDateOCR()
    return _ocr_instance

def get_barcode_reader():
    """Lazy initialization of barcode reader"""
    global _barcode_reader_instance
    if _barcode_reader_instance is None and OCR_AVAILABLE:
        _barcode_reader_instance = BarcodeReader()
    return _barcode_reader_instance

# Request/Response Models
class OCRResponse(BaseModel):
    success: bool
    expiry_date: Optional[str] = None
    confidence: Optional[float] = None
    original_text: Optional[str] = None
    message: str

class BarcodeResponse(BaseModel):
    success: bool
    barcode_data: Optional[str] = None
    barcode_type: Optional[str] = None
    message: str

class ProductScanResponse(BaseModel):
    product_id: str
    product_name: Optional[str] = None
    expiry_date: Optional[str] = None
    barcode: Optional[str] = None
    days_remaining: Optional[int] = None
    risk_category: Optional[str] = None
    scan_timestamp: str

@router.post("/scan/ocr", response_model=OCRResponse)
async def scan_expiry_date(image: UploadFile = File(...)):
    """
    Scan product image to detect expiry date using OCR

    This endpoint uses EasyOCR to detect expiry dates from product labels.
    Supports multiple date formats: DD/MM/YYYY, DD-MM-YYYY, YYYY-MM-DD, etc.
    """
    if not OCR_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="OCR module not available. Install dependencies: easyocr, opencv-python"
        )

    try:
        # Save uploaded file temporarily
        temp_dir = Path("backend/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_path = temp_dir / f"ocr_{timestamp}_{image.filename}"

        with open(temp_path, "wb") as f:
            content = await image.read()
            f.write(content)

        # Run OCR detection
        ocr = get_ocr()
        result = ocr.detect_expiry_date(str(temp_path))

        # Clean up temp file
        if temp_path.exists():
            temp_path.unlink()

        # Return structured response
        return OCRResponse(
            success=result['success'],
            expiry_date=result.get('expiry_date'),
            confidence=result.get('confidence'),
            original_text=result.get('original_text'),
            message=result['message']
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"OCR processing error: {str(e)}")

@router.post("/scan/barcode", response_model=BarcodeResponse)
async def scan_barcode(image: UploadFile = File(...)):
    """
    Scan barcode from product image

    Supports: EAN13, EAN8, UPCA, UPCE, CODE39, CODE128, ITF, QRCODE
    """
    if not OCR_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Barcode scanner not available. Install dependencies: pyzbar, opencv-python"
        )

    try:
        # Save uploaded file temporarily
        temp_dir = Path("backend/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_path = temp_dir / f"barcode_{timestamp}_{image.filename}"

        with open(temp_path, "wb") as f:
            content = await image.read()
            f.write(content)

        # Read barcode
        barcode_reader = get_barcode_reader()
        result = barcode_reader.read_barcode_with_retry(str(temp_path))

        # Clean up temp file
        if temp_path.exists():
            temp_path.unlink()

        if result:
            return BarcodeResponse(
                success=True,
                barcode_data=result['data'],
                barcode_type=result['type'],
                message=f"Barcode detected: {result['data']}"
            )
        else:
            return BarcodeResponse(
                success=False,
                message="No barcode detected in image"
            )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Barcode scanning error: {str(e)}")

@router.post("/scan/full-product", response_model=ProductScanResponse)
async def scan_full_product(
    image: UploadFile = File(...),
    scan_type: str = "both"  # "ocr", "barcode", or "both"
):
    """
    Full product scan - detects both expiry date (OCR) and barcode

    Args:
        image: Product image file
        scan_type: "ocr" for expiry only, "barcode" for barcode only, "both" for complete scan
    """
    if not OCR_AVAILABLE:
        raise HTTPException(
            status_code=503,
            detail="Scanning modules not available"
        )

    try:
        # Save uploaded file temporarily
        temp_dir = Path("backend/temp")
        temp_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        temp_path = temp_dir / f"full_scan_{timestamp}_{image.filename}"

        with open(temp_path, "wb") as f:
            content = await image.read()
            f.write(content)

        expiry_date = None
        barcode_data = None

        # Scan expiry date
        if scan_type in ["ocr", "both"]:
            ocr = get_ocr()
            ocr_result = ocr.detect_expiry_date(str(temp_path))
            if ocr_result['success']:
                expiry_date = ocr_result['expiry_date']

        # Scan barcode
        if scan_type in ["barcode", "both"]:
            barcode_reader = get_barcode_reader()
            barcode_result = barcode_reader.read_barcode_with_retry(str(temp_path))
            if barcode_result:
                barcode_data = barcode_result['data']

        # Calculate days remaining if expiry date found
        days_remaining = None
        risk_category = None
        if expiry_date:
            try:
                expiry_dt = datetime.strptime(expiry_date, "%Y-%m-%d")
                days_remaining = (expiry_dt - datetime.now()).days

                # Categorize risk
                if days_remaining < 0:
                    risk_category = "NEGRO"  # Expired
                elif days_remaining < 3:
                    risk_category = "ROJO"  # Critical
                elif days_remaining <= 7:
                    risk_category = "AMARILLO"  # Warning
                else:
                    risk_category = "VERDE"  # Good
            except:
                pass

        # Clean up temp file
        if temp_path.exists():
            temp_path.unlink()

        # Generate product ID
        product_id = f"SCAN-{timestamp}"

        return ProductScanResponse(
            product_id=product_id,
            expiry_date=expiry_date,
            barcode=barcode_data,
            days_remaining=days_remaining,
            risk_category=risk_category,
            scan_timestamp=datetime.now().isoformat()
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Full scan error: {str(e)}")

@router.get("/scan/status")
async def get_scan_status():
    """Check if scanning modules are available"""
    return {
        "ocr_available": OCR_AVAILABLE,
        "barcode_available": OCR_AVAILABLE,
        "modules_loaded": _ocr_instance is not None or _barcode_reader_instance is not None,
        "gate_group_path": str(GATE_GROUP_PATH),
        "temp_dir": str(Path("backend/temp"))
    }
