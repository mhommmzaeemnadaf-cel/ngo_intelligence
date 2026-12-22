"""Automated in-app notification generator."""
from __future__ import annotations

from datetime import date

from app.extensions import db
from app.models import BeneficiaryRequest, Donation, Donor, InventoryItem, Notification


def _upsert(title: str, message: str, ntype: str, category: str, severity: str, link_url: str, dedup_key: str) -> bool:
    existing = Notification.query.filter_by(dedup_key=dedup_key).first()
    if existing:
        return False
    n = Notification(
        title=title,
        message=message,
        notification_type=ntype,
        category=category,
        severity=severity,
        link_url=link_url,
        dedup_key=dedup_key,
    )
    db.session.add(n)
    return True


def create_event_notification(title: str, message: str, category: str = "Donations", severity: str = "info", link_url: str = "/dashboard") -> None:
    n = Notification(
        title=title[:150],
        message=message,
        notification_type=category.lower(),
        category=category,
        severity=severity,
        link_url=link_url,
    )
    db.session.add(n)
    db.session.commit()


def sync_system_notifications() -> int:
    """Scan database for actionable alerts and deduplicate cleanly."""
    created = 0
    today = date.today()

    # Low stock alerts
    for item in InventoryItem.query.all():
        if item.is_low_stock:
            created += int(
                _upsert(
                    title=f"Low Stock: {item.item_name}",
                    message=f"Only {float(item.quantity):.1f} {item.unit} left (minimum {float(item.minimum_stock):.1f}).",
                    ntype="low_stock",
                    category="Inventory",
                    severity="warning" if float(item.quantity) > 0 else "danger",
                    link_url=f"/inventory/{item.id}",
                    dedup_key=f"low_stock_{item.id}_{today.isoformat()}",
                )
            )
        if item.expiry_date:
            dte = (item.expiry_date - today).days
            if dte <= 30:
                sev = "danger" if dte <= 10 else "warning"
                label = "Expired" if dte < 0 else f"Expiring in {dte}d"
                created += int(
                    _upsert(
                        title=f"{label}: {item.item_name}",
                        message=f"Batch {item.item_code} ({float(item.quantity):.1f} {item.unit}) expires on {item.expiry_date.isoformat()}.",
                        ntype="expiry",
                        category="Inventory",
                        severity=sev,
                        link_url=f"/inventory/{item.id}",
                        dedup_key=f"expiry_{item.id}_{today.isocalendar()[1]}",
                    )
                )

    # Pending beneficiary requests
    pending_count = BeneficiaryRequest.query.filter_by(status="Pending").count()
    if pending_count > 0:
        created += int(
            _upsert(
                title=f"{pending_count} Pending Assistance Requests",
                message="Review pending beneficiary requests or run Smart Resource Allocation LP optimization.",
                ntype="pending_request",
                category="Distribution",
                severity="info",
                link_url="/distributions",
                dedup_key=f"pending_req_{pending_count}_{today.isoformat()}",
            )
        )

    # Flagged unusual donations (review only)
    anom_count = Donation.query.filter_by(is_anomaly=True).count()
    if anom_count > 0:
        created += int(
            _upsert(
                title=f"{anom_count} Unusual Transactions for Review",
                message="Isolation Forest flagged unusual donation patterns. Please review manually (not a fraud label).",
                ntype="anomaly",
                category="AI Alert",
                severity="warning",
                link_url="/ai/donor-intelligence",
                dedup_key=f"anomaly_summary_{anom_count}_{today.isoformat()}",
            )
        )

    # At-risk donors
    at_risk = Donor.query.filter(Donor.retention_probability.isnot(None), Donor.retention_probability < 0.40).count()
    if at_risk > 0:
        created += int(
            _upsert(
                title=f"{at_risk} Donors at High Inactivity Risk",
                message="Retention model predicts lower return probability. Consider personalized outreach.",
                ntype="donor_risk",
                category="AI Alert",
                severity="info",
                link_url="/ai/donor-intelligence",
                dedup_key=f"donor_risk_{at_risk}_{today.isoformat()}",
            )
        )

    if created:
        db.session.commit()
    return created
