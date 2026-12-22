"""Inventory management routes (CRUD, stock adjustments, alerts, transaction history)."""
from __future__ import annotations

from datetime import date, datetime
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_login import current_user, login_required

from app.extensions import db
from app.models import INVENTORY_CATEGORIES, InventoryItem, InventoryTransaction
from app.routes.decorators import permission_required
from app.services.audit_service import log_action

inventory_bp = Blueprint("inventory", __name__, url_prefix="/inventory")


def _next_item_code() -> str:
    n = InventoryItem.query.count() + 1
    code = f"INV-{n:04d}"
    while InventoryItem.query.filter_by(item_code=code).first():
        n += 1
        code = f"INV-{n:04d}"
    return code


@inventory_bp.route("/")
@login_required
def list_inventory():
    q = request.args.get("q", "").strip()
    category = request.args.get("category", "").strip()
    alert = request.args.get("alert", "").strip()

    query = InventoryItem.query
    if q:
        like = f"%{q}%"
        query = query.filter((InventoryItem.item_name.ilike(like)) | (InventoryItem.item_code.ilike(like)) | (InventoryItem.storage_location.ilike(like)))
    if category:
        query = query.filter(InventoryItem.category == category)

    items = query.order_by(InventoryItem.category, InventoryItem.item_name).all()
    if alert == "low":
        items = [i for i in items if i.is_low_stock]
    elif alert == "expiry":
        items = [i for i in items if i.days_to_expiry is not None and i.days_to_expiry <= 30]

    all_items = InventoryItem.query.all()
    summary = {
        "total_items": len(all_items),
        "low_stock": sum(1 for i in all_items if i.is_low_stock),
        "expiring_soon": sum(1 for i in all_items if i.days_to_expiry is not None and 0 <= i.days_to_expiry <= 30),
        "expired": sum(1 for i in all_items if i.days_to_expiry is not None and i.days_to_expiry < 0),
    }
    return render_template(
        "inventory/list.html",
        items=items,
        categories=INVENTORY_CATEGORIES,
        filters={"q": q, "category": category, "alert": alert},
        summary=summary,
    )


@inventory_bp.route("/add", methods=["GET", "POST"])
@permission_required("inventory")
def add_item():
    if request.method == "POST":
        try:
            exp_raw = request.form.get("expiry_date", "").strip()
            item = InventoryItem(
                item_code=_next_item_code(),
                item_name=request.form.get("item_name", "").strip(),
                category=request.form.get("category", "Food"),
                quantity=max(0.0, float(request.form.get("quantity", 0))),
                unit=request.form.get("unit", "units").strip() or "units",
                expiry_date=datetime.strptime(exp_raw, "%Y-%m-%d").date() if exp_raw else None,
                storage_location=request.form.get("storage_location", "Main Warehouse").strip(),
                minimum_stock=max(0.0, float(request.form.get("minimum_stock", 10))),
                date_received=datetime.strptime(request.form.get("date_received", date.today().isoformat()), "%Y-%m-%d").date(),
                avg_daily_consumption=max(0.0, float(request.form.get("avg_daily_consumption", 1.0))),
            )
            item.refresh_status()
            db.session.add(item)
            db.session.flush()
            db.session.add(InventoryTransaction(
                inventory_id=item.id,
                transaction_type="IN",
                quantity_change=item.quantity,
                balance_after=item.quantity,
                reference_note="Initial item addition",
                performed_by_id=current_user.id,
            ))
            db.session.commit()
            log_action("CREATE", "InventoryItem", item.id, f"Added {item.item_name} ({item.quantity} {item.unit})")
            flash(f"Inventory item '{item.item_name}' added.", "success")
            return redirect(url_for("inventory.detail", item_id=item.id))
        except (ValueError, TypeError) as exc:
            db.session.rollback()
            flash(f"Invalid inventory entry: {exc}", "danger")

    return render_template("inventory/form.html", item=None, categories=INVENTORY_CATEGORIES, today=date.today().isoformat())


