# 🗄️ Database Architecture & DDL Schemas

## 🛡️ Multi-Engine Persistent Storage Architecture

EduSense implements a **Database-per-Service** architectural pattern with 3 isolated schemas to ensure domain boundaries and fault isolation. Each microservice includes an automatic storage abstraction with seamless **SQLite fallback** (`data/*.sqlite`) for zero-dependency local development and testing.

```
┌─────────────────────────────────┐   ┌───────────────────────────────────┐   ┌───────────────────────────────────┐
│       iam-service (:5000)       │   │       staff-backend (:5001)       │   │      student-backend (:5002)      │
└────────────────┬────────────────┘   └─────────────────┬─────────────────┘   └─────────────────┬─────────────────┘
                 │                                      │                                       │
                 ▼                                      ▼                                       ▼
┌─────────────────────────────────┐   ┌───────────────────────────────────┐   ┌───────────────────────────────────┐
│        iam_db (MySQL :3307)     │   │       staff_db (MySQL :3308)      │   │      student_db (MySQL :3309)     │
│   (Fallback: data/iam.sqlite)   │   │   (Fallback: data/staff.sqlite)   │   │  (Fallback: data/student.sqlite)  │
└─────────────────────────────────┘   └───────────────────────────────────┘   └───────────────────────────────────┘
```

---

## 📸 Master Data & Database Management Interface

![Master Data Configuration](screenshots/master_data.png)  
*Institutional master data configuration interface for faculty teaching rosters, academic departments, and cohort batches.*

---

## 📊 Comprehensive Entity-Relationship (ER) Diagram

```mermaid
erDiagram
    %% IAM DB
    users ||--o{ service_tokens : "authenticates"
    users {
        int id PK
        varchar username UK "Roll No or staff email"
        varchar password_hash "PBKDF2 hash"
        varchar role "admin | staff | student"
        varchar name
        varchar email UK
        varchar student_id "Roll number mapping"
        tinyint is_active "1=Active 0=Suspended"
        timestamp created_at
        timestamp updated_at
    }

    service_tokens {
        int id PK
        varchar service_name UK
        varchar token_hash
        tinyint is_active
        timestamp created_at
    }

    %% STAFF DB
    departments ||--o{ staffs : "employs"
    staffs ||--o{ staff_student_mentorship : "advises"
    academic_years ||--o{ staff_student_mentorship : "academic cohort"

    staffs {
        int id PK
        varchar name
        varchar designation
        varchar department FK
        varchar email UK
        varchar phone
        varchar role "Faculty Advisor | HOD"
        tinyint is_active
        timestamp created_at
    }

    departments {
        int id PK
        varchar name UK
        varchar code UK
        varchar hod
        varchar email
        timestamp created_at
    }

    academic_years {
        int id PK
        varchar year_name UK
        varchar batch
        tinyint is_active
        timestamp created_at
    }

    settings {
        varchar setting_key PK
        text setting_value
        varchar description
        timestamp updated_at
    }

    alert_logs {
        int id PK
        varchar student_id "Roll Number"
        varchar email
        varchar alert_type
        varchar risk_status
        text message
        varchar sent_status
        timestamp sent_at
    }

    staff_student_mentorship {
        int id PK
        int staff_id FK
        varchar student_id "Roll Number"
        varchar academic_year
        text notes
        varchar status "Active | Completed"
        timestamp assigned_at
    }

    staff_audit_logs {
        int id PK
        varchar staff_email
        varchar action
        varchar entity_type
        varchar entity_id
        text details
        timestamp created_at
    }

    %% STUDENT DB
    students ||--o{ student_sem_marks : "earns"
    students ||--o{ student_sem_summary : "evaluates"
    students ||--o{ student_advising_records : "assigned to"

    students {
        int id PK
        varchar student_id UK "Roll Number"
        varchar name
        varchar dob "DOB for auth"
        varchar email UK
        varchar department
        varchar year
        varchar batch
        varchar phone
        float attendance
        float marks
        float assignment
        float cgpa
        varchar status "Good | Warning | At Risk"
        timestamp created_at
    }

    student_sem_marks {
        int id PK
        varchar student_id FK
        int sem_no "Semester 1-8"
        varchar subject_code
        varchar subject_name
        float internal_marks
        float external_marks
        float total_marks
        varchar grade
        int grade_points
        float attendance
        int credits
        timestamp created_at
    }

    student_sem_summary {
        int id PK
        varchar student_id FK
        int sem_no "Semester 1-8"
        int total_credits
        int earned_credits
        float total_marks
        float avg_marks
        float sgpa
        float attendance
        int arrear_count
        varchar status "Pass | Reappear"
        timestamp created_at
    }

    student_advising_records {
        int id PK
        varchar student_id FK
        int advised_by_staff_id
        text advising_notes
        text action_plan
        date target_date
        varchar status "Open | Resolved"
        timestamp created_at
    }
```

