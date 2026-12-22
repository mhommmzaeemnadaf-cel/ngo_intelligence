"""API, report export (CSV/PDF), notification, and global search tests."""
from tests.conftest import login_as


def test_all_primary_routes_render(client):
    login_as(client, "admin@ngointelligence.org", "Admin@NGO2026!")
    routes = [
        "/dashboard",
        "/donations/",
        "/donors/",
        "/inventory/",
        "/volunteers/",
        "/beneficiaries/",
        "/distributions/",
        "/ai/overview",
        "/ai/donation-prediction",
        "/ai/donor-intelligence",
        "/ai/inventory-forecasting",
        "/ai/beneficiary-analytics",
        "/ai/sentiment-analysis",
        "/ai/smart-recommendations",
        "/ai/resource-optimization",
        "/ai/model-performance",
        "/reports/",
        "/notifications/",
        "/users/",
        "/settings/",
    ]
    for path in routes:
        res = client.get(path)
        assert res.status_code == 200, f"Route {path} returned {res.status_code}"


def test_reports_csv_and_pdf_export(client):
    login_as(client, "admin@ngointelligence.org", "Admin@NGO2026!")
    csv_res = client.get("/reports/export/csv?type=monthly_donations")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.content_type
    assert b"RCPT-T001" in csv_res.data

    pdf_res = client.get("/reports/export/pdf?type=monthly_donations")
    assert pdf_res.status_code == 200
    assert pdf_res.data.startswith(b"%PDF")


def test_api_endpoints_and_search(client):
    login_as(client, "admin@ngointelligence.org", "Admin@NGO2026!")
    assert client.get("/api/dashboard-stats").status_code == 200
    s_res = client.get("/global-search?q=Test")
    assert s_res.status_code == 200
    assert len(s_res.get_json()["results"]) >= 1

    sent_res = client.post("/ai/api/sentiment", json={"text": "Wonderful impact and great team!"})
    assert sent_res.status_code == 200
    assert sent_res.get_json()["label"] == "Positive"


def test_notification_scan_runs(client):
    login_as(client, "admin@ngointelligence.org", "Admin@NGO2026!")
    res = client.post("/notifications/scan", follow_redirects=True)
    assert res.status_code == 200
    assert b"Alert scan completed" in res.data
