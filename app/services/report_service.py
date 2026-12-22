"""CSV and PDF Report generation service."""
from __future__ import annotations

import csv
import io
from datetime import datetime
from typing import Any

from app.models import (
    Beneficiary,
    Distribution,
    Donation,
    Donor,
    InventoryItem,
    ModelPerformance,
    Prediction,
    Volunteer,
)

REPORT_TYPES = {
    "monthly_donations": "Monthly Donations Report",
    "annual_donations": "Annual Donations Summary",
    "donor_contributions": "Donor Contributions Report",
    "inventory_status": "Inventory Status Report",
    "resource_distribution": "Resource Distribution Report",
    "volunteer_activities": "Volunteer Activities Report",
    "beneficiary_assistance": "Beneficiary Assistance Report (Anonymized)",
    "ai_predictions": "AI Predictions Log",
    "model_performance": "AI Model Performance Report",
}


def build_report_data(report_type: str, date_from: str | None = None, date_to: str | None = None, category: str | None = None) -> tuple[str, list[str], list[list[Any]]]:
    title = REPORT_TYPES.get(report_type, "NGO Intelligence Report")

    if report_type == "monthly_donations":
        q = Donation.query
        if date_from:
            q = q.filter(Donation.donation_date >= date_from)
        if date_to:
            q = q.filter(Donation.donation_date <= date_to)
        if category:
            q = q.filter_by(category=category)
        rows = q.order_by(Donation.donation_date.desc()).all()
        headers = ["Receipt", "Date", "Donor", "Category", "Amount (INR)", "Method", "Status", "Anomaly Flag"]
        data = [[d.receipt_number, d.donation_date.isoformat(), d.donor.full_name if d.donor else "", d.category, f"{float(d.amount):.2f}", d.payment_method, d.status, "Review" if d.is_anomaly else "Normal"] for d in rows]
        return title, headers, data

    if report_type == "annual_donations":
        q = Donation.query.filter(Donation.status != "Cancelled")
        if category:
            q = q.filter_by(category=category)
        agg: dict[int, dict[str, Any]] = {}
        for d in q.all():
            yr = d.donation_date.year
            agg.setdefault(yr, {"count": 0, "total": 0.0, "donors": set()})
            agg[yr]["count"] += 1
            agg[yr]["total"] += float(d.amount or 0)
            agg[yr]["donors"].add(d.donor_id)
        headers = ["Year", "Transactions", "Unique Donors", "Total Amount (INR)"]
        data = [[yr, v["count"], len(v["donors"]), f"{v['total']:.2f}"] for yr, v in sorted(agg.items())]
        return title, headers, data

    if report_type == "donor_contributions":
        rows = Donor.query.order_by(Donor.total_contributed.desc()).all()
        headers = ["Donor Code", "Name", "Type", "City", "Donations", "Total (INR)", "Segment", "Retention Prob"]
        data = [[d.donor_code, d.full_name, d.donor_type, d.city or "", d.donation_count, f"{float(d.total_contributed):.2f}", d.segment_label, f"{float(d.retention_probability):.2f}" if d.retention_probability is not None else "N/A"] for d in rows]
        return title, headers, data

    if report_type == "inventory_status":
        q = InventoryItem.query
        if category:
            q = q.filter_by(category=category)
        rows = q.order_by(InventoryItem.category, InventoryItem.item_name).all()
        headers = ["Code", "Item", "Category", "Qty", "Unit", "Min Stock", "Expiry", "Status", "Expiry Risk"]
        data = [[i.item_code, i.item_name, i.category, f"{float(i.quantity):.1f}", i.unit, f"{float(i.minimum_stock):.1f}", i.expiry_date.isoformat() if i.expiry_date else "N/A", i.status, i.expiry_risk_level] for i in rows]
        return title, headers, data

    if report_type == "resource_distribution":
        q = Distribution.query
        if date_from:
            q = q.filter(Distribution.distribution_date >= date_from)
        if date_to:
            q = q.filter(Distribution.distribution_date <= date_to)
        if category:
            q = q.filter_by(category=category)
        rows = q.order_by(Distribution.distribution_date.desc()).all()
        headers = ["Code", "Date", "Beneficiary (Anon)", "Item", "Category", "Qty", "Source", "Status"]
        data = [[d.distribution_code, d.distribution_date.isoformat(), d.beneficiary.anonymized_id if d.beneficiary else "", d.inventory_item.item_name if d.inventory_item else "", d.category, f"{float(d.quantity_distributed):.1f} {d.unit}", d.allocation_source, d.status] for d in rows]
        return title, headers, data

    if report_type == "volunteer_activities":
        rows = Volunteer.query.order_by(Volunteer.total_hours.desc()).all()
        headers = ["Code", "Name", "City", "Skills", "Availability", "Hours", "Attendance %", "Status"]
        data = [[v.volunteer_code, v.full_name, v.city or "", v.skills or "", v.availability, f"{float(v.total_hours):.1f}", f"{float(v.attendance_rate):.1f}", v.status] for v in rows]
        return title, headers, data

    if report_type == "beneficiary_assistance":
        rows = Beneficiary.query.order_by(Beneficiary.urgency_score.desc()).all()
        headers = ["Anonymized ID", "Location", "Family Size", "Primary Need", "Urgency", "Assistance Count", "Planning Cluster", "Status"]
        data = [[b.anonymized_id, b.location, b.family_size, b.primary_need, b.urgency_level, b.assistance_count, b.cluster_label, b.current_status] for b in rows]
        return title, headers, data

    if report_type == "ai_predictions":
        rows = Prediction.query.order_by(Prediction.created_at.desc()).limit(200).all()
        headers = ["Timestamp", "Model", "Target", "Period", "Value", "Label", "Baseline?"]
        data = [[p.created_at.strftime("%Y-%m-%d %H:%M"), p.model_name, p.target_entity or "", p.prediction_period or "", f"{float(p.predicted_value):.2f}" if p.predicted_value is not None else "", p.predicted_label or "", "Yes" if p.is_baseline else "No"] for p in rows]
        return title, headers, data

    if report_type == "model_performance":
        rows = ModelPerformance.query.order_by(ModelPerformance.id).all()
        headers = ["Model", "Algorithm", "Task", "Dataset N", "Status", "Metrics", "Trained At"]
        data = [[m.model_name, m.algorithm, m.task_type, m.dataset_size, m.status, str(m.metrics), m.trained_at.strftime("%Y-%m-%d %H:%M") if m.trained_at else "Pending"] for m in rows]
        return title, headers, data

    return title, ["Info"], [["Unknown report type"]]


