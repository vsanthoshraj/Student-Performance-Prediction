# 🛠️ Technology Stack & System Specifications

## 🧰 Core Stack Specifications

| Layer | Subsystem | Components & Details |
|---|---|---|
| **Design & Typography** | **Modern HIG & Glassmorphic UI** | System font hierarchy (`-apple-system`, `Inter`), ambient radial glows, glassmorphism (`backdrop-filter: blur(20px)`), high-contrast accessible palettes |
| **Frontend Portals** | HTML5, Vanilla CSS3, JS (ES6+) | **Staff Portal** (Port 3001) & **Student Portal** (Port 3002) with micro-interactions, spring transitions, and responsive tables |
| **Icons & Charts** | Lucide Icons, Chart.js 4.x | Lightweight SVG vector iconography, SGPA progression charts, dynamic risk donut charts |
| **Backend Framework** | Python 3.10+, Flask, Gunicorn | Modular WSGI REST API routing, JWT token authorization, and inter-service latency diagnostics |
| **Identity & Access (IAM)** | Centralized IAM Microservice | Port 5000: Role-based access control (RBAC), multi-format DOB password normalization, service tokens |
| **Database-per-Service** | MySQL 8.0 (with SQLite dev fallback) | 3 Isolated databases (`iam_db`, `staff_db`, `student_db`) with transactional ACID guarantees |
| **Data Ingestion** | Pandas, OpenPyXL | Multi-sheet marksheet ingestion, DOB extraction, automatic SGPA calculation, credit weighting |
| **AI Integration** | Google Gemini API | Context-grounded academic assistant with offline heuristic rule-engine fallback |
| **Email Dispatcher** | Python `smtplib`, `email.mime` | Configurable SSL/TLS SMTP automatic warning email notification engine |
| **Orchestration** | Docker, Docker Compose, NGINX | 9 segregated containers with NGINX API Gateway (Port 8080) reverse proxy |

---

## 📸 Presentation Layer Interfaces

| Staff Marks Workbench & Ingestion | Student Marksheet & Academic Dashboard |
|:---:|:---:|
| ![Marks Workbench](screenshots/marks_workbench.png) | ![Student Dashboard](screenshots/student_dashboard.png) |
| *Official multi-semester spreadsheet ingestion and SGPA computing* | *Student performance charts, GPA standing, and semester course tables* |

---

## 🏛️ Microservices Communication & Network Architecture

```mermaid
graph TD
    subgraph INGRESS["Ingress & Gateway Layer"]
        GW["NGINX Reverse Proxy (:8080)\ngateway/default.conf"]
    end

    subgraph PRESENTATION["Presentation Layer (Web Portals)"]
        SP_FE["Staff Portal Frontend (:3001)\nFlask + Jinja2 Templates"]
        ST_FE["Student Portal Frontend (:3002)\nFlask + Jinja2 Templates"]
    end

    subgraph APPLICATION["Core Application Services"]
        IAM_SVC["IAM Service (:5000)\nAuth & Token Provisioning"]
        STAFF_SVC["Staff Backend (:5001)\nRisk, Gemini AI, SMTP & Ingestion"]
        STUDENT_SVC["Student Backend (:5002)\nSemesters 1-8 Marksheets & CGPA"]
    end

    subgraph PERSISTENCE["Database-per-Service Persistence"]
        IAM_DB[("iam_db (:3307)\nMySQL 8.0")]
        STAFF_DB[("staff_db (:3308)\nMySQL 8.0")]
        STUDENT_DB[("student_db (:3309)\nMySQL 8.0")]
    end

    GW -->|/ & /management & /iam-students| SP_FE
    GW -->|/student| ST_FE
    GW -->|/iam/| IAM_SVC
    GW -->|/api/staff/| STAFF_SVC
    GW -->|/api/student/| STUDENT_SVC

    SP_FE -->|User Auth Verification| IAM_SVC
    SP_FE -->|Staff & Risk Operations| STAFF_SVC
    ST_FE -->|Student Auth Verification| IAM_SVC
    ST_FE -->|Fetch Semester Records| STUDENT_SVC

    STAFF_SVC <-->|Sync Marks & Students| STUDENT_SVC
    STAFF_SVC -->|Verify Machine JWT| IAM_SVC
    STUDENT_SVC -->|Verify Machine JWT| IAM_SVC
    STAFF_SVC -->|Auto-Provision Student IAM| IAM_SVC

    IAM_SVC --> IAM_DB
    STAFF_SVC --> STAFF_DB
    STUDENT_SVC --> STUDENT_DB

    classDef gwStyle fill:#fef3c7,stroke:#f59e0b,stroke-width:2px;
    classDef feStyle fill:#ecfdf5,stroke:#10b981,stroke-width:2px;
    classDef beStyle fill:#f5f3ff,stroke:#8b5cf6,stroke-width:2px;
    classDef dbStyle fill:#f1f5f9,stroke:#64748b,stroke-width:2px;

    class GW gwStyle;
    class SP_FE,ST_FE feStyle;
    class IAM_SVC,STAFF_SVC,STUDENT_SVC beStyle;
    class IAM_DB,STAFF_DB,STUDENT_DB dbStyle;
```

