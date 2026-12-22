# NGO Intelligence

**AI-Powered Donation, Resource Management & Intelligent Decision Support System**  
Academic Engineering Mini Project • Python / Flask / MySQL / 12 Real AI/ML Modules • Midnight Navy & Electric Cyan Glassmorphism UI

---

## Key Features

- **Premium Glassmorphism UI** — Midnight Navy (`#080E1C`), Electric Cyan (`#00E5FF`), `backdrop-filter: blur(20px–24px)`, Inter + Plus Jakarta Sans typography, responsive collapsible sidebar, Chart.js visualizations.
- **20 Working Navigation Pages** — Dashboard, Donations, Donors, Inventory, Volunteers, Beneficiaries, Resource Distribution, 9 AI Intelligence Center modules, Reports (CSV & PDF), Notifications, User Management & Audit Logs, Settings.
- **Normalized MySQL Schema** — 16 InnoDB tables in `ngo_intelligence_db` (`scripts/schema.sql`) with SQLAlchemy ORM & Flask-Migrate.
- **12 Real Python AI/ML Modules**:
  1. Donation Prediction — *Random Forest Regression* (with 80% tree-ensemble intervals)
  2. Donor Segmentation — *K-Means Clustering*
  3. Donor Retention Prediction — *Logistic Regression* (leak-free temporal split)
  4. Donation Anomaly Detection — *Isolation Forest* (review-only flags)
  5. Inventory Forecasting — *XGBoost / Random Forest Regression*
  6. Beneficiary Segmentation — *K-Means Clustering* (planning only)
  7. Feedback Sentiment Analysis — *NLTK VADER* (+ optional Hugging Face Transformers hook)
  8. Donation Recommendation — *Content-Based Cosine Similarity*
  9. Smart Resource Allocation — *SciPy Linear Programming (HiGHS)*
  10. Expiry Risk Prediction — *Random Forest Classification + Deterministic Alerts*
  11. Category Demand Forecasting — *Gradient Boosting Regression*
  12. Explainable AI — *SHAP* (with transparent fallback attribution)
- **Security & Privacy** — Werkzeug password hashing, CSRF protection, RBAC (4 roles), audit logging, default beneficiary anonymization.

---

## Quick Setup Guide

### 1. Create Virtual Environment & Install Dependencies
```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure MySQL Database
1. Open **MySQL Workbench** and run `scripts/schema.sql` to create `ngo_intelligence_db` with all 16 normalized tables.
2. Copy `.env.example` to `.env`:
   ```bash
   cp .env.example .env
   ```
3. Update `MYSQL_USER`, `MYSQL_PASSWORD`, and `DATABASE_URL` in `.env` with your MySQL credentials. *(Never commit `.env`.)*

> **Offline Testing Fallback:** If MySQL is not installed yet on your machine, you can explicitly set `USE_SQLITE_FALLBACK=true` in `.env` for local preview/demo. MySQL remains the primary configured database.

### 3. Generate Datasets, Seed Database & Train All 12 AI Models
```bash
python3 scripts/generate_datasets.py
python3 scripts/seed_database.py
python3 scripts/evaluate_models.py
```

### 4. Run the Application
```bash
python3 run.py
```
Open **http://127.0.0.1:5000** in your browser.

### Default Demo Accounts (seeded by `scripts/seed_database.py`)
| Role | Email | Password |
|---|---|---|
| Super Admin | `admin@ngointelligence.org` | `Admin@NGO2026!` |
| NGO Administrator | `manager@ngointelligence.org` | `Manager@NGO2026!` |
| Staff Member | `staff@ngointelligence.org` | `Staff@NGO2026!` |
| Volunteer | `volunteer@ngointelligence.org` | `Volunteer@NGO2026!` |

---

## Running Automated Tests
```bash
pytest -v
```

---

## Demonstration Walkthrough
1. Sign in as **Super Admin** to inspect live KPI cards, historical charts, and AI Insights panel on the Dashboard.
2. Open **Donations** → add a new donation → inspect the printable official receipt and automatic donor total recalculation.
3. Open **Inventory** → filter by **Low Stock** or **Expiring Soon** → adjust stock and review transaction history.
4. Open **AI Intelligence → Donation Prediction**, **Donor Intelligence**, **Inventory Forecasting**, and **Sentiment Analysis** (submit live feedback text).
5. Open **Resource Optimization** → select **Food** → run HiGHS LP optimizer → approve an allocation for a pending request.
6. Open **Model Performance** → verify real holdout metrics, SHAP attributions, and synthetic data transparency notice.
7. Open **Reports** → export live **CSV** and **PDF** reports.
8. Open **User Management** → view security **Audit Logs** and RBAC roles.

---

## Documentation
- [Architecture, ER Diagram, DFD & Use Case Diagrams](docs/ARCHITECTURE.md)
- [Viva Preparation Q&A](docs/VIVA_QA.md)
