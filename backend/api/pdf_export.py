"""
PDF Export
Generate PDF reports of predictions
"""

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse
from reportlab.lib.pagesizes import letter, A4
from reportlab.lib import colors
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from datetime import datetime
from pathlib import Path
import matplotlib.pyplot as plt
import matplotlib
matplotlib.use('Agg')

from .main import PDFExportRequest

router = APIRouter()


def create_prediction_chart(predictions, dates, target, output_path):
    """Create a matplotlib chart for the PDF"""
    plt.figure(figsize=(10, 5))
    plt.plot(dates, predictions, marker='o', linewidth=2, markersize=6)
    plt.title(f"{target.capitalize()} Predictions", fontsize=14, fontweight='bold')
    plt.xlabel("Date")
    plt.ylabel(target.capitalize())
    plt.xticks(rotation=45)
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()


@router.post("/export/pdf")
async def export_predictions_pdf(request: PDFExportRequest):
    """
    Generate PDF report of predictions

    Args:
        plant_id: Plant number
        target: 'flights' or 'passengers'
        predictions: List of predicted values
        dates: List of corresponding dates
        include_metrics: Include model performance metrics

    Returns:
        PDF file download
    """
    try:
        # Create output directory
        output_dir = Path("backend/exports")
        output_dir.mkdir(parents=True, exist_ok=True)

        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        pdf_filename = f"prediction_plant{request.plant_id}_{request.target}_{timestamp}.pdf"
        pdf_path = output_dir / pdf_filename

        # Create PDF
        doc = SimpleDocTemplate(
            str(pdf_path),
            pagesize=letter,
            rightMargin=72,
            leftMargin=72,
            topMargin=72,
            bottomMargin=18
        )

        # Container for PDF elements
        elements = []

        # Styles
        styles = getSampleStyleSheet()
        title_style = ParagraphStyle(
            'CustomTitle',
            parent=styles['Heading1'],
            fontSize=24,
            textColor=colors.HexColor('#1E40AF'),
            spaceAfter=30,
            alignment=TA_CENTER
        )

        subtitle_style = ParagraphStyle(
            'CustomSubtitle',
            parent=styles['Heading2'],
            fontSize=14,
            textColor=colors.HexColor('#64748B'),
            spaceAfter=12,
            alignment=TA_CENTER
        )

        # Title
        title = Paragraph("Gate Group - Smart Intelligence", title_style)
        elements.append(title)

        subtitle = Paragraph(
            f"Prediction Report: Plant {request.plant_id} - {request.target.capitalize()}",
            subtitle_style
        )
        elements.append(subtitle)

        elements.append(Spacer(1, 0.3*inch))

        # Generate timestamp
        report_date = Paragraph(
            f"<b>Generated:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
            styles['Normal']
        )
        elements.append(report_date)
        elements.append(Spacer(1, 0.3*inch))

        # Create chart
        chart_path = output_dir / f"chart_{timestamp}.png"
        create_prediction_chart(request.predictions, request.dates, request.target, chart_path)

        # Add chart to PDF
        img = Image(str(chart_path), width=6*inch, height=3*inch)
        elements.append(img)
        elements.append(Spacer(1, 0.3*inch))

        # Predictions table
        table_title = Paragraph("<b>Prediction Details</b>", styles['Heading2'])
        elements.append(table_title)
        elements.append(Spacer(1, 0.1*inch))

        # Prepare table data
        table_data = [["Date", f"Predicted {request.target.capitalize()}"]]
        for date, pred in zip(request.dates, request.predictions):
            table_data.append([date, f"{pred:.2f}"])

        # Create table
        pred_table = Table(table_data, colWidths=[3*inch, 3*inch])
        pred_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E40AF')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))

        elements.append(pred_table)
        elements.append(Spacer(1, 0.3*inch))

        # Summary statistics
        stats_title = Paragraph("<b>Summary Statistics</b>", styles['Heading2'])
        elements.append(stats_title)
        elements.append(Spacer(1, 0.1*inch))

        avg_pred = sum(request.predictions) / len(request.predictions)
        min_pred = min(request.predictions)
        max_pred = max(request.predictions)

        stats_data = [
            ["Metric", "Value"],
            ["Average", f"{avg_pred:.2f}"],
            ["Minimum", f"{min_pred:.2f}"],
            ["Maximum", f"{max_pred:.2f}"],
            ["Total Predictions", str(len(request.predictions))]
        ]

        stats_table = Table(stats_data, colWidths=[3*inch, 3*inch])
        stats_table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.HexColor('#1E40AF')),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 12),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))

        elements.append(stats_table)

        # Footer
        elements.append(Spacer(1, 0.5*inch))
        footer = Paragraph(
            "HackMTY 2025 - Gate Group Challenge | Powered by AI & Machine Learning",
            ParagraphStyle('Footer', parent=styles['Normal'], fontSize=9, textColor=colors.grey, alignment=TA_CENTER)
        )
        elements.append(footer)

        # Build PDF
        doc.build(elements)

        # Clean up chart image
        chart_path.unlink()

        # Return PDF file
        return FileResponse(
            path=str(pdf_path),
            media_type='application/pdf',
            filename=pdf_filename
        )

    except Exception as e:
        raise HTTPException(status_code=500, detail=f"PDF export error: {str(e)}")
