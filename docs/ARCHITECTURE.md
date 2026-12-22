# NGO Intelligence — Architecture & System Diagrams

## 1. System Architecture Diagram

```mermaid
flowchart TB
    subgraph Client["Frontend Layer (Midnight Navy + Electric Cyan Glassmorphism)"]
        UI["HTML5 / CSS3 / Bootstrap 5 / Jinja2"]
        Charts["Chart.js Interactive Analytics"]
        JS["Vanilla JS (Sidebar, Global Search, AJAX)"]
    end

    subgraph Backend["Flask Application Layer (Python 3)"]
        Auth["Auth & RBAC (Flask-Login, Werkzeug, CSRF)"]
        Routes["13 Blueprints (20 Working Navigation Pages)"]
        Services["Services: Analytics, Reports (CSV/PDF), Notifications, Audit"]
        AISvc["AI Orchestration Service"]
    end

    subgraph ML["AI/ML Engine (12 Real Python Modules)"]
        M1["M1: Donation Prediction (Random Forest)"]
        M2["M2: Donor Segmentation (K-Means)"]
        M3["M3: Retention Prediction (Logistic Reg)"]
        M4["M4: Anomaly Detection (Isolation Forest)"]
        M5["M5: Inventory Forecasting (XGBoost/RF)"]
        M6["M6: Beneficiary Clustering (K-Means)"]
        M7["M7: Sentiment Analysis (VADER NLP)"]
        M8["M8: Recommendation (Cosine Similarity)"]
        M9["M9: Resource Optimization (SciPy LP)"]
        M10["M10: Expiry Risk (RF Cls + Rules)"]
        M11["M11: Demand Forecasting (Gradient Boosting)"]
        M12["M12: Explainable AI (SHAP)"]
    end

    subgraph Data["Persistence Layer"]
        DB[("MySQL: ngo_intelligence_db\n(16 Normalized InnoDB Tables)")]
        Artifacts["trained_models/*.joblib & evaluation_report.json"]
        Datasets["datasets/*.csv (Seeded Synthetic Data)"]
    end

    UI <--> Routes
    Charts <--> Routes
    JS <--> Routes
    Routes --> Auth
    Routes --> Services
    Routes --> AISvc
    AISvc --> ML
    ML --> Artifacts
    Services --> DB
    AISvc --> DB
    Datasets --> DB
```

## 2. Database ER Diagram (16 Normalized Tables)

```mermaid
erDiagram
    ROLES ||--o{ USERS : assigns
    USERS ||--o{ AUDIT_LOGS : generates
    USERS ||--o{ DONATIONS : records
    USERS ||--o{ INVENTORY_TRANSACTIONS : performs
    USERS ||--o{ DISTRIBUTIONS : approves
    USERS ||--o{ VOLUNTEERS : links
    DONORS ||--o{ DONATIONS : makes
    INVENTORY ||--o{ INVENTORY_TRANSACTIONS : logs
    INVENTORY ||--o{ DISTRIBUTIONS : supplies
    VOLUNTEERS ||--o{ VOLUNTEER_TASKS : assigned
    VOLUNTEERS ||--o{ DISTRIBUTIONS : assists
    BENEFICIARIES ||--o{ BENEFICIARY_REQUESTS : submits
    BENEFICIARIES ||--o{ DISTRIBUTIONS : receives
    BENEFICIARY_REQUESTS ||--o{ DISTRIBUTIONS : fulfilled_by

    ROLES { int id PK; string name UK }
    USERS { int id PK; int role_id FK; string email UK; string password_hash }
    DONORS { int id PK; string donor_code UK; string full_name; string segment_label; decimal retention_probability }
    DONATIONS { int id PK; string receipt_number UK; int donor_id FK; decimal amount; bool is_anomaly }
    INVENTORY { int id PK; string item_code UK; string category; decimal quantity; date expiry_date; string expiry_risk_level }
    INVENTORY_TRANSACTIONS { int id PK; int inventory_id FK; string transaction_type; decimal quantity_change }
    VOLUNTEERS { int id PK; string volunteer_code UK; string full_name; decimal total_hours }
    VOLUNTEER_TASKS { int id PK; int volunteer_id FK; string title; decimal hours_logged }
    BENEFICIARIES { int id PK; string anonymized_id UK; int family_size; string urgency_level; string cluster_label }
    BENEFICIARY_REQUESTS { int id PK; string request_code UK; int beneficiary_id FK; decimal quantity_requested }
    DISTRIBUTIONS { int id PK; string distribution_code UK; int beneficiary_id FK; int inventory_id FK; decimal quantity_distributed }
    FEEDBACK { int id PK; string source_type; text message; string sentiment_label; decimal sentiment_score }
    PREDICTIONS { int id PK; string model_name; string prediction_period; decimal predicted_value }
    MODEL_PERFORMANCE { int id PK; string model_key UK; string algorithm; text metrics_json }
    NOTIFICATIONS { int id PK; string category; string severity; bool is_read; string dedup_key UK }
    AUDIT_LOGS { int id PK; int user_id FK; string action; string entity_type }
```

## 3. Data Flow Diagram (Level 1)

```mermaid
flowchart LR
    Donor((Donor)) -->|Contribution| P1["1.0 Record Donation & Receipt"]
    P1 --> DS1[("donations / donors")]
    Staff((Staff / Admin)) -->|Stock In/Out| P2["2.0 Inventory & Expiry Mgmt"]
    P2 --> DS2[("inventory / transactions")]
    Ben((Beneficiary)) -->|Need Request| P3["3.0 Beneficiary & Privacy Mgmt"]
    P3 --> DS3[("beneficiaries / requests")]
    DS1 & DS2 & DS3 --> P4["4.0 AI/ML Training & Inference"]
    P4 --> DS4[("predictions / model_performance")]
    P4 -->|Proposals & Alerts| P5["5.0 Optimization & Notifications"]
    P5 -->|Admin Approved| P6["6.0 Resource Distribution"]
    P6 --> DS2 & DS3
    DS1 & DS2 & DS3 & DS4 --> P7["7.0 Dashboards & CSV/PDF Reports"]
```

## 4. Use Case Diagram

```mermaid
flowchart LR
    SA((Super Admin))
    AD((NGO Admin))
    ST((Staff Member))
    VL((Volunteer))

    UC1["Login / Profile / Password"]
    UC2["Manage Users & Audit Logs"]
    UC3["Manage Donors & Donations"]
    UC4["Manage Inventory & Alerts"]
    UC5["Manage Beneficiaries (Anonymized)"]
    UC6["Approve AI Resource Allocation"]
    UC7["View AI Center & Retrain Models"]
    UC8["Generate CSV / PDF Reports"]
    UC9["View Tasks & Notifications"]

    SA --> UC1 & UC2 & UC3 & UC4 & UC5 & UC6 & UC7 & UC8 & UC9
    AD --> UC1 & UC3 & UC4 & UC5 & UC6 & UC7 & UC8 & UC9
    ST --> UC1 & UC3 & UC4 & UC5 & UC8 & UC9
    VL --> UC1 & UC9
```
