# 🎓 EduSense — AI Student Performance & Institutional Intelligence System

[![Python 3.10+](https://img.shields.io/badge/Python-3.10%2B-blue.svg?logo=python&logoColor=white)](https://www.python.org/)
[![Flask 3.x](https://img.shields.io/badge/Flask-3.x-black.svg?logo=flask&logoColor=white)](https://flask.palletsprojects.com/)
[![Docker Compose](https://img.shields.io/badge/Docker-Compose_v2-2496ED.svg?logo=docker&logoColor=white)](https://www.docker.com/)
[![MySQL 8.0](https://img.shields.io/badge/MySQL-8.0-4479A1.svg?logo=mysql&logoColor=white)](https://www.mysql.com/)
[![Pytest](https://img.shields.io/badge/Tests-96%20Passed%20(100%25)-success.svg?logo=pytest&logoColor=white)](https://docs.pytest.org/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **Enterprise Microservices Architecture with Centralized Student IAM, 8-Semester Marksheet Tracking, Generative AI Advisory & Automated Early-Warning Alerts**  
> Developed for the **Department of Artificial Intelligence & Data Science** at **Jayaraj Annapackiam C. S. I. College of Engineering**.

---

## 📸 System Interface Gallery

| Staff Performance Dashboard | Student IAM Governance Portal |
|:---:|:---:|
| ![Staff Dashboard](docs/screenshots/staff_dashboard.png) | ![IAM Governance](docs/screenshots/iam_portal.png) |
| *Cohort analytics, risk category gauges, and action items* | *Live credential verification, DOB normalization, and suspension toggles* |

| Marks Workbench & 8-Semester Ingestion | Student Marksheet & Academic Profile |
|:---:|:---:|
| ![Marks Workbench](docs/screenshots/marks_workbench.png) | ![Student Dashboard](docs/screenshots/student_dashboard.png) |
| *Official Excel markbook parsing, credit weighting, and SGPA calculation* | *Glassmorphic student portal with semester tab navigation and CGPA tracking* |

---

## 🏛️ Comprehensive Microservices Architecture

The system is decomposed into **5 independent microservices**, **3 isolated MySQL database containers**, and an **NGINX API Gateway** reverse proxy, operating under a strict **Database-per-Service** pattern with zero-dependency SQLite fallback for rapid local development.

```mermaid
flowchart TB
    %% Client Tier
    subgraph CLIENT_TIER["🖥️ Client Tier (Browsers)"]
        FacultyBrowser["👨‍🏫 Faculty / HOD / Admin Browser"]
        StudentBrowser["🎓 Student Browser"]
    end

    %% Gateway Tier
    subgraph GATEWAY_TIER["🌐 Ingress & API Gateway"]
        NGINX["NGINX Reverse Proxy\n(Port 8080 : 80)\ngateway/default.conf"]
    end

    FacultyBrowser -->|"HTTP /"| NGINX
    StudentBrowser -->|"HTTP /student"| NGINX

    %% Frontend Tier
    subgraph FRONTEND_TIER["💻 Presentation Layer (Flask Web Portals)"]
        StaffWeb["Staff Web Portal\n(Port 3001)\n• Management & Risk UI\n• 8-Sem Marksheet Upload\n• Student IAM Portal"]
        StudentWeb["Student Web Portal\n(Port 3002)\n• Glassmorphic UI\n• Semester Marks Tabs\n• CGPA & Attendance Gauges"]
    end

    NGINX -->|"proxy_pass /"| StaffWeb
    NGINX -->|"proxy_pass /student"| StudentWeb

    %% Core Application Tier
    subgraph BACKEND_TIER["⚙️ Application Tier (Decoupled Microservices)"]
        IAM["IAM Service\n(Port 5000)\n• Role-Based Access Control\n• DOB Password Normalization\n• PBKDF2 Hashing & JWT Issuance"]
        
        StaffAPI["Staff Backend\n(Port 5001)\n• Excel Markbook Parser\n• Heuristic Risk Classifier\n• Gemini AI Advisory Engine\n• SMTP Email Dispatcher"]
        
        StudentAPI["Student Backend\n(Port 5002)\n• Semesters 1-8 Marksheets\n• SGPA/CGPA Credit Engine\n• Student Advising Records"]
    end

    NGINX -->|"proxy_pass /iam/"| IAM
    NGINX -->|"proxy_pass /api/staff/"| StaffAPI
    NGINX -->|"proxy_pass /api/student/"| StudentAPI

    %% Inter-Service Communication
    StaffWeb -->|"Auth Verification"| IAM
    StaffWeb -->|"Staff Operations & Analytics"| StaffAPI
    StudentWeb -->|"Student Login & Session"| IAM
    StudentWeb -->|"Fetch Semester Marksheets"| StudentAPI

    StaffAPI <-->|"Sync Students & Marks"| StudentAPI
    StaffAPI -->|"Machine Token Check"| IAM
    StudentAPI -->|"Machine Token Check"| IAM
    StaffAPI -->|"Auto-Provision Student IAM"| IAM

    %% External Tier
    subgraph EXTERNAL_TIER["🧠 External Cloud & Infrastructure"]
        GeminiAI["Google Gemini API\n(Context-Grounded Advisory RAG)"]
        SMTPServer["Institutional SMTP Server\n(SSL/TLS Warning Dispatch)"]
    end

    StaffAPI -->|"REST / HTTPS"| GeminiAI
    StaffAPI -->|"SMTP / TLS"| SMTPServer

    %% Database Tier
    subgraph DB_TIER["🗄️ Persistence Tier (Database-per-Service)"]
        IAM_DB[("iam_db (MySQL :3307)\nFallback: data/iam.sqlite")]
        STAFF_DB[("staff_db (MySQL :3308)\nFallback: data/staff.sqlite")]
        STUDENT_DB[("student_db (MySQL :3309)\nFallback: data/student.sqlite")]
    end

    IAM -->|"PyMySQL / ACID"| IAM_DB
    StaffAPI -->|"PyMySQL / ACID"| STAFF_DB
    StudentAPI -->|"PyMySQL / ACID"| STUDENT_DB

    %% Styling
    classDef clientStyle fill:#eff6ff,stroke:#3b82f6,stroke-width:2px;
    classDef gatewayStyle fill:#fef3c7,stroke:#f59e0b,stroke-width:2px;
    classDef frontendStyle fill:#ecfdf5,stroke:#10b981,stroke-width:2px;
    classDef backendStyle fill:#f5f3ff,stroke:#8b5cf6,stroke-width:2px;
    classDef externalStyle fill:#fdf2f8,stroke:#ec4899,stroke-width:2px;
    classDef dbStyle fill:#f1f5f9,stroke:#64748b,stroke-width:2px;

    class FacultyBrowser,StudentBrowser clientStyle;
    class NGINX gatewayStyle;
    class StaffWeb,StudentWeb frontendStyle;
    class IAM,StaffAPI,StudentAPI backendStyle;
    class GeminiAI,SMTPServer externalStyle;
    class IAM_DB,STAFF_DB,STUDENT_DB dbStyle;
```

---

## 🔗 Microservice Responsibilities & Inter-Service Connections

| Service | Port (Host:Container) | Database | Primary Connections & Responsibilities |
|---|---|---|---|
| **NGINX Gateway** | `8080 : 80` | None | Unified ingress entrypoint. Routes `/` to Staff Portal, `/student` to Student Portal, `/iam/` to IAM, `/api/staff/` to Staff Backend, and `/api/student/` to Student Backend. |
| **IAM Service** | `5000 : 5000` | `iam_db` (`:3307`) | Central authentication authority. Manages PBKDF2 password hashing, multi-format DOB validation (`DD-MM-YYYY`, `DD/MM/YYYY`, `YYYY-MM-DD`, `DDMMYYYY`), and JWT token signing. |
| **Staff Backend** | `5001 : 5001` | `staff_db` (`:3308`) | Core business engine. Parses Excel markbooks (IAT, Rubrics, End-Sem), evaluates multi-factor risk classifications, interfaces with Google Gemini AI for root-cause queries, and dispatches automated parent alerts via SMTP. |
| **Student Backend** | `5002 : 5002` | `student_db` (`:3309`) | Academic data authority. Stores student demographic profiles, semester 1–8 subject marks, calculates SGPA and cumulative CGPA, and manages faculty advising records. |
| **Staff Frontend** | `3001 : 3001` | Session | Web portal for faculty and administrators. Features interactive performance dashboards, student directory, 8-semester mark upload hub, live Student IAM governance, and master data CRUD. |
| **Student Frontend** | `3002 : 3002` | Session | Glassmorphic web portal for students. Allows authenticated students to view their semester marksheet, GPA progression, and attendance standing without seeing internal staff risk tags. |

### How Services Communicate
1. **Frontend to IAM (`POST /login`)**: When a staff or student logs in, the frontend proxies credentials to the IAM Service. If authenticated, IAM returns a signed JWT token and session user metadata.
2. **Frontend to Backends (`Bearer <JWT>`)**: Protected dashboard views call their corresponding backend REST APIs passing the user's session token.
3. **Staff Backend to Student Backend (`REST Sync`)**: When staff upload an Excel marksheet, the Staff Backend parses the rows and makes an internal machine-authenticated REST call to the Student Backend to atomically upsert the records.
4. **Staff Backend to IAM Service (`Auto-Provisioning`)**: On student ingestion, the Staff Backend notifies the IAM Service to provision student authentication credentials (Username = Roll Number, Password = Normalized DOB) in real-time.
5. **Machine-to-Machine Authorization**: Inter-service communication is protected by static service bearer tokens validated against the `service_tokens` table.

---

## 🛠️ Technology Stack Specifications

| Technology | Category | Role in System | Key Rationale |
|---|---|---|---|
| **Python 3.10+** | Language | Backend & Services | Fast development, rich data manipulation ecosystem, mature math and typing features. |
| **Flask 3.x** | Web Framework | Microservices REST APIs | Lightweight, unopinionated microservice architecture with rapid routing and WSGI compliance. |
| **Gunicorn 26.x** | WSGI Server | Production Application Server | Pre-fork worker model for high-concurrency request handling in Docker containers. |
| **NGINX 1.25 Alpine** | Reverse Proxy | API Gateway | High-performance reverse proxy, low memory footprint (~10MB), unified port 8080 entrypoint. |
| **MySQL 8.0** | Relational Database | Production Storage | Strict ACID transactions, foreign keys with cascade constraints, fast multi-table aggregations. |
| **SQLite 3** | Dev Fallback Database | Local Runner Mode | Zero-dependency local execution (`run_local.py`) without requiring Docker or MySQL daemons. |
| **Pandas & OpenPyXL** | Data Ingestion | Excel Processing | High-speed parsing of complex multi-sheet institutional marksheets (`.xlsx`, `.xls`). |
| **Google Gemini API** | Artificial Intelligence | Generative AI Advisory | Context-grounded RAG analysis of student performance with offline heuristic fallback. |
| **smtplib & email.mime** | Notification | Email Alert Dispatcher | Native Python SSL/TLS email notification engine for automated warning notices. |
| **HTML5 & Vanilla CSS3** | Presentation | User Interface | Custom Apple-inspired design system with CSS custom properties, glassmorphism, and zero JS build steps. |
| **Lucide Icons** | Visual Iconography | Icon System | Lightweight SVG iconography matching modern enterprise design aesthetics. |
| **Chart.js 4.x** | Data Visualization | Analytics Charts | Responsive canvas charts for SGPA semester progression and risk distribution donuts. |
| **Pytest 9.x** | Testing Framework | Automated Quality Assurance | Comprehensive unit and integration test suite (96 tests, 100% pass rate). |

---

## 🗄️ Database Architecture & Storage Models

The system implements a **Database-per-Service** design to enforce microservice isolation:

```
┌─────────────────────────────────┐   ┌───────────────────────────────────┐   ┌───────────────────────────────────┐
│        iam_db (MySQL :3307)     │   │       staff_db (MySQL :3308)      │   │      student_db (MySQL :3309)     │
├─────────────────────────────────┤   ├───────────────────────────────────┤   ├───────────────────────────────────┤
│ • users                         │   │ • staffs                          │   │ • students                        │
│ • service_tokens                │   │ • departments                     │   │ • student_sem_marks               │
│                                 │   │ • academic_years                  │   │ • student_sem_summary             │
│                                 │   │ • settings                        │   │ • student_advising_records        │
│                                 │   │ • alert_logs                      │   │                                   │
│                                 │   │ • staff_student_mentorship        │   │                                   │
│                                 │   │ • staff_audit_logs                │   │                                   │
└─────────────────────────────────┘   └───────────────────────────────────┘   └───────────────────────────────────┘
```

> **Detailed Schemas & ER Diagram**: Refer to [docs/database_schema.md](docs/database_schema.md) for complete SQL DDL definitions, primary/foreign keys, and composite indexes.

---

## 🚀 Quick Setup & Deployment Guide

### Option 1: Local Development Runner (No Docker or MySQL Required)
Launch all 5 microservices simultaneously using Python with automatic SQLite fallback (`data/*.sqlite`):

```bash
# 1. Clone repository
git clone https://github.com/vsanthoshraj/Student-Performance-Prediction.git
cd Student-Performance-Prediction

# 2. Set up virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r services/staff-backend/requirements.txt pytest

# 4. Run local orchestrator
python3 run_local.py
```

Immediate service endpoints:
- **Staff Portal**: [http://localhost:3001](http://localhost:3001)
- **Student Portal**: [http://localhost:3002](http://localhost:3002)
- **IAM Service**: [http://localhost:5000/health](http://localhost:5000/health)
- **Staff Backend**: [http://localhost:5001/health](http://localhost:5001/health)
- **Student Backend**: [http://localhost:5002/health](http://localhost:5002/health)

---

### Option 2: Production Multi-Container Deployment (Docker Compose)
Deploy all 9 segregated containers with MySQL 8.0 databases and NGINX reverse proxy:

```bash
docker compose up -d --build
```

Unified gateway access on **Port 8080**:
- **Staff Web Portal**: [http://localhost:8080/](http://localhost:8080/)
- **Student Web Portal**: [http://localhost:8080/student](http://localhost:8080/student)
- **IAM Health Check**: [http://localhost:8080/iam/health](http://localhost:8080/iam/health)
- **Staff Backend Health**: [http://localhost:8080/api/staff/health](http://localhost:8080/api/staff/health)
- **Student Backend Health**: [http://localhost:8080/api/student/health](http://localhost:8080/api/student/health)

Direct database access (DBeaver / MySQL Workbench):
- **IAM Database**: `localhost:3307` (`iam_db`, user: `root`, pass: `root123`)
- **Staff Database**: `localhost:3308` (`staff_db`, user: `root`, pass: `root123`)
- **Student Database**: `localhost:3309` (`student_db`, user: `root`, pass: `root123`)

---

## 🔐 Default Login Credentials

| Portal | Username / ID | Password | Role | Access Scope |
|---|---|---|---|---|
| **Staff Portal** | `admin` | `admin123` | `admin` | System settings, student IAM management, faculty master data |
| **Staff Portal** | `staff@college.edu` | `staff123` | `staff` | Marksheet workbench, student directory, risk analytics |
| **Staff Portal** | `staff` | `staff123` | `staff` | Quick login alias for faculty mentors |
| **Student Portal** | Roll Number (e.g. `21ad001`) | Date of Birth (e.g. `15-05-2005`) | `student` | Personal marksheet records, SGPA progression, attendance status |

> **Student Credential Format Support**: Students log in using their **Roll Number** and **Date of Birth (DOB)**. The system normalizes and accepts all common formats: `DD-MM-YYYY` (e.g., `15-05-2005`), `DD/MM/YYYY` (e.g., `15/05/2005`), `YYYY-MM-DD` (e.g., `2005-05-15`), and digits `DDMMYYYY` (e.g., `15052005`).

---

## 🧪 Automated Testing Suite

The repository includes a comprehensive 96-test automated test suite covering authentication, date parsing, Excel calculations, security headers, CSRF tokens, and frontend views:

```bash
# Execute complete test suite
./venv/bin/pytest tests/ -v
```

```
============================== 96 passed in 14.98s ==============================
```

Test breakdown:
- **IAM Service (`test_iam_service.py`, `test_student_iam_portal.py`)**: 16 tests verifying PBKDF2 hashing, DOB normalization, token verification, and suspension toggles.
- **Staff API & Ingestion (`test_staff_api.py`, `test_excel_service.py`, `test_risk_service.py`)**: 22 tests verifying Excel parsing, SGPA calculation, and risk thresholds.
- **Student API (`test_student_api.py`, `test_database_student.py`)**: 20 tests verifying mark calculations, student profiles, and advising records.
- **Frontend Portals (`test_staff_frontend.py`, `test_student_frontend.py`)**: 28 tests verifying CSRF protection, template rendering, and session isolation.
- **Integration Lifecycles (`test_integration.py`)**: 10 tests verifying full end-to-end workflows from spreadsheet upload to alert generation.

---

## 📚 In-Depth Documentation Index

| Guide | Description |
|---|---|
| [📘 System Overview & Architecture](docs/overview.md) | High-level system architecture, ASCII topology, and sequence diagrams for auth, ingestion, and risk alerting. |
| [🛠️ Tech Stack & ADR Specifications](docs/tech_stack.md) | In-depth microservices communication graph, Architectural Decision Record (MySQL vs. MongoDB), and design tokens. |
| [🗄️ Database Schemas & ER Diagram](docs/database_schema.md) | Complete Entity-Relationship (ER) diagram, table schemas, and indexing strategies. |
| [🚀 Setup & Deployment Guide](docs/setup_guide.md) | Complete step-by-step instructions for local runner, Docker Compose, environment variables, and troubleshooting. |
| [☁️ AWS EC2 Deployment Guide](docs/ec2_docker_compose_setup.md) | Practical walkthrough for testing and deploying EduSense on AWS EC2 with Docker Compose and pre-built images. |

---

## 📄 License
This project is licensed under the MIT License — see the [LICENSE](LICENSE) file for details.
