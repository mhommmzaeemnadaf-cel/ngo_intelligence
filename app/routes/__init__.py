"""Blueprint registration helper."""
from app.routes.auth import auth_bp
from app.routes.dashboard import dashboard_bp
from app.routes.donations import donations_bp
from app.routes.donors import donors_bp
from app.routes.inventory import inventory_bp
from app.routes.volunteers import volunteers_bp
from app.routes.beneficiaries import beneficiaries_bp
from app.routes.distributions import distributions_bp
from app.routes.ai import ai_bp
from app.routes.reports import reports_bp
from app.routes.notifications import notifications_bp
from app.routes.users import users_bp
from app.routes.settings import settings_bp

ALL_BLUEPRINTS = [
    auth_bp,
    dashboard_bp,
    donations_bp,
    donors_bp,
    inventory_bp,
    volunteers_bp,
    beneficiaries_bp,
    distributions_bp,
    ai_bp,
    reports_bp,
    notifications_bp,
    users_bp,
    settings_bp,
]
