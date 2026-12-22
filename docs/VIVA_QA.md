# NGO Intelligence — Viva Preparation Questions & Answers

### 1. Why did you choose Random Forest Regression for Donation Prediction?
Random Forest captures nonlinear seasonal interactions (festival/fiscal-year giving spikes) using an ensemble of decision trees without requiring strict linearity assumptions. It also provides **valid uncertainty intervals** via the dispersion across its 200 individual trees (`estimators_`). We use a **time-ordered train/test split** to prevent future data leakage.

### 2. How did you avoid target leakage in Donor Retention Prediction (Logistic Regression)?
We construct a **temporal cutoff** (180 days prior to today). Features (`total_donations`, `frequency`, `avg_contribution`, `tenure_days`, `prev_gap_days`) are computed *strictly before* the cutoff, and the binary target `retained` indicates whether the donor returned *after* the cutoff.

### 3. Why doesn't Anomaly Detection (Isolation Forest) label donors as "fraudulent"?
Anomalies simply represent statistical deviations from historical patterns (such as a large corporate CSR transfer). Automated fraud accusations would be unethical and inaccurate; therefore the UI marks records strictly as **Review Only** with an explanation.

### 4. What ethical safeguards exist in Beneficiary Segmentation (K-Means)?
First, beneficiaries are **anonymized by default** (`HH-ANON-XXXX`) across tables and exported reports. Second, K-Means planning clusters are strictly for **administrative capacity planning** and explicitly state that they must never be used as the sole basis for denying aid.

### 5. How does Smart Resource Allocation (SciPy Linear Programming) work?
It solves a constrained optimization problem using the **HiGHS** solver (`scipy.optimize.linprog`):
- Decision variable $x_i$: quantity allocated to request $i$.
- Objective: maximize $\sum w_i x_i$, where weight $w_i = 1.5 \cdot \text{urgency}_i + 0.6\sqrt{\text{family\_size}_i}$.
- Constraints: $\sum x_i \le \min(\text{available\_stock}, \text{capacity\_limit})$ and $0 \le x_i \le \text{requested}_i$.
Admins must explicitly review and click **Approve** before inventory is deducted.

### 6. How does Expiry Risk Prediction combine ML and deterministic rules?
A Random Forest classifier evaluates `days_to_expiry`, `quantity`, `avg_daily_consumption`, `days_of_supply`, and `waste_ratio`. On top of that, deterministic safety overrides always flag already-expired items or items expiring in ≤10 days as **High Risk** so a model error can never hide an urgent safety issue.

### 7. Are the evaluation metrics proof of real-world accuracy?
No. The initial dataset is reproducible **synthetic demonstration data** (`seed=42`). The UI explicitly displays a synthetic data transparency banner on AI and Model Performance pages. When deployed with real NGO records, admins can click **Retrain All 12 Models** to re-evaluate on live MySQL data.

### 8. How does Explainable AI (SHAP) improve trust?
SHAP (`TreeExplainer` for Random Forest and standardized linear attributions for Logistic Regression) quantifies how each feature pushed a prediction up or down relative to the baseline—allowing non-technical NGO managers to verify *why* a forecast changed before acting on it.

### 9. How is the application secured?
- Werkzeug password hashing (`scrypt`/PBKDF2).
- Flask-WTF CSRF tokens on all state-changing forms.
- Role-Based Access Control (`Super Admin`, `NGO Administrator`, `Staff Member`, `Volunteer`).
- Parameterized SQLAlchemy ORM queries preventing SQL injection.
- Security response headers (`X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`).
- Audit logs stored in the `audit_logs` table with user ID, action, entity, details, and IP.

### 10. Why MySQL with SQLAlchemy ORM?
MySQL (`ngo_intelligence_db`) provides ACID-compliant relational integrity across 16 normalized InnoDB tables with foreign keys and indexes, easily inspected in MySQL Workbench via `scripts/schema.sql`. SQLAlchemy ORM keeps queries clean, parameterized, and portable for isolated in-memory Pytest verification.
