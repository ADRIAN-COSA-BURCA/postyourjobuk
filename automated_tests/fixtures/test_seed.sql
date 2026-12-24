-- PostYourJobUK Isolated Automated Test Schema & Synthetic Fixtures
-- Zero production data; runs strictly inside temporary local MySQL 8.0 container.

CREATE DATABASE IF NOT EXISTS postyourjobhere_test CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE postyourjobhere_test;

CREATE TABLE IF NOT EXISTS tenants (
    tenant_id INT AUTO_INCREMENT PRIMARY KEY,
    company_name VARCHAR(150) NOT NULL,
    contact_person VARCHAR(120) DEFAULT NULL,
    email VARCHAR(150) NOT NULL UNIQUE,
    phone_number VARCHAR(40) DEFAULT NULL,
    website_url VARCHAR(255) DEFAULT NULL,
    company_address TEXT DEFAULT NULL,
    logo_url VARCHAR(255) DEFAULT NULL,
    industry VARCHAR(100) DEFAULT NULL,
    password_hash VARCHAR(255) DEFAULT NULL,
    recovery_code VARCHAR(64) DEFAULT NULL,
    google_id VARCHAR(255) DEFAULT NULL,
    status ENUM('active','suspended','inactive') NOT NULL DEFAULT 'active',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    is_super_admin TINYINT(1) NOT NULL DEFAULT 0,
    last_login DATETIME DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    deleted_at DATETIME DEFAULT NULL
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS jobs (
    job_id INT AUTO_INCREMENT PRIMARY KEY,
    tenant_id INT NOT NULL,
    title VARCHAR(200) NOT NULL,
    description TEXT NOT NULL,
    requirements TEXT NOT NULL,
    location VARCHAR(150) DEFAULT NULL,
    salary VARCHAR(100) DEFAULT NULL,
    employment_type VARCHAR(50) DEFAULT 'full-time',
    status VARCHAR(30) NOT NULL DEFAULT 'active',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    ai_required_skills JSON DEFAULT NULL,
    ai_required_years DECIMAL(4,1) DEFAULT NULL,
    ai_job_years_variance DECIMAL(4,1) DEFAULT NULL,
    ai_criteria_computed_at DATETIME DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    CONSTRAINT fk_jobs_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(tenant_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS applicants (
    applicant_id INT AUTO_INCREMENT PRIMARY KEY,
    tenant_id INT NOT NULL,
    job_id INT NOT NULL,
    name VARCHAR(150) NOT NULL,
    email VARCHAR(150) NOT NULL,
    phone VARCHAR(40) DEFAULT NULL,
    cv_storage_path VARCHAR(500) DEFAULT NULL,
    cv_filename VARCHAR(255) DEFAULT NULL,
    status VARCHAR(40) NOT NULL DEFAULT 'new',
    ai_score INT DEFAULT NULL,
    ai_summary MEDIUMTEXT DEFAULT NULL,
    ai_audit_fingerprint JSON DEFAULT NULL,
    processing_error TEXT DEFAULT NULL,
    ai_processed_at DATETIME DEFAULT NULL,
    applied_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY unique_email_job (email, job_id),
    CONSTRAINT fk_applicants_tenant FOREIGN KEY (tenant_id) REFERENCES tenants(tenant_id) ON DELETE CASCADE,
    CONSTRAINT fk_applicants_job FOREIGN KEY (job_id) REFERENCES jobs(job_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS system_logs (
    log_id INT AUTO_INCREMENT PRIMARY KEY,
    tenant_id INT DEFAULT 0,
    user_label VARCHAR(150) DEFAULT NULL,
    action_type VARCHAR(100) NOT NULL,
    severity VARCHAR(20) NOT NULL DEFAULT 'INFO',
    resource_type VARCHAR(60) DEFAULT NULL,
    resource_id INT DEFAULT 0,
    ip_address VARCHAR(64) DEFAULT NULL,
    details JSON DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS news_articles (
    id INT AUTO_INCREMENT PRIMARY KEY,
    title VARCHAR(255) NOT NULL,
    link VARCHAR(500) NOT NULL UNIQUE,
    description TEXT DEFAULT NULL,
    source_name VARCHAR(100) DEFAULT NULL,
    published_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS fairness_audit_runs (
    run_id INT AUTO_INCREMENT PRIMARY KEY,
    run_uuid VARCHAR(64) NOT NULL,
    total_pairs INT NOT NULL DEFAULT 9,
    mean_delta DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    max_delta DECIMAL(5,2) NOT NULL DEFAULT 0.00,
    parity_status VARCHAR(40) NOT NULL DEFAULT 'PARITY_SAFE',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

CREATE TABLE IF NOT EXISTS fairness_audit_pairs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    run_id INT NOT NULL,
    pair_code VARCHAR(20) NOT NULL,
    score_a INT DEFAULT NULL,
    score_b INT DEFAULT NULL,
    score_delta INT DEFAULT NULL,
    CONSTRAINT fk_pairs_run FOREIGN KEY (run_id) REFERENCES fairness_audit_runs(run_id) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4 COLLATE=utf8mb4_unicode_ci;

-- Synthetic Seed Accounts (All passwords = "password", standard PHP Bcrypt hash)
INSERT INTO tenants (tenant_id, company_name, contact_person, email, phone_number, industry, password_hash, recovery_code, status, is_active, is_super_admin) VALUES
(1, 'Alpha Cloud Systems', 'Alice Recruiter', 'alpha@test.local', '+44 20 7946 0001', 'Technology', '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi', 'ALPHA-2026', 'active', 1, 0),
(2, 'Beta Healthcare Group', 'Bob Recruiter', 'beta@test.local', '+44 20 7946 0002', 'Healthcare', '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi', 'BETA-2026', 'active', 1, 0),
(3, 'PostYourJobUK Super Admin', 'Platform Admin', 'admin@test.local', '+44 20 7946 0099', 'Platform Governance', '$2y$10$92IXUNpkjO0rOQ5byMi.Ye4oKoEa3Ro9llC/.og/at2.uheWG/igi', 'ADMIN-2026', 'active', 1, 1);

-- Synthetic Seed Jobs
-- Note: Job 102 ("Data Analyst") intentionally mentions "managers" in description to test AT13 scoped search!
INSERT INTO jobs (job_id, tenant_id, title, description, requirements, location, salary, employment_type, status, is_active) VALUES
(101, 1, 'Senior Site Project Manager', 'Lead civil infrastructure projects across North West UK with full safety governance and schedule oversight.', 'Minimum 5 years site management, CSCS Black Card, SMSTS, NEC4 contract administration.', 'Manchester, UK', '70000', 'full-time', 'active', 1),
(102, 1, 'Data Analyst', 'We are looking for a Data Analyst to turn company data into clear insights for managers and build Power BI dashboards.', 'Minimum 3 years SQL, Power BI, Python, and Excel reporting experience.', 'London, UK', '55000', 'full-time', 'active', 1),
(201, 2, 'Clinical Nurse Lead', 'Manage clinical governance and patient care pathways in our private healthcare clinic in Leeds.', 'Active NMC PIN registration, 4+ years acute clinical experience, safeguarding certification.', 'Leeds, UK', '48000', 'full-time', 'active', 1);

-- Synthetic Seed Applicants (Unsorted ai_score order to verify AT15 ranking DESC)
INSERT INTO applicants (applicant_id, tenant_id, job_id, name, email, phone, cv_storage_path, cv_filename, status, ai_score) VALUES
(1001, 1, 101, 'Candidate Low', 'cand_low@test.local', '+44 7700 900101', 'local:///var/www/html/uploads/cvs/cand_low.pdf', 'cand_low.pdf', 'reviewed', 62),
(1002, 1, 101, 'Candidate Top', 'cand_top@test.local', '+44 7700 900102', 'local:///var/www/html/uploads/cvs/cand_top.pdf', 'cand_top.pdf', 'reviewed', 94),
(1003, 1, 101, 'Candidate Mid', 'cand_mid@test.local', '+44 7700 900103', 'local:///var/www/html/uploads/cvs/cand_mid.pdf', 'cand_mid.pdf', 'reviewed', 78),
(2001, 2, 201, 'Beta Candidate', 'beta_cand@test.local', '+44 7700 900201', 'local:///var/www/html/uploads/cvs/beta_cand.pdf', 'beta_cand.pdf', 'reviewed', 88);

-- Synthetic News Article so /api/public/home does not trigger outbound RSS fetch
INSERT INTO news_articles (title, link, description, source_name, published_at) VALUES
('UK AI Recruitment Standards 2026', 'https://example.local/news/ai-standards', 'Overview of EU AI Act Annex III compliance in UK hiring platforms.', 'Test Wire', NOW());