@inventory_bp.route("/<int:item_id>/edit", methods=["GET", "POST"])
@permission_required("inventory")
def edit_item(item_id: int):
    item = db.session.get(InventoryItem, item_id)
    if not item:
        flash("Inventory item not found.", "warning")
        return redirect(url_for("inventory.list_inventory"))
    if request.method == "POST":
        try:
            exp_raw = request.form.get("expiry_date", "").strip()
            item.item_name = request.form.get("item_name", item.item_name).strip()
            item.category = request.form.get("category", item.category)
            item.unit = request.form.get("unit", item.unit).strip()
            item.expiry_date = datetime.strptime(exp_raw, "%Y-%m-%d").date() if exp_raw else None
            item.storage_location = request.form.get("storage_location", item.storage_location).strip()
            item.minimum_stock = max(0.0, float(request.form.get("minimum_stock", item.minimum_stock)))
            item.avg_daily_consumption = max(0.0, float(request.form.get("avg_daily_consumption", item.avg_daily_consumption)))
            item.refresh_status()
            db.session.commit()
            log_action("UPDATE", "InventoryItem", item.id, f"Updated {item.item_name}")
            flash("Inventory item updated.", "success")
            return redirect(url_for("inventory.detail", item_id=item.id))
        except (ValueError, TypeError) as exc:
            db.session.rollback()
            flash(f"Update error: {exc}", "danger")
    return render_template("inventory/form.html", item=item, categories=INVENTORY_CATEGORIES, today=date.today().isoformat())


@inventory_bp.route("/<int:item_id>")
@login_required
def detail(item_id: int):
    item = db.session.get(InventoryItem, item_id)
    if not item:
        flash("Item not found.", "warning")
        return redirect(url_for("inventory.list_inventory"))
    txs = item.transactions.order_by(InventoryTransaction.transaction_date.desc()).limit(50).all()
    return render_template("inventory/detail.html", item=item, transactions=txs)


@inventory_bp.route("/<int:item_id>/adjust", methods=["POST"])
@permission_required("inventory")
def adjust_stock(item_id: int):
    item = db.session.get(InventoryItem, item_id)
    if not item:
        return redirect(url_for("inventory.list_inventory"))
    try:
        tx_type = request.form.get("transaction_type", "IN")
        qty = float(request.form.get("quantity", 0))
        note = request.form.get("note", "").strip()
        if qty <= 0:
            flash("Quantity must be greater than zero.", "danger")
            return redirect(url_for("inventory.detail", item_id=item.id))

        change = qty if tx_type == "IN" else -qty
        new_bal = max(0.0, float(item.quantity or 0) + change)
        item.quantity = new_bal
        item.refresh_status()
        db.session.add(InventoryTransaction(
            inventory_id=item.id,
            transaction_type=tx_type,
            quantity_change=change,
            balance_after=new_bal,
            reference_note=note or f"Manual stock {tx_type}",
            performed_by_id=current_user.id,
        ))
        db.session.commit()
        log_action("STOCK_ADJUST", "InventoryItem", item.id, f"{tx_type} {qty} {item.unit} -> balance {new_bal}")
        flash(f"Stock updated to {new_bal:.1f} {item.unit}.", "success")
    except (ValueError, TypeError) as exc:
        db.session.rollback()
        flash(f"Adjustment failed: {exc}", "danger")
    return redirect(url_for("inventory.detail", item_id=item.id))


@inventory_bp.route("/<int:item_id>/delete", methods=["POST"])
@permission_required("delete_records")
def delete_item(item_id: int):
    item = db.session.get(InventoryItem, item_id)
    if item:
        name = item.item_name
        db.session.delete(item)
        db.session.commit()
        log_action("DELETE", "InventoryItem", item_id, f"Removed {name}")
        flash(f"Removed '{name}' from inventory.", "info")
    return redirect(url_for("inventory.list_inventory"))
