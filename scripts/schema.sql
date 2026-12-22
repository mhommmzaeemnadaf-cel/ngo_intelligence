-- ============================================================================
-- NGO INTELLIGENCE - Normalized MySQL Relational Schema
-- Database: ngo_intelligence_db
-- Engine: InnoDB | Charset: utf8mb4
-- Compatible with MySQL 8.0+ and MySQL Workbench
-- ============================================================================

CREATE DATABASE IF NOT EXISTS ngo_intelligence_db
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

USE ngo_intelligence_db;

-- 1. roles
CREATE TABLE IF NOT EXISTS roles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(50) NOT NULL UNIQUE,
    description VARCHAR(255),
    permissions_json TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 2. users
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    role_id INT NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    phone VARCHAR(30),
    department VARCHAR(80),
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    last_login_at DATETIME NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_users_role (role_id),
    INDEX idx_users_email (email),
    CONSTRAINT fk_users_role FOREIGN KEY (role_id) REFERENCES roles(id)
        ON DELETE RESTRICT ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 3. donors
CREATE TABLE IF NOT EXISTS donors (
    id INT AUTO_INCREMENT PRIMARY KEY,
    donor_code VARCHAR(30) NOT NULL UNIQUE,
    full_name VARCHAR(120) NOT NULL,
    donor_type VARCHAR(40) NOT NULL DEFAULT 'Individual',
    email VARCHAR(150) UNIQUE,
    phone VARCHAR(30),
    city VARCHAR(80),
    preferred_category VARCHAR(50) DEFAULT 'Money',
    joined_date DATE NOT NULL,
    total_contributed DECIMAL(14,2) NOT NULL DEFAULT 0.00,
    donation_count INT NOT NULL DEFAULT 0,
    last_donation_date DATE NULL,
    segment_label VARCHAR(40) DEFAULT 'New',
    retention_probability DECIMAL(5,4) NULL,
    notes TEXT,
    is_active BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_donors_segment (segment_label),
    INDEX idx_donors_city (city),
    INDEX idx_donors_last_donation (last_donation_date)
) ENGINE=InnoDB;

