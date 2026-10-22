# 📘 Project Overview & System Architecture

## 🎯 Executive Summary

**EduSense** (AI Student Performance Monitoring & Master Data Management System) is an enterprise-grade academic analytics and governance platform architected for higher education institutions. Developed for the **Department of Artificial Intelligence and Data Science** at **Jayaraj Annapackiam C. S. I. College of Engineering**, the system automates student risk identification, 8-semester marksheet ingestion, faculty and departmental master data management, generative AI advisory queries, automated SMTP email dispatch, and centralized identity & access management (IAM).

---

## 📸 Visual Portal Interfaces

| Staff Performance Dashboard | Student IAM Governance Hub |
|:---:|:---:|
| ![Staff Dashboard](screenshots/staff_dashboard.png) | ![IAM Portal](screenshots/iam_portal.png) |
| *Real-time cohort distribution, academic risk category gauges, and action items* | *Live credential verification, DOB normalization testing, and account toggles* |

| Marks Workbench & Excel Hub | Student Marksheet & Academic Profile |
|:---:|:---:|
| ![Marks Workbench](screenshots/marks_workbench.png) | ![Student Dashboard](screenshots/student_dashboard.png) |
| *Official 8-semester marksheet ingestion, automatic credit calculation, and SGPA parsing* | *Glassmorphic student portal with semester tab navigation and CGPA tracking* |

---

## 🏛️ Comprehensive System Architecture Diagram

```mermaid
flowchart TB
    %% Client Tier
    subgraph CLIENT_TIER["🖥️ Client Tier (Browsers)"]
        FacultyClient["👨‍🏫 Faculty / HOD / Admin Browser"]
        StudentClient["🎓 Student Browser"]
    end

    %% Gateway Tier
    subgraph GATEWAY_TIER["🌐 Ingress & API Gateway"]
        NGINX["NGINX API Gateway\n(Port 8080 : 80)\ngateway/default.conf"]
    end

    FacultyClient -->|"HTTP :8080 /"| NGINX
    StudentClient -->|"HTTP :8080 /student"| NGINX

    %% Frontend Services
    subgraph FRONTEND_TIER["💻 Presentation Layer (Flask Web Portals)"]
        StaffWeb["Staff Web Portal\n(Port 3001 - Flask/Jinja2)\n• Management & Risk UI\n• Marksheet Workbench\n• IAM Governance (/iam-students)"]
        StudentWeb["Student Web Portal\n(Port 3002 - Flask/Jinja2)\n• Glassmorphic Marksheet Hub\n• Semesters 1-8 Navigator\n• CGPA & Attendance Gauges"]
    end

    NGINX -->|"proxy_pass /"| StaffWeb
    NGINX -->|"proxy_pass /student"| StudentWeb

    %% Backend Microservices
    subgraph BACKEND_TIER["⚙️ Application Layer (Core Microservices)"]
        IAM["IAM Service\n(Port 5000 - Flask REST)\n• Role-based Access Control\n• DOB Normalization & Hashing\n• JWT Token Issuance & Validation"]
        
        StaffAPI["Staff Backend\n(Port 5001 - Flask REST)\n• Excel Ingestion Engine\n• Heuristic Risk Classifier\n• Gemini AI Advisory Engine\n• SMTP Email Dispatcher"]
        
        StudentAPI["Student Backend\n(Port 5002 - Flask REST)\n• Semesters 1-8 Marksheets\n• SGPA/CGPA Calculation\n• Advising & Remedial Records"]
    end

    NGINX -->|"proxy_pass /iam/"| IAM
    NGINX -->|"proxy_pass /api/staff/"| StaffAPI
    NGINX -->|"proxy_pass /api/student/"| StudentAPI

    %% Inter-service Connections
    StaffWeb -->|"User Auth Verification"| IAM
    StaffWeb -->|"Staff Operations & Analytics"| StaffAPI
    StudentWeb -->|"Student Login & Session"| IAM
    StudentWeb -->|"Fetch Semester Marksheets"| StudentAPI

    StaffAPI <-->|"Sync Students & Marks"| StudentAPI
    StaffAPI -->|"Machine Token Verify"| IAM
    StudentAPI -->|"Machine Token Verify"| IAM
    StaffAPI -->|"Auto-Provision Student IAM"| IAM

    %% External Engines
    subgraph EXTERNAL_TIER["🧠 External Services & Integrations"]
        GeminiAI["Google Gemini AI API\n(Context-Grounded Academic RAG)"]
        SMTPServer["Institutional SMTP Server\n(SSL/TLS Parent & Mentor Alerts)"]
    end

    StaffAPI -->|"REST API / HTTPS"| GeminiAI
    StaffAPI -->|"SMTP / MIME"| SMTPServer

    %% Database Tier
    subgraph DB_TIER["🗄️ Persistence Layer (Database-per-Service)"]
        subgraph IAM_STORE["IAM Storage"]
            IAM_DB[("iam_db (MySQL :3307)\nFallback: data/iam.sqlite")]
        end
        subgraph STAFF_STORE["Staff Storage"]
            STAFF_DB[("staff_db (MySQL :3308)\nFallback: data/staff.sqlite")]
        end
        subgraph STUDENT_STORE["Student Storage"]
            STUDENT_DB[("student_db (MySQL :3309)\nFallback: data/student.sqlite")]
        end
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

    class FacultyClient,StudentClient clientStyle;
    class NGINX gatewayStyle;
    class StaffWeb,StudentWeb frontendStyle;
    class IAM,StaffAPI,StudentAPI backendStyle;
    class GeminiAI,SMTPServer externalStyle;
    class IAM_DB,STAFF_DB,STUDENT_DB dbStyle;
```

