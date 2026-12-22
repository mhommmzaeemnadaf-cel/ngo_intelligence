"""Reports & Analytics routes supporting 9 report types with CSV and PDF export."""
from __future__ import annotations

from flask import Blueprint, Response, render_template, request
from flask_login import login_required

from app.models import DONATION_CATEGORIES
from app.services.report_service import (
    REPORT_TYPES,
    build_report_data,
    export_csv_bytes,
    export_pdf_bytes,
)

reports_bp = Blueprint("reports", __name__, url_prefix="/reports")


@reports_bp.route("/")
@login_required
def index():
    report_type = request.args.get("type", "monthly_donations")
    date_from = request.args.get("date_from", "").strip() or None
    date_to = request.args.get("date_to", "").strip() or None
    category = request.args.get("category", "").strip() or None

    title, headers, rows = build_report_data(report_type, date_from, date_to, category)
    return render_template(
        "reports/index.html",
        report_types=REPORT_TYPES,
        selected_type=report_type,
        title=title,
        headers=headers,
        rows=rows[:100],
        total_rows=len(rows),
        categories=DONATION_CATEGORIES,
        filters={"date_from": date_from or "", "date_to": date_to or "", "category": category or ""},
    )


@reports_bp.route("/export/<fmt>")
@login_required
def export_report(fmt: str):
    report_type = request.args.get("type", "monthly_donations")
    date_from = request.args.get("date_from", "").strip() or None
    date_to = request.args.get("date_to", "").strip() or None
    category = request.args.get("category", "").strip() or None
    title, headers, rows = build_report_data(report_type, date_from, date_to, category)

    if fmt == "pdf":
        data = export_pdf_bytes(title, headers, rows)
        return Response(
            data,
            mimetype="application/pdf",
            headers={"Content-Disposition": f"attachment; filename=ngo_{report_type}.pdf"},
        )
    data = export_csv_bytes(headers, rows)
    return Response(
        data,
        mimetype="text/csv",
        headers={"Content-Disposition": f"attachment; filename=ngo_{report_type}.csv"},
    )