---

## 📋 Schemas & Table Definitions

### 1. Centralized Identity Schema (`iam_db`)
Located at `database/iam_db/init.sql`. Handles authentication, student credential provisioning, password hashing, and token governance.

```sql
-- Users & Credentials
CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(100) UNIQUE NOT NULL,      -- Staff username or Student Roll Number
    password_hash VARCHAR(255) NOT NULL,        -- SHA-256 / PBKDF2 hash of password/DOB
    role VARCHAR(20) NOT NULL,                  -- 'admin', 'staff', 'student'
    name VARCHAR(100) NOT NULL,
    email VARCHAR(100) UNIQUE NOT NULL,
    student_id VARCHAR(50) DEFAULT NULL,        -- Maps to student roll number
    is_active TINYINT(1) DEFAULT 1,             -- 1 = Active, 0 = Suspended
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_user_student (student_id),
    INDEX idx_user_role (role)
);

-- Inter-Service Machine Tokens
CREATE TABLE IF NOT EXISTS service_tokens (
    id INT AUTO_INCREMENT PRIMARY KEY,
    service_name VARCHAR(100) UNIQUE NOT NULL,
    token_hash VARCHAR(255) NOT NULL,
    is_active TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);
```

---

### 2. Staff Management Schema (`staff_db`)
Located at `database/staff_db/init.sql`. Handles institutional master data, academic departments, faculty rosters, mentor assignments, and audit trails.

```sql
-- Academic Departments
CREATE TABLE IF NOT EXISTS departments (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL UNIQUE,
    code VARCHAR(20) NOT NULL UNIQUE,
    hod VARCHAR(100) NOT NULL,
    email VARCHAR(100) DEFAULT '',
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Academic Years / Cohort Batches
CREATE TABLE IF NOT EXISTS academic_years (
    id INT AUTO_INCREMENT PRIMARY KEY,
    year_name VARCHAR(100) NOT NULL UNIQUE,
    batch VARCHAR(50) NOT NULL,
    is_active TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- Faculty Teaching Roster
CREATE TABLE IF NOT EXISTS staffs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    designation VARCHAR(100) NOT NULL,
    department VARCHAR(100) NOT NULL,
    email VARCHAR(100) NOT NULL UNIQUE,
    phone VARCHAR(30) DEFAULT '',
    role VARCHAR(50) DEFAULT 'Faculty Advisor',
    is_active TINYINT(1) DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_staff_dept (department),
    INDEX idx_staff_email (email)
);

-- System Settings & Configuration (Risk Thresholds, SMTP, Gemini API)
CREATE TABLE IF NOT EXISTS settings (
    setting_key VARCHAR(50) PRIMARY KEY,
    setting_value TEXT,
    description VARCHAR(255) DEFAULT NULL,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
);

-- Alert & Notification Logs
CREATE TABLE IF NOT EXISTS alert_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(50) NOT NULL,
    email VARCHAR(100) NOT NULL,
    alert_type VARCHAR(50) DEFAULT 'Academic Risk Warning',
    risk_status VARCHAR(20) DEFAULT 'At Risk',
    message TEXT NOT NULL,
    sent_status VARCHAR(20) DEFAULT 'Sent',
    sent_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_alert_student (student_id),
    INDEX idx_alert_sent (sent_at)
);

-- Staff-Student Mentorship Allocations
CREATE TABLE IF NOT EXISTS staff_student_mentorship (
    id INT AUTO_INCREMENT PRIMARY KEY,
    staff_id INT NOT NULL,
    student_id VARCHAR(50) NOT NULL,
    academic_year VARCHAR(50) NOT NULL DEFAULT '2026-2030',
    notes TEXT DEFAULT NULL,
    status VARCHAR(20) DEFAULT 'Active', -- 'Active', 'Completed', 'Escalated'
    assigned_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY unique_mentorship (staff_id, student_id),
    INDEX idx_mentor_staff (staff_id),
    INDEX idx_mentor_student (student_id)
);

-- Staff Administrative Audit Logs
CREATE TABLE IF NOT EXISTS staff_audit_logs (
    id INT AUTO_INCREMENT PRIMARY KEY,
    staff_email VARCHAR(100) NOT NULL,
    action VARCHAR(100) NOT NULL,
    entity_type VARCHAR(50) NOT NULL,
    entity_id VARCHAR(100) DEFAULT NULL,
    details TEXT DEFAULT NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_audit_email (staff_email),
    INDEX idx_audit_action (action)
);
```