---

## 🔗 Inter-Service Connections & Data Flow Architecture

The architecture enforces strict segregation of concerns:

1. **Client Ingress & API Gateway (`gateway/default.conf`)**:
   - The NGINX reverse proxy receives all external traffic on port `8080`.
   - Web browser requests to `/` route to `staff-frontend:3001`.
   - Web browser requests to `/student` route to `student-frontend:3002`.
   - API calls to `/iam/`, `/api/staff/`, and `/api/student/` route directly to their respective backend microservices.

2. **Frontend-to-Backend REST Calls**:
   - Both frontends are lightweight Flask applications rendering server-side Jinja2 templates.
   - User authentication state is maintained via encrypted session cookies storing signed JWT tokens.
   - When users browse pages, the frontend queries backends passing `Authorization: Bearer <JWT>`.

3. **Backend-to-Backend Ingestion Sync**:
   - When faculty upload semester marksheets on `staff-frontend`, the file is parsed by `staff-backend`.
   - `staff-backend` calculates SGPA and credit weighting, then initiates an internal REST call to `student-backend` to atomically save student records.
   - Concurrently, `staff-backend` calls `iam-service` to provision/update student accounts using Roll Numbers and Date of Birth.

4. **Machine Authorization**:
   - Internal machine-to-machine API calls use static authorization tokens registered in the `service_tokens` table.

5. **AI RAG Queries**:
   - The Staff AI Chatbot forwards queries to `staff-backend`, which builds context from academic summaries and queries the **Google Gemini API**. If the external API is unreachable, an internal heuristic fallback answers questions locally.

---

## 🔄 Core System Workflows

### 1. Dual-Role Authentication & DOB Normalization Flow

```mermaid
sequenceDiagram
    autonumber
    actor User as User (Staff or Student)
    participant Gateway as NGINX (:8080)
    participant Frontend as Frontend Portal (:3001/:3002)
    participant IAM as IAM Service (:5000)
    participant IAMDB as iam_db (:3307)

    User->>Gateway: Submits Credentials (Username + Password/DOB)
    Gateway->>Frontend: Forwards POST /login
    Frontend->>IAM: POST /login {username, password}
    IAM->>IAMDB: Query user by username (or roll number)
    IAMDB-->>IAM: Returns user record & hashed credentials
    
    alt Student Authentication
        IAM->>IAM: Normalizes DOB across supported formats:<br/>(DD-MM-YYYY, DD/MM/YYYY, YYYY-MM-DD, DDMMYYYY)
        IAM->>IAM: Verifies PBKDF2 hash against formatted variations
    else Staff / Admin Authentication
        IAM->>IAM: Verifies standard PBKDF2 password hash
    end

    alt Authentication Succeeded
        IAM-->>Frontend: 200 OK + Signed JWT Token + User Metadata
        Frontend->>Frontend: Stores JWT & authenticated user in session
        Frontend-->>User: Redirects to Dashboard (Welcome message)
    else Authentication Failed
        IAM-->>Frontend: 401 Unauthorized ("Invalid credentials")
        Frontend-->>User: Renders error alert with helpful guidance
    end
```

---

### 2. Multi-Format Excel Markbook Ingestion & Provisioning Flow

```mermaid
sequenceDiagram
    autonumber
    actor Faculty as Faculty Member
    participant StaffUI as Staff Portal (:3001)
    participant StaffBack as Staff Backend (:5001)
    participant StudentBack as Student Backend (:5002)
    participant IAM as IAM Service (:5000)
    participant StudentDB as student_db (:3309)

    Faculty->>StaffUI: Uploads Official Marksheet (.xlsx/.xls)
    StaffUI->>StaffBack: POST /upload-excel (Multipart form-data)
    StaffBack->>StaffBack: Inspects sheets (IAT-REPORT, I1, I2, RUBRICS, or standard)
    StaffBack->>StaffBack: Computes Subject Totals, Earned Credits, and SGPA
    
    StaffBack->>StudentBack: POST /api/students/bulk-import
    StudentBack->>StudentDB: Atomic Transaction: Upsert student profile & semester marks
    StudentDB-->>StudentBack: Transaction Committed
    StudentBack-->>StaffBack: 200 OK (Processed count & student records)

    StaffBack->>IAM: POST /api/iam/sync-students (Sync extracted Roll No & DOB)
    IAM->>IAM: Normalizes DOBs and provisions student accounts
    IAM-->>StaffBack: 200 OK (Provisioned count)

    StaffBack-->>StaffUI: Ingestion Report (Students imported, SGPA calculated, IAM synced)
    StaffUI-->>Faculty: Displays Success Alert & Updated Marksheet Table
```