-- 4. donations
CREATE TABLE IF NOT EXISTS donations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    receipt_number VARCHAR(40) NOT NULL UNIQUE,
    donor_id INT NOT NULL,
    category VARCHAR(50) NOT NULL,
    amount DECIMAL(14,2) NOT NULL DEFAULT 0.00,
    quantity DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    unit VARCHAR(30) DEFAULT 'INR',
    donation_date DATE NOT NULL,
    payment_method VARCHAR(50) NOT NULL DEFAULT 'Bank Transfer',
    status VARCHAR(30) NOT NULL DEFAULT 'Completed',
    description TEXT,
    is_anomaly BOOLEAN NOT NULL DEFAULT FALSE,
    anomaly_score DECIMAL(8,4) NULL,
    anomaly_reason VARCHAR(255) NULL,
    recorded_by_id INT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_donations_donor (donor_id),
    INDEX idx_donations_date (donation_date),
    INDEX idx_donations_category (category),
    INDEX idx_donations_status (status),
    INDEX idx_donations_anomaly (is_anomaly),
    CONSTRAINT fk_donations_donor FOREIGN KEY (donor_id) REFERENCES donors(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_donations_user FOREIGN KEY (recorded_by_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 5. inventory
CREATE TABLE IF NOT EXISTS inventory (
    id INT AUTO_INCREMENT PRIMARY KEY,
    item_code VARCHAR(30) NOT NULL UNIQUE,
    item_name VARCHAR(120) NOT NULL,
    category VARCHAR(50) NOT NULL,
    quantity DECIMAL(12,2) NOT NULL DEFAULT 0.00,
    unit VARCHAR(30) NOT NULL DEFAULT 'kg',
    expiry_date DATE NULL,
    storage_location VARCHAR(120) NOT NULL DEFAULT 'Main Warehouse',
    minimum_stock DECIMAL(12,2) NOT NULL DEFAULT 10.00,
    date_received DATE NOT NULL,
    avg_daily_consumption DECIMAL(10,3) NOT NULL DEFAULT 0.000,
    expiry_risk_level VARCHAR(20) DEFAULT 'Low',
    status VARCHAR(30) NOT NULL DEFAULT 'Available',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_inventory_category (category),
    INDEX idx_inventory_expiry (expiry_date),
    INDEX idx_inventory_status (status)
) ENGINE=InnoDB;

-- 6. inventory_transactions
CREATE TABLE IF NOT EXISTS inventory_transactions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    inventory_id INT NOT NULL,
    transaction_type VARCHAR(30) NOT NULL,
    quantity_change DECIMAL(12,2) NOT NULL,
    balance_after DECIMAL(12,2) NOT NULL,
    reference_note VARCHAR(255),
    performed_by_id INT NULL,
    transaction_date DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_inv_tx_item (inventory_id),
    INDEX idx_inv_tx_date (transaction_date),
    CONSTRAINT fk_inv_tx_item FOREIGN KEY (inventory_id) REFERENCES inventory(id)
        ON DELETE CASCADE ON UPDATE CASCADE,
    CONSTRAINT fk_inv_tx_user FOREIGN KEY (performed_by_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 7. volunteers
CREATE TABLE IF NOT EXISTS volunteers (
    id INT AUTO_INCREMENT PRIMARY KEY,
    volunteer_code VARCHAR(30) NOT NULL UNIQUE,
    user_id INT NULL,
    full_name VARCHAR(120) NOT NULL,
    email VARCHAR(150) UNIQUE,
    phone VARCHAR(30),
    city VARCHAR(80),
    skills VARCHAR(255),
    availability VARCHAR(80) DEFAULT 'Weekends',
    status VARCHAR(30) NOT NULL DEFAULT 'Active',
    total_hours DECIMAL(10,2) NOT NULL DEFAULT 0.00,
    attendance_rate DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    joined_date DATE NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_volunteers_status (status),
    CONSTRAINT fk_volunteers_user FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 8. volunteer_tasks
CREATE TABLE IF NOT EXISTS volunteer_tasks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    volunteer_id INT NOT NULL,
    title VARCHAR(150) NOT NULL,
    description TEXT,
    category VARCHAR(50) DEFAULT 'Field Distribution',
    scheduled_date DATE NOT NULL,
    hours_logged DECIMAL(6,2) NOT NULL DEFAULT 0.00,
    attendance_status VARCHAR(30) NOT NULL DEFAULT 'Scheduled',
    task_status VARCHAR(30) NOT NULL DEFAULT 'Assigned',
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_vtasks_volunteer (volunteer_id),
    INDEX idx_vtasks_date (scheduled_date),
    CONSTRAINT fk_vtasks_volunteer FOREIGN KEY (volunteer_id) REFERENCES volunteers(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 9. beneficiaries
CREATE TABLE IF NOT EXISTS beneficiaries (
    id INT AUTO_INCREMENT PRIMARY KEY,
    beneficiary_code VARCHAR(30) NOT NULL UNIQUE,
    display_name VARCHAR(120) NOT NULL,
    anonymized_id VARCHAR(40) NOT NULL UNIQUE,
    location VARCHAR(120) NOT NULL,
    family_size INT NOT NULL DEFAULT 1,
    primary_need VARCHAR(60) NOT NULL DEFAULT 'Food',
    requirements_detail TEXT,
    urgency_level VARCHAR(20) NOT NULL DEFAULT 'Medium',
    urgency_score INT NOT NULL DEFAULT 2,
    assistance_count INT NOT NULL DEFAULT 0,
    cluster_label VARCHAR(50) DEFAULT 'Unassigned',
    current_status VARCHAR(30) NOT NULL DEFAULT 'Active',
    registered_date DATE NOT NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_beneficiaries_urgency (urgency_level),
    INDEX idx_beneficiaries_location (location),
    INDEX idx_beneficiaries_cluster (cluster_label)
) ENGINE=InnoDB;

-- 10. beneficiary_requests
CREATE TABLE IF NOT EXISTS beneficiary_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    request_code VARCHAR(35) NOT NULL UNIQUE,
    beneficiary_id INT NOT NULL,
    category VARCHAR(50) NOT NULL,
    quantity_requested DECIMAL(12,2) NOT NULL,
    unit VARCHAR(30) NOT NULL DEFAULT 'units',
    urgency_level VARCHAR(20) NOT NULL DEFAULT 'Medium',
    status VARCHAR(30) NOT NULL DEFAULT 'Pending',
    notes TEXT,
    requested_date DATE NOT NULL,
    resolved_date DATE NULL,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_breq_beneficiary (beneficiary_id),
    INDEX idx_breq_status (status),
    INDEX idx_breq_category (category),
    CONSTRAINT fk_breq_beneficiary FOREIGN KEY (beneficiary_id) REFERENCES beneficiaries(id)
        ON DELETE CASCADE ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 11. distributions
CREATE TABLE IF NOT EXISTS distributions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    distribution_code VARCHAR(35) NOT NULL UNIQUE,
    beneficiary_id INT NOT NULL,
    inventory_id INT NOT NULL,
    request_id INT NULL,
    volunteer_id INT NULL,
    category VARCHAR(50) NOT NULL,
    quantity_distributed DECIMAL(12,2) NOT NULL,
    unit VARCHAR(30) NOT NULL DEFAULT 'units',
    distribution_date DATE NOT NULL,
    status VARCHAR(30) NOT NULL DEFAULT 'Completed',
    allocation_source VARCHAR(40) NOT NULL DEFAULT 'Manual',
    approved_by_id INT NULL,
    notes TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_dist_beneficiary (beneficiary_id),
    INDEX idx_dist_inventory (inventory_id),
    INDEX idx_dist_date (distribution_date),
    CONSTRAINT fk_dist_beneficiary FOREIGN KEY (beneficiary_id) REFERENCES beneficiaries(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_dist_inventory FOREIGN KEY (inventory_id) REFERENCES inventory(id)
        ON DELETE RESTRICT ON UPDATE CASCADE,
    CONSTRAINT fk_dist_request FOREIGN KEY (request_id) REFERENCES beneficiary_requests(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_dist_volunteer FOREIGN KEY (volunteer_id) REFERENCES volunteers(id)
        ON DELETE SET NULL ON UPDATE CASCADE,
    CONSTRAINT fk_dist_user FOREIGN KEY (approved_by_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;

-- 12. feedback
CREATE TABLE IF NOT EXISTS feedback (
    id INT AUTO_INCREMENT PRIMARY KEY,
    source_type VARCHAR(30) NOT NULL DEFAULT 'Donor',
    source_reference VARCHAR(60),
    category VARCHAR(50) DEFAULT 'General',
    message TEXT NOT NULL,
    sentiment_label VARCHAR(20) NULL,
    sentiment_score DECIMAL(6,4) NULL,
    submitted_date DATE NOT NULL,
    is_anonymized BOOLEAN NOT NULL DEFAULT TRUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_feedback_sentiment (sentiment_label),
    INDEX idx_feedback_source (source_type),
    INDEX idx_feedback_date (submitted_date)
) ENGINE=InnoDB;

-- 13. predictions
CREATE TABLE IF NOT EXISTS predictions (
    id INT AUTO_INCREMENT PRIMARY KEY,
    model_name VARCHAR(80) NOT NULL,
    target_entity VARCHAR(60),
    target_id INT NULL,
    prediction_period VARCHAR(40),
    predicted_value DECIMAL(14,4) NULL,
    predicted_label VARCHAR(60) NULL,
    confidence_note VARCHAR(255),
    is_baseline BOOLEAN NOT NULL DEFAULT FALSE,
    explanation_json TEXT,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_predictions_model (model_name),
    INDEX idx_predictions_created (created_at)
) ENGINE=InnoDB;

-- 14. model_performance
CREATE TABLE IF NOT EXISTS model_performance (
    id INT AUTO_INCREMENT PRIMARY KEY,
    model_key VARCHAR(60) NOT NULL UNIQUE,
    model_name VARCHAR(100) NOT NULL,
    algorithm VARCHAR(100) NOT NULL,
    task_type VARCHAR(40) NOT NULL,
    dataset_size INT NOT NULL DEFAULT 0,
    metrics_json TEXT NOT NULL,
    feature_importance_json TEXT,
    status VARCHAR(30) NOT NULL DEFAULT 'Ready',
    data_source_note VARCHAR(255) DEFAULT 'Synthetic Demonstration Dataset',
    trained_at DATETIME NULL,
    last_prediction_at DATETIME NULL,
    artifact_path VARCHAR(255),
    updated_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB;

-- 15. notifications
CREATE TABLE IF NOT EXISTS notifications (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(150) NOT NULL,
    message TEXT NOT NULL,
    notification_type VARCHAR(40) NOT NULL DEFAULT 'info',
    category VARCHAR(50) NOT NULL DEFAULT 'System',
    severity VARCHAR(20) NOT NULL DEFAULT 'info',
    link_url VARCHAR(255),
    is_read BOOLEAN NOT NULL DEFAULT FALSE,
    dedup_key VARCHAR(120) UNIQUE,
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_notifications_read (is_read),
    INDEX idx_notifications_created (created_at)
) ENGINE=InnoDB;

-- 16. audit_logs
CREATE TABLE IF NOT EXISTS audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    user_id INT NULL,
    action VARCHAR(80) NOT NULL,
    entity_type VARCHAR(60) NOT NULL,
    entity_id VARCHAR(40),
    details TEXT,
    ip_address VARCHAR(60),
    created_at DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_audit_user (user_id),
    INDEX idx_audit_entity (entity_type),
    INDEX idx_audit_created (created_at),
    CONSTRAINT fk_audit_user FOREIGN KEY (user_id) REFERENCES users(id)
        ON DELETE SET NULL ON UPDATE CASCADE
) ENGINE=InnoDB;
