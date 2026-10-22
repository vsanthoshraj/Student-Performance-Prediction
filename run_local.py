"""
Local Multi-Service Development Runner for EduSense.
Launches all microservices in local development mode without requiring Docker.
"""

import os
import sys
import subprocess
import time
import signal

SERVICES = [
    {"name": "IAM Service", "dir": "services/iam-service", "port": 5000},
    {"name": "Staff Backend", "dir": "services/staff-backend", "port": 5001},
    {"name": "Student Backend", "dir": "services/student-backend", "port": 5002},
    {"name": "Staff Frontend", "dir": "services/staff-frontend", "port": 3001},
    {"name": "Student Frontend", "dir": "services/student-frontend", "port": 3002},
]

processes = []

def signal_handler(sig, frame):
    print("\nShutting down all EduSense microservices...")
    for p in processes:
        p.terminate()
    sys.exit(0)

def main():
    signal.signal(signal.SIGINT, signal_handler)
    python_exe = sys.executable

    print("=" * 65)
    print("  EduSense Academic Intelligence - Local Development Runner")
    print("=" * 65)

    base_dir = os.path.dirname(os.path.abspath(__file__))
    os.makedirs(os.path.join(base_dir, 'data'), exist_ok=True)

    for s in SERVICES:
        s_dir = os.path.join(base_dir, s["dir"])
        env = os.environ.copy()
        env["PORT"] = str(s["port"])
        env["PYTHONPATH"] = f"{os.path.join(base_dir, 'services', 'common')}:{s_dir}"
        env["STAFF_DB_ENGINE"] = "sqlite"
        env["STUDENT_DB_ENGINE"] = "sqlite"
        env["IAM_DB_ENGINE"] = "sqlite"
        env["STAFF_SQLITE_PATH"] = os.path.join(base_dir, 'data', 'staff.sqlite')
        env["STUDENT_SQLITE_PATH"] = os.path.join(base_dir, 'data', 'student.sqlite')
        env["IAM_SQLITE_PATH"] = os.path.join(base_dir, 'data', 'iam.sqlite')
        env["IAM_SERVICE_URL"] = "http://127.0.0.1:5000"
        env["STAFF_BACKEND_URL"] = "http://127.0.0.1:5001"
        env["STUDENT_BACKEND_URL"] = "http://127.0.0.1:5002"

        print(f"[*] Starting {s['name']} on http://127.0.0.1:{s['port']}...")
        proc = subprocess.Popen(
            [python_exe, "app.py"],
            cwd=s_dir,
            env=env
        )
        processes.append(proc)
        time.sleep(1)

    print("\n[+] All services started successfully!")
    print("    - Staff Portal:       http://localhost:3001")
    print("    - Student IAM Portal: http://localhost:3001/iam-students")
    print("    - Student Portal:     http://localhost:3002")
    print("    - IAM API:            http://localhost:5000/health")
    print("    - Staff API:          http://localhost:5001/health")
    print("    - Student API:        http://localhost:5002/health")
    print("\nPress Ctrl+C to terminate all services.")

    for p in processes:
        p.wait()

if __name__ == "__main__":
    main()
