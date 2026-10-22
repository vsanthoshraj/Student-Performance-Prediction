# 🚀 Complete Setup & Deployment Guide

This guide covers running the application locally via the zero-dependency Python runner, executing automated test suites, and deploying the multi-service architecture via Docker Compose.

---

## 🏗️ Architecture & Deployment Options

EduSense supports two deployment paradigms:

```
┌────────────────────────────────────────────────────────┐
│               1. LOCAL DEVELOPMENT RUNNER               │
│   • Single command: python3 run_local.py               │
│   • Automatic SQLite fallback (stores in data/*.sqlite) │
│   • No Docker, MySQL, or daemon services required      │
│   • Perfect for rapid frontend & logic iterations      │
└────────────────────────────────────────────────────────┘

┌────────────────────────────────────────────────────────┐
│               2. DOCKER COMPOSE MULTI-STACK            │
│   • Multi-container orchestration (9 services)         │
│   • Isolated MySQL 8.0 databases (:3307, :3308, :3309) │
│   • NGINX API Gateway reverse proxy on Port 8080       │
│   • Production-ready networking, volumes & healthchecks│
└────────────────────────────────────────────────────────┘
```

---

## 📸 Portal Authentication Interfaces

| Staff Portal Sign In | Student Portal Sign In |
|:---:|:---:|
| ![Staff Login](screenshots/staff_login.png) | ![Student Login](screenshots/student_login.png) |
| *Staff authentication via IAM service (admin / staff credentials)* | *Student authentication via Roll Number and Date of Birth (DOB)* |

---

## 1. Quick Start: Local Development Runner (No Docker Required)

EduSense includes a zero-dependency local runner that boots all 5 microservices simultaneously using Python with automatic SQLite database fallback (`data/*.sqlite`).

### Step 1: Virtual Environment Setup
```bash
# 1. Clone repository
git clone https://github.com/vsanthoshraj/Student-Performance-Prediction.git
cd Student-Performance-Prediction

# 2. Create and activate Python virtual environment
python3 -m venv venv
source venv/bin/activate

# 3. Install dependencies
pip install -r services/staff-backend/requirements.txt pytest
```

### Step 2: Launch All Microservices
```bash
python3 run_local.py
```

This starts:
- **IAM Service**: `http://localhost:5000` (SQLite fallback `data/iam.sqlite`)
- **Staff Backend**: `http://localhost:5001` (SQLite fallback `data/staff.sqlite`)
- **Student Backend**: `http://localhost:5002` (SQLite fallback `data/student.sqlite`)
- **Staff Web Portal**: `http://localhost:3001`
- **Student Web Portal**: `http://localhost:3002`

---

## 2. Production Deployment (Docker Compose + NGINX API Gateway)

Production deployment isolates each microservice and database into independent containers behind an NGINX reverse proxy.

### Step 1: Launch Containers
```bash
docker compose up -d --build
```

### Step 2: Verify Running Services
```bash
docker compose ps
```

All 9 containers will be initialized:
1. `edusense_nginx_gateway` (Port **8080**)
2. `edusense_iam_service` (Port **5000**)
3. `edusense_staff_backend` (Port **5001**)
4. `edusense_student_backend` (Port **5002**)
5. `edusense_staff_frontend` (Port **3001**)
6. `edusense_student_frontend` (Port **3002**)
7. `edusense_iam_db` (MySQL Port **3307**)
8. `edusense_staff_db` (MySQL Port **3308**)
9. `edusense_student_db` (MySQL Port **3309**)

---

## 3. Accessing Web Portals & Health Checks

### Unified Gateway Access (Port 8080)
- **Staff Portal**: `http://localhost:8080/`
- **Student Portal**: `http://localhost:8080/student`
- **Staff Backend API**: `http://localhost:8080/api/staff/`
- **Student Backend API**: `http://localhost:8080/api/student/`
- **IAM Service API**: `http://localhost:8080/iam/`

### Direct Service Ports
- **Staff Portal UI**: `http://localhost:3001`
- **Student Portal UI**: `http://localhost:3002`
- **IAM Service Health**: `http://localhost:5000/health`
- **Staff Backend Health**: `http://localhost:5001/health`
- **Student Backend Health**: `http://localhost:5002/health`

---

## 4. Default Login Credentials

| Role | Username | Password | Notes |
|---|---|---|---|
| **Staff / Administrator** | `admin` | `admin123` | Full access to marks upload, student directory, IAM governance, and settings |
| **Teaching Faculty** | `staff@college.edu` | `staff123` | Access to student marksheets, alerts, and analytics |
| **Teaching Faculty (Alt)** | `staff` | `staff123` | Quick shortcut login |
| **Student** | Student Roll No (e.g. `21ad001`) | Date of Birth (e.g. `15-05-2005`) | Supported DOB formats: `DD-MM-YYYY`, `DD/MM/YYYY`, `YYYY-MM-DD`, `DDMMYYYY` |

---

## 5. Running Automated Tests

Run the comprehensive unit, API, security, and integration test suite:

```bash
# Run all tests via virtual environment
./venv/bin/pytest tests/ -v
```

Expected output:
```
============================= 96 passed in 14.98s ==============================
```

Test coverage includes:
- **IAM Service**: PBKDF2 password hashing, DOB normalization variations, JWT issuance & verification, credential status toggling.
- **Staff Backend**: Excel parser, SGPA/CGPA credit calculations, heuristic risk engine, settings persistence.
- **Student Backend**: Semester 1–8 mark CRUD, advising records, student summaries.
- **Staff & Student Portals**: CSRF validation, template rendering, high-contrast layouts, auth session handling.
- **Integration**: Full academic lifecycle from spreadsheet upload to alert logging.

---

## 6. Troubleshooting & FAQs

### Q: Port 3306 or 8080 is already in use
- In Docker Compose, MySQL databases map to host ports `3307`, `3308`, and `3309` to avoid collision with local MySQL servers running on default port `3306`.
- If port `8080` is occupied, adjust the NGINX mapping in `docker-compose.yml` (e.g., `"8090:80"`).

### Q: How do I reset the local SQLite test databases?
- Stop `run_local.py` and remove SQLite files:
  ```bash
  rm data/*.sqlite
  ```
- Re-running `python3 run_local.py` automatically re-seeds default admin, staff, and initial master data.

### Q: How do I check container logs in Docker mode?
```bash
docker compose logs -f staff-backend
docker compose logs -f iam-service
```
