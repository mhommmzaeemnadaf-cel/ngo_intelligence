# NGO Intelligence — Project Documentation

## 1. Abstract
**NGO Intelligence** is an AI-powered Donation, Resource Management, and Intelligent Decision Support System developed as an engineering mini project using Python, Flask, MySQL, and 12 genuine machine learning / optimization / NLP / explainability modules. It replaces manual spreadsheets and reactive aid distribution with predictive forecasting, donor analytics, anomaly review, sentiment monitoring, content-based recommendations, and linear-programming resource allocation—presented in a Midnight Navy & Electric Cyan glassmorphism SaaS interface.

## 2. Problem Statement
Many non-governmental organizations manage donations, perishable inventory, volunteers, and beneficiary requests across disconnected sheets. As a result:
- Funding fluctuations and seasonal spikes catch planners unprepared.
- Inactive donors go unnoticed until attrition occurs.
- Low-stock thresholds and near-expiry supplies are detected too late, causing waste.
- Distribution decisions lack objective, auditable prioritization.
- Feedback from donors and volunteers is rarely quantified.

## 3. Objectives
1. Centralize operational entities (donors, donations, inventory, volunteers, beneficiaries, requests, distributions, feedback) in a normalized **MySQL** database (`ngo_intelligence_db`, 16 tables).
2. Implement **12 genuine Python AI/ML modules** with real train/test splits, holdout evaluation metrics, saved `.joblib` artifacts, and explainable outputs.
3. Enforce strong **security and ethics**: Werkzeug password hashing, CSRF tokens, RBAC (4 roles), audit logging, default beneficiary anonymization, non-accusatory anomaly flags, and planning-only beneficiary clustering.
4. Provide a premium, responsive **Midnight Navy + Electric Cyan Glassmorphism** SaaS interface with 20 functional navigation pages and CSV/PDF reporting.

## 4. Functional Modules
- **Authentication & RBAC**: Login, self-registration (least-privilege Volunteer), logout, profile, password change, role-based access enforcement (`Super Admin`, `NGO Administrator`, `Staff Member`, `Volunteer`), security audit logs.
- **Main Dashboard**: 6 real-time KPI cards, 5 Chart.js visualizations (monthly donations, category breakdown, inventory consumption, beneficiary growth, volunteer hours), live AI Insights panel.
- **Donations & Donors**: Full CRUD, search/filter, printable official receipt, CSV export, automatic donor aggregate recalculation, segment & retention tracking.
- **Inventory & Volunteers**: Batch tracking, min-stock & expiry alerts, `IN`/`OUT` transaction ledger, volunteer skills, task assignment, attendance & hours aggregation.
- **Beneficiaries & Resource Distribution**: Anonymized IDs (`HH-ANON-XXXX`), assistance requests, manual and AI-approved dispatch workflow with automatic inventory deduction.
- **AI Intelligence Center (9 Views)**: Overview, Donation Prediction, Donor Intelligence, Inventory Forecasting, Beneficiary Analytics, Sentiment Analysis, Smart Recommendations, Resource Optimization, Model Performance & SHAP.
- **Reports, Notifications & Settings**: 9 report types with CSV/PDF export, deduplicated system alert scanner, database status panel, privacy anonymization toggle, one-click model retraining.

## 5. AI/ML Modules Summary
| # | Module | Algorithm / Method | Key Evaluation Metric |
|---|---|---|---|
| 1 | Donation Prediction | Random Forest Regression | MAE, RMSE, R² (time-ordered split) |
| 2 | Donor Segmentation | K-Means Clustering (5 clusters) | Silhouette Score |
| 3 | Donor Retention | Logistic Regression (temporal cutoff) | Accuracy, Precision, Recall, F1, Confusion Matrix |
| 4 | Anomaly Detection | Isolation Forest | Flagged count, Score Distribution |
| 5 | Inventory Forecasting | XGBoost / Random Forest Regression | MAE, RMSE, R² |
| 6 | Beneficiary Segmentation | K-Means Clustering (4 clusters) | Silhouette Score |
| 7 | Sentiment Analysis | NLTK VADER (+ optional Transformers) | Polarity Distribution, Avg Compound |
| 8 | Donation Recommendation | Content-Based Cosine Similarity | Need Alignment Score & Reasons |
| 9 | Smart Resource Allocation | SciPy Linear Programming (`highs`) | Coverage %, Objective Score |
| 10 | Expiry Risk Prediction | Random Forest Classification + Rules | Accuracy, Weighted F1, Confusion Matrix |
| 11 | Demand Forecasting | Gradient Boosting Regression | MAE, RMSE, R² |
| 12 | Explainable AI | SHAP Tree/Linear Explainer | Feature Attributions |

## 6. Database Schema Overview
All 16 normalized InnoDB tables live in `scripts/schema.sql` targeting `ngo_intelligence_db`:
`roles`, `users`, `donors`, `donations`, `inventory`, `inventory_transactions`, `volunteers`, `volunteer_tasks`, `beneficiaries`, `beneficiary_requests`, `distributions`, `feedback`, `predictions`, `model_performance`, `notifications`, `audit_logs`.

## 7. Verification & Testing
Run `pytest -v` to execute automated tests covering authentication, RBAC, CRUD workflows, beneficiary anonymization, all 12 AI/ML models, API endpoints, global search, CSV/PDF report exports, and notifications.

## 8. Limitations & Future Scope
- **Synthetic initial data**: Seeded CSVs (`seed=42`) are strictly for demonstration and academic evaluation; real-world accuracy requires training on historical NGO records.
- **Future enhancements**: Automated email/SMS alerts for donors and low-stock events, multi-tenant NGO isolation, REST/OAuth mobile companion app, and live Hugging Face transformer fine-tuning.
