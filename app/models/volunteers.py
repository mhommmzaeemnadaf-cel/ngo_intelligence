"""Volunteer and volunteer task ORM models."""
from __future__ import annotations

from datetime import date, datetime
from app.extensions import db


class Volunteer(db.Model):
    __tablename__ = "volunteers"

    id = db.Column(db.Integer, primary_key=True)
    volunteer_code = db.Column(db.String(30), unique=True, nullable=False)
    user_id = db.Column(db.Integer, db.ForeignKey("users.id"), nullable=True)
    full_name = db.Column(db.String(120), nullable=False)
    email = db.Column(db.String(150), unique=True, nullable=True)
    phone = db.Column(db.String(30))
    city = db.Column(db.String(80))
    skills = db.Column(db.String(255))
    availability = db.Column(db.String(80), default="Weekends")
    status = db.Column(db.String(30), nullable=False, default="Active", index=True)
    total_hours = db.Column(db.Numeric(10, 2), nullable=False, default=0.00)
    attendance_rate = db.Column(db.Numeric(5, 2), nullable=False, default=0.00)
    joined_date = db.Column(db.Date, nullable=False, default=date.today)
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)
    updated_at = db.Column(
        db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False
    )

    user = db.relationship("User", foreign_keys=[user_id])
    tasks = db.relationship(
        "VolunteerTask", back_populates="volunteer", lazy="dynamic", cascade="all, delete-orphan"
    )

    def recalculate_metrics(self) -> None:
        all_tasks = self.tasks.all()
        if not all_tasks:
            return
        self.total_hours = round(sum(float(t.hours_logged or 0) for t in all_tasks), 2)
        attended = sum(1 for t in all_tasks if t.attendance_status == "Present")
        decided = sum(
            1 for t in all_tasks if t.attendance_status in {"Present", "Absent", "Late"}
        )
        if decided > 0:
            self.attendance_rate = round((attended / decided) * 100.0, 2)

    def __repr__(self) -> str:
        return f"<Volunteer {self.volunteer_code} {self.full_name}>"


class VolunteerTask(db.Model):
    __tablename__ = "volunteer_tasks"

    id = db.Column(db.Integer, primary_key=True)
    volunteer_id = db.Column(
        db.Integer, db.ForeignKey("volunteers.id"), nullable=False, index=True
    )
    title = db.Column(db.String(150), nullable=False)
    description = db.Column(db.Text)
    category = db.Column(db.String(50), default="Field Distribution")
    scheduled_date = db.Column(db.Date, nullable=False, default=date.today, index=True)
    hours_logged = db.Column(db.Numeric(6, 2), nullable=False, default=0.00)
    attendance_status = db.Column(db.String(30), nullable=False, default="Scheduled")
    task_status = db.Column(db.String(30), nullable=False, default="Assigned")
    created_at = db.Column(db.DateTime, default=datetime.utcnow, nullable=False)

    volunteer = db.relationship("Volunteer", back_populates="tasks")

    def __repr__(self) -> str:
        return f"<VolunteerTask {self.title} ({self.task_status})>"