---

### 3. Early Warning Risk Classification & Alert Dispatch Flow

```mermaid
sequenceDiagram
    autonumber
    participant Engine as Heuristic Risk Engine (:5001)
    participant StudentDB as student_db (:3309)
    participant StaffDB as staff_db (:3308)
    participant Gemini as Google Gemini AI
    participant SMTP as SMTP Alert Dispatcher
    actor Parent as Parent / Faculty Advisor

    Engine->>StudentDB: Fetch student performance (Attendance %, Marks %, Arrears, SGPA)
    StudentDB-->>Engine: Returns cohort performance records
    Engine->>Engine: Evaluates composite multi-factor risk:
    Note over Engine: Critical Attendance (<75%)<br/>Multiple Arrears (>=2)<br/>Low Internal Marks (<50%)
    
    alt Status == 'At Risk'
        Engine->>StaffDB: Log risk evaluation event into alert_logs
        opt AI Advisory Enabled
            Engine->>Gemini: Query root-cause suggestions for academic deficit
            Gemini-->>Engine: Returns tailored remedial recommendations
        end
        Engine->>SMTP: Dispatches personalized warning email via SSL/TLS
        SMTP-->>Parent: Delivers Academic Risk Notice & Meeting Request
        Engine->>StaffDB: Update alert_logs (sent_status='Sent', sent_at=NOW())
    end
```

---

## 🎛️ Microservices Port & Protocol Matrix

| Service Name | Container Name | Port (Local / Container) | Protocol | Role & Primary Responsibility |
|---|---|---|---|---|
| **NGINX Gateway** | `edusense_nginx_gateway` | `8080 : 80` | HTTP | Reverse proxy, SSL termination ready, route segregation |
| **IAM Service** | `edusense_iam_service` | `5000 : 5000` | HTTP / JSON | Centralized auth, PBKDF2 hashing, JWT issuance & verification |
| **Staff Backend** | `edusense_staff_backend` | `5001 : 5001` | HTTP / JSON | Risk assessment, Excel parsing, Gemini AI RAG, SMTP mailer |
| **Student Backend** | `edusense_student_backend` | `5002 : 5002` | HTTP / JSON | Semester 1–8 marksheets, SGPA/CGPA calculations, advising records |
| **Staff Frontend** | `edusense_staff_frontend` | `3001 : 3001` | HTTP / HTML | Faculty & Admin UI, Student IAM Portal, Master Data CRUD |
| **Student Frontend** | `edusense_student_frontend` | `3002 : 3002` | HTTP / HTML | Student UI, dynamic semester switcher, performance gauges |
| **IAM Database** | `edusense_iam_db` | `3307 : 3306` | MySQL / ACID | User accounts, credentials, machine service tokens |
| **Staff Database** | `edusense_staff_db` | `3308 : 3306` | MySQL / ACID | Departments, faculty rosters, settings, alert & audit logs |
| **Student Database** | `edusense_student_db` | `3309 : 3306` | MySQL / ACID | Student profiles, semester marks, summaries, advising records |

---

## 🔑 Key Institutional Features

1. **Centralized Student Identity & Access Management (IAM)**:
   - Students authenticate using their **Roll Number** as username and **Date of Birth (DOB)** as password.
   - Fault-tolerant date format hashing handles `DD-MM-YYYY`, `DD/MM/YYYY`, `YYYY-MM-DD`, and `DDMMYYYY`.
   - Dedicated `/iam-students` page in the Staff Portal enables live credential testing, password resets, suspension toggling, and bulk synchronization.
2. **Multi-Format Excel Markbook Ingestion**:
   - Ingests official college markbooks (`I1`, `I2`, `I3`, `RUBRICS`, `IAT-REPORT`) and multi-subject marksheets with automatic credit weighting and SGPA calculation.
3. **Automated Early Warning & Risk Classification**:
   - Classifies students dynamically into **Good Standing**, **Warning Status**, and **At Risk** categories based on customizable thresholds.
4. **Master Data & Faculty Roster Manager**:
   - Full CRUD interface (`/management`) for academic departments, graduation years, faculty rosters, and mentor assignments.
5. **Context-Grounded Generative AI Assistant**:
   - Natural language queries against academic datasets powered by Google Gemini API with automatic offline heuristic fallback.
6. **Automated Parent & Mentor Email Alerts**:
   - Sends personalized academic alert notifications via configurable SSL/TLS SMTP servers.
7. **Apple-Inspired UI/UX Design System**:
   - High-contrast typography (`-apple-system`, `Inter`), subtle micro-animations, responsive SVG charts, and dark-ready glassmorphic surfaces.
