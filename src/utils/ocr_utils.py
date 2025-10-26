"""
OCR Utilities for Product Expiration Date Detection
Extracts expiry dates and LOT numbers from product images
"""

import cv2
import numpy as np
from PIL import Image
import pytesseract
import re
from datetime import datetime
from typing import Dict, Optional, Tuple
from pathlib import Path


class ExpiryDateScanner:
    """
    Computer Vision + OCR for expiration date detection
    """

    def __init__(self):
        # Common date patterns in product labels
        self.date_patterns = [
            r'EXP[:\s]*(\d{2}[-/]\d{2}[-/]\d{4})',  # EXP: 12/31/2025
            r'EXPIRY[:\s]*(\d{2}[-/]\d{2}[-/]\d{4})',
            r'BB[:\s]*(\d{2}[-/]\d{2}[-/]\d{4})',  # Best Before
            r'USE BY[:\s]*(\d{2}[-/]\d{2}[-/]\d{4})',
            r'(\d{2}[-/]\d{2}[-/]\d{4})',  # Generic date
            r'(\d{4}[-/]\d{2}[-/]\d{2})',  # ISO format
        ]

        # LOT number patterns
        self.lot_patterns = [
            r'LOT[:\s#]*([A-Z0-9]{4,})',
            r'BATCH[:\s#]*([A-Z0-9]{4,})',
            r'L#[:\s]*([A-Z0-9]{4,})',
        ]

    def preprocess_image(self, image_path: str) -> np.ndarray:
        """
        Preprocess image for better OCR accuracy

        Args:
            image_path: Path to product image

        Returns:
            Preprocessed image
        """
        # Read image
        img = cv2.imread(image_path)

        if img is None:
            raise ValueError(f"Could not read image: {image_path}")

        # Convert to grayscale
        gray = cv2.cvtColor(img, cv2.COLOR_BGR2GRAY)

        # Denoise
        denoised = cv2.fastNlMeansDenoising(gray, h=10)

        # Increase contrast using CLAHE
        clahe = cv2.createCLAHE(clipLimit=2.0, tileGridSize=(8, 8))
        enhanced = clahe.apply(denoised)

        # Threshold to binary
        _, binary = cv2.threshold(enhanced, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

        return binary

    def extract_text(self, image: np.ndarray) -> str:
        """
        Extract text from preprocessed image using Tesseract OCR

        Args:
            image: Preprocessed image

        Returns:
            Extracted text
        """
        # Configure Tesseract for better accuracy
        custom_config = r'--oem 3 --psm 6'

        # Convert to PIL Image
        pil_image = Image.fromarray(image)

        # Extract text
        text = pytesseract.image_to_string(pil_image, config=custom_config)

        return text.strip()

    def parse_expiry_date(self, text: str) -> Optional[datetime]:
        """
        Parse expiry date from extracted text

        Args:
            text: OCR extracted text

        Returns:
            Parsed datetime or None
        """
        for pattern in self.date_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                date_str = match.group(1)

                # Try different date formats
                date_formats = [
                    '%m/%d/%Y',
                    '%d/%m/%Y',
                    '%m-%d-%Y',
                    '%d-%m-%Y',
                    '%Y/%m/%d',
                    '%Y-%m-%d'
                ]

                for fmt in date_formats:
                    try:
                        return datetime.strptime(date_str, fmt)
                    except ValueError:
                        continue

        return None

    def parse_lot_number(self, text: str) -> Optional[str]:
        """
        Parse LOT number from extracted text

        Args:
            text: OCR extracted text

        Returns:
            LOT number or None
        """
        for pattern in self.lot_patterns:
            match = re.search(pattern, text, re.IGNORECASE)
            if match:
                return match.group(1)

        return None

    def scan_product(self, image_path: str) -> Dict:
        """
        Complete product scanning workflow

        Args:
            image_path: Path to product image

        Returns:
            Dictionary with extracted information
        """
        result = {
            'image_path': image_path,
            'expiry_date': None,
            'lot_number': None,
            'raw_text': None,
            'confidence': 'low',
            'status': 'failed'
        }

        try:
            # Preprocess
            processed_img = self.preprocess_image(image_path)

            # Extract text
            text = self.extract_text(processed_img)
            result['raw_text'] = text

            # Parse expiry date
            expiry_date = self.parse_expiry_date(text)
            if expiry_date:
                result['expiry_date'] = expiry_date
                result['confidence'] = 'high'

            # Parse LOT number
            lot_number = self.parse_lot_number(text)
            if lot_number:
                result['lot_number'] = lot_number

            # Determine status
            if expiry_date:
                result['status'] = 'success'
                days_until_expiry = (expiry_date - datetime.now()).days

                if days_until_expiry < 0:
                    result['alert'] = 'EXPIRED'
                elif days_until_expiry <= 30:
                    result['alert'] = 'EXPIRING_SOON'
                else:
                    result['alert'] = 'SAFE'
            else:
                result['status'] = 'date_not_found'

        except Exception as e:
            result['error'] = str(e)
            result['status'] = 'error'

        return result

    def batch_scan(self, image_folder: str) -> list:
        """
        Scan multiple product images in a folder

        Args:
            image_folder: Path to folder with product images

        Returns:
            List of scan results
        """
        folder = Path(image_folder)
        results = []

        # Supported image extensions
        extensions = ['.jpg', '.jpeg', '.png', '.bmp']

        for img_path in folder.iterdir():
            if img_path.suffix.lower() in extensions:
                print(f"[SCAN] Processing {img_path.name}...")
                result = self.scan_product(str(img_path))
                results.append(result)

        return results


def demo_ocr():
    """Demo function to test OCR on sample image"""
    scanner = ExpiryDateScanner()

    # Example usage
    print("OCR Expiration Date Scanner - Ready")
    print("\nUsage:")
    print("  scanner = ExpiryDateScanner()")
    print("  result = scanner.scan_product('path/to/image.jpg')")
    print("  print(result)")


if __name__ == "__main__":
    demo_ocr()