---

### 3. Student Marksheet & Academic Records Schema (`student_db`)
Located at `database/student_db/init.sql`. Stores student profiles, Date of Birth (DOB), semesters 1–8 course breakdowns, SGPA/CGPA calculations, and advising records.

```sql
-- Student Profile Master Record
CREATE TABLE IF NOT EXISTS students (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(50) UNIQUE NOT NULL,      -- University Roll Number
    name VARCHAR(100) NOT NULL,
    dob VARCHAR(20) DEFAULT '',                  -- Normalized DOB (Default auth password)
    email VARCHAR(100) NOT NULL UNIQUE,
    department VARCHAR(100) NOT NULL,
    year VARCHAR(50) NOT NULL,
    batch VARCHAR(50) DEFAULT '',
    phone VARCHAR(30) DEFAULT '',
    attendance FLOAT DEFAULT 0.0,
    marks FLOAT DEFAULT 0.0,
    assignment FLOAT DEFAULT 0.0,
    cgpa FLOAT DEFAULT 0.0,
    status VARCHAR(20) DEFAULT 'Good',          -- 'Good', 'Warning', 'At Risk', 'Critical'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX idx_student_dept (department),
    INDEX idx_student_status (status)
);

-- Semester-Wise Subject Marks (Semesters 1 to 8)
CREATE TABLE IF NOT EXISTS student_sem_marks (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(50) NOT NULL,
    sem_no INT NOT NULL,                         -- 1 to 8
    subject_code VARCHAR(50) NOT NULL,
    subject_name VARCHAR(150) NOT NULL,
    internal_marks FLOAT DEFAULT 0.0,
    external_marks FLOAT DEFAULT 0.0,
    total_marks FLOAT DEFAULT 0.0,
    grade VARCHAR(10) DEFAULT 'P',
    grade_points INT DEFAULT 0,
    attendance FLOAT DEFAULT 0.0,
    credits INT DEFAULT 3,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY student_sem_sub (student_id, sem_no, subject_code),
    INDEX idx_marks_student_sem (student_id, sem_no)
);

-- Semester Summary & SGPA Aggregations
CREATE TABLE IF NOT EXISTS student_sem_summary (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(50) NOT NULL,
    sem_no INT NOT NULL,                         -- 1 to 8
    total_credits INT DEFAULT 20,
    earned_credits INT DEFAULT 20,
    total_marks FLOAT DEFAULT 0.0,
    avg_marks FLOAT DEFAULT 0.0,
    sgpa FLOAT DEFAULT 0.0,
    attendance FLOAT DEFAULT 0.0,
    arrear_count INT DEFAULT 0,
    status VARCHAR(20) DEFAULT 'Pass',          -- 'Pass' | 'Reappear'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY student_sem (student_id, sem_no),
    INDEX idx_summary_student (student_id)
);

-- Student Advising & Remedial Action Plans
CREATE TABLE IF NOT EXISTS student_advising_records (
    id INT AUTO_INCREMENT PRIMARY KEY,
    student_id VARCHAR(50) NOT NULL,
    advised_by_staff_id INT DEFAULT NULL,
    advising_notes TEXT NOT NULL,
    action_plan TEXT DEFAULT NULL,
    target_date DATE DEFAULT NULL,
    status VARCHAR(20) DEFAULT 'Open',          -- 'Open', 'In Progress', 'Resolved'
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX idx_advising_student (student_id)
);
```