def export_csv_bytes(headers: list[str], rows: list[list[Any]]) -> bytes:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(headers)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def export_pdf_bytes(title: str, headers: list[str], rows: list[list[Any]]) -> bytes:
    """Generate PDF using ReportLab when installed, with a clean fallback."""
    buf = io.BytesIO()
    try:
        from reportlab.lib import colors
        from reportlab.lib.pagesizes import landscape, letter
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

        doc = SimpleDocTemplate(buf, pagesize=landscape(letter), title=title)
        styles = getSampleStyleSheet()
        story = [
            Paragraph(f"NGO Intelligence — {title}", styles["Title"]),
            Paragraph(f"Generated: {datetime.now().strftime('%Y-%m-%d %H:%M')} | Records: {len(rows)}", styles["Normal"]),
            Spacer(1, 14),
        ]
        display_rows = [headers] + [[str(c)[:40] for c in r] for r in rows[:150]]
        table = Table(display_rows, repeatRows=1)
        table.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0B1426")),
            ("TEXTCOLOR", (0, 0), (-1, 0), colors.HexColor("#00E5FF")),
            ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
            ("FONTSIZE", (0, 0), (-1, -1), 7.5),
            ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#CBD5E1")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F1F5F9")]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("PADDING", (0, 0), (-1, -1), 4),
        ]))
        story.append(table)
        doc.build(story)
        return buf.getvalue()
    except Exception:
        # Minimal valid single-page PDF fallback if reportlab isn't installed
        text_lines = [title, f"Generated {datetime.now().isoformat()}", " | ".join(headers)]
        for r in rows[:40]:
            text_lines.append(" | ".join(str(x)[:20] for x in r))
        content = "BT /F1 9 Tf 36 560 Td 12 TL " + " ".join(
            f"({line.replace('(', '[').replace(')', ']')}) Tj T*" for line in text_lines
        ) + " ET"
        pdf = (
            "%PDF-1.4\n1 0 obj<< /Type /Catalog /Pages 2 0 R >>endobj\n"
            "2 0 obj<< /Type /Pages /Kids [3 0 R] /Count 1 >>endobj\n"
            "3 0 obj<< /Type /Page /Parent 2 0 R /MediaBox [0 0 792 612] /Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>endobj\n"
            f"4 0 obj<< /Length {len(content)} >>stream\n{content}\nendstream endobj\n"
            "5 0 obj<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>endobj\n"
            "trailer<< /Root 1 0 R >>\n%%EOF"
        )
        return pdf.encode("latin-1", errors="replace")