---

## 📂 Production Folder Structure

```
Student-Performance-Prediction/
├── database/                 # Database initialization SQL scripts
│   ├── iam_db/               # Centralized authentication & user schema (init.sql)
│   ├── staff_db/             # Staff master data, audit & email alert schema (init.sql)
│   └── student_db/           # Semesters 1-8 marks, summaries & student schema (init.sql)
├── docs/                     # System architecture & deployment documentation
│   ├── database_schema.md    # Database DDL, ER diagrams & schema documentation
│   ├── overview.md           # End-to-end system architecture & sequence workflows
│   ├── setup_guide.md        # Local development & Docker deployment instructions
│   ├── tech_stack.md         # Technology stack specifications & ADR
│   └── screenshots/          # High-resolution application screenshots
├── gateway/                  # NGINX API Gateway configuration
│   └── default.conf          # Port 8080 unified reverse proxy routes
├── services/                 # Decoupled Microservices Architecture
│   ├── iam-service/          # Port 5000: Centralized IAM, DOB Hashing & Token Service
│   ├── staff-backend/        # Port 5001: Staff API, Risk Evaluation & AI Assistant
│   ├── staff-frontend/       # Port 3001: Staff Web Portal (Dashboard, IAM, Marks)
│   ├── student-backend/      # Port 5002: Student Data, Semesters 1-8 & CGPA API
│   ├── student-frontend/     # Port 3002: Student Portal UI (Marksheet & Profile)
│   └── common/               # Shared utilities, JWT helpers & constants
├── tests/                    # 96 Automated Unit, API & Integration Tests
├── data/                     # Seed datasets, sample files & local SQLite stores
├── run_local.py              # Zero-dependency local runner (auto SQLite fallback)
├── docker-compose.yml        # Multi-container orchestration (9 services)
└── pytest.ini                # Pytest configuration
```

---

## 🔐 Student IAM & Authentication Architecture

### 1. Credentials Specification
- **Username**: Student Roll Number / University Register ID (e.g. `951323243001`).
- **Password**: Student Date of Birth (DOB) (e.g. `15-05-2005`).

### 2. Multi-Format DOB Normalization
The IAM service normalizes and validates hashes against multiple input variations so students are never locked out due to formatting conventions:
- `DD-MM-YYYY` (e.g., `15-05-2005`)
- `DD/MM/YYYY` (e.g., `15/05/2005`)
- `YYYY-MM-DD` (e.g., `2005-05-15`)
- Digits only `DDMMYYYY` (e.g., `15052005`)

### 3. Student IAM Governance Page (`/iam-students`)
Integrated directly into the Staff Portal:
- **Real-Time Health Ribbon**: Shows total registered students, active accounts, suspended accounts, and live IAM microservice ping latency.
- **Search & Filters**: Instant search by roll number or name, plus department and status filters.
- **Credential Lifecycle Actions**: Reset password to DOB or custom key, suspend/reactivate student portal access, and one-click bulk sync with the academic student registry.
- **Test Credentials Modal**: Real-time modal to verify student credentials without logging out.

---

## 🏛️ Architectural Decision Record (ADR): MySQL vs. MongoDB (NoSQL)

> **Decision**: **MySQL (Relational SQL)** is selected as the primary persistence engine for EduSense.

### Context & Comparison Analysis
When architecting an academic monitoring, marksheet calculation, and performance prediction platform, the choice between **Relational SQL (MySQL)** and **Document NoSQL (MongoDB)** was evaluated against five key domain criteria:

### 1. Data Model & Foreign Key Integrity
* **Application Reality**: Academic entities are strictly relational:
  $$\text{Department} \longrightarrow \text{Student} \longleftrightarrow \text{Semesters (1–8)} \longleftrightarrow \text{Subject Marks}$$
* **MySQL**: Enforces database-level Foreign Keys (`ON DELETE CASCADE`, `ON UPDATE CASCADE`) and Composite Unique constraints `(student_id, sem_no, subject_code)`. Orphaned marks or invalid subject codes are impossible at the storage layer.
* **MongoDB**: Lacks native declarative foreign key constraints across collections. Emulating relations with manual `$lookup` queries introduces data duplication and potential referential corruption.

### 2. ACID Transactions & Grade Computation Safety
* **Application Reality**: Marksheet uploads (60 students $\times$ 6 subjects = 360 rows) must either commit in their entirety or roll back completely. A partial write would cause students to receive inaccurate SGPA calculations and erroneous academic alerts.
* **MySQL**: Native, lightweight ACID transactions ensure that marksheet ingestion and CGPA recalculation are 100% atomic and isolated.
* **MongoDB**: Multi-document transactions require replica set configurations, add significant latency, and lack strict column data-type validation.

### 3. Analytical Queries & Reporting
* **Application Reality**: The Staff Dashboard and Risk Engine execute complex analytical queries across departments, years, and semesters:
  ```sql
  SELECT department, AVG(cgpa) as avg_cgpa, COUNT(*) as total_students
  FROM students
  WHERE status = 'At Risk'
  GROUP BY department;
  ```
* **MySQL**: Relational B-tree indexes execute these multi-table aggregations in under 2 milliseconds.
* **MongoDB**: Aggregations require complex, memory-heavy pipeline operations (`$unwind`, `$match`, `$group`).

### 4. Excel Spreadsheet Ingestion
* **Application Reality**: University examination cells provide data in tabular format (rows and columns).
* **MySQL**: Tabular Excel marksheets map 1-to-1 to relational SQL tables.

### 5. Resource Footprint & Operational Efficiency
* **MySQL**: Configured with a lean 64MB InnoDB buffer pool per service, operating smoothly even on budget cloud VPS instances.
* **MongoDB**: Default WiredTiger storage engine allocates 50% of available RAM minus 1GB, resulting in much higher memory requirements.

| Evaluation Metric | MySQL (Selected) ⭐ | MongoDB (NoSQL) | Rationale |
|---|---|---|---|
| **Data Structure** | Strict Relational Tables | Document / Nested BSON | Academic records, departments, and semesters are relational. |
| **ACID Integrity** | Atomic, Single-instance ACID | Multi-doc ACID requires replica sets | Guarantees marksheet calculations and uploads are atomic. |
| **Referential Integrity**| Enforced by Database Engine | Application-level manual checks | Prevents ghost records or mismatched subject marks. |
| **Analytical Reporting** | Standard SQL `JOIN` & `GROUP BY` | Multi-stage Aggregation Pipelines | Faster KPI dashboards and risk computations. |
| **Excel Ingestion** | 1:1 tabular mapping | Must transform rows into nested JSON | Direct mapping from university spreadsheet marksheets. |
| **Memory Footprint** | Low (~60–100MB per instance) | High (~500MB–1GB+ per instance) | Optimal for cost-effective deployment and containerization. |

---

## 🎨 UI/UX Design System & Principles

1. **Modern Typography**: System-native font stack with `-apple-system`, `Inter`, and SF Pro typography with clean letter-spacing.
2. **Glassmorphism & Surfaces**: Crisp `#FFFFFF` card surfaces against `#F8FAFC` slate canvas with backdrop blur (`backdrop-filter: blur(20px)`).
3. **High-Contrast Status Badges**:
   - Good Standing: System Green (`#10B981` / `#34C759`)
   - Warning Status: System Orange (`#F59E0B` / `#FF9500`)
   - At Risk: System Red (`#EF4444` / `#FF3B30`)
   - Operational Accent: Tech Blue (`#007AFF`) and Indigo (`#6366F1`)
4. **Fluid Micro-Animations**: Spring transitions (`cubic-bezier(0.16, 1, 0.3, 1)`) on interactive buttons, cards, demo chips, and drawer modals.
5. **Accessibility & Contrast**: WCAG 2.1 AA compliant color contrast ratios across all buttons, inputs, labels, and table cells.
6. **Polished Authenticated Header**: Displays the logged-in user's name cleanly alongside an accessible **Sign Out** button without redundant mock tags.
