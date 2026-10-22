# ☁️ EC2 Testing & Deployment Guide (Docker Compose)

This guide provides a step-by-step walkthrough for deploying and testing **EduSense** on an **AWS EC2 instance** using Docker Compose and pre-built Docker Hub images.

---

## 📋 1. EC2 Instance & Security Group Requirements

### Recommended Instance Specifications
| Component | Minimum Specification | Recommended Specification |
|---|---|---|
| **AMI** | Ubuntu Server 22.04 LTS (x86_64) | Ubuntu Server 22.04 LTS (x86_64) |
| **Instance Type** | `t3.small` (2 vCPU, 2 GB RAM + Swap) | `t3.medium` (2 vCPU, 4 GB RAM) |
| **Storage (EBS)** | 20 GB (General Purpose SSD `gp3`) | 30 GB (General Purpose SSD `gp3`) |

> [!NOTE]
> EduSense runs **9 segregated containers** (3 MySQL 8.0 instances, 3 backend microservices, 2 frontend portals, and 1 NGINX gateway). Setting up a **4 GB swap file** (detailed below) is strongly recommended on smaller instances to avoid out-of-memory (OOM) kills.

### Security Group Inbound Rules
Configure your EC2 Security Group with the following inbound rules:

| Protocol | Port | Source | Description |
|---|---|---|---|
| **SSH** | `22` | `My IP` (or trusted CIDR) | Remote terminal access |
| **HTTP** | `80` | `0.0.0.0/0` (Anywhere IPv4) | **EduSense NGINX Gateway** (Both Student & Staff Portals) |

---

## 💻 2. Connect to Your EC2 Instance

Open your local terminal and SSH into your newly created instance:

```bash
chmod 400 /path/to/your-key.pem
ssh -i /path/to/your-key.pem ubuntu@<EC2_PUBLIC_IP>
```

---

## ⚙️ 3. Quick System Preparation & Swap Space Setup

Run the following commands on the EC2 instance to update packages and allocate a **4 GB swap file**:

```bash
# Update Ubuntu package index
sudo apt-get update && sudo apt-get upgrade -y

# Allocate and activate 4GB swap space
sudo fallocate -l 4G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile

# Make swap persistent across reboots
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
```

Verify swap is active:
```bash
free -h
```

---

## 🐳 4. Install Docker & Docker Compose Plugin

Install the official Docker Engine and the modern `docker compose` plugin:

```bash
# 1. Install prerequisites
sudo apt-get install -y ca-certificates curl gnupg

# 2. Add Docker's official GPG key
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

# 3. Set up repository
echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

# 4. Install Docker packages
sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-buildx-plugin docker-compose-plugin

# 5. Allow non-root 'ubuntu' user to run docker
sudo usermod -aG docker $USER
newgrp docker
```

Verify installation:
```bash
docker --version && docker compose version
```

---

## 📥 5. Clone Repository & Setup Configuration

Clone the repository to get the `docker-compose.yml`, database schemas (`database/*/init.sql`), and gateway configuration (`gateway/default.conf`):

```bash
# Clone the repository (v2 branch)
git clone -b v2 https://github.com/vsanthoshraj/Student-Performance-Prediction.git
cd Student-Performance-Prediction

# (Optional) Verify or customize environment variables
cp .env.example .env 2>/dev/null || true
```

---

## 🚀 6. Launch the Application with Docker Compose

Because pre-built images are published to Docker Hub, you can pull the images directly without compiling from scratch:

```bash
# 1. Pull pre-built images from Docker Hub
docker compose pull

# 2. Start all 9 services in detached mode
docker compose up -d
```

### Check Container Status
Wait ~15–20 seconds for MySQL health checks to turn healthy, then inspect status:

```bash
docker compose ps
```

You should see all 9 containers active:
- `edusense_nginx_gateway` (Port `0.0.0.0:80->80/tcp`)
- `edusense_iam_service` (Port `5000`)
- `edusense_staff_backend` (Port `5001`)
- `edusense_student_backend` (Port `5002`)
- `edusense_staff_frontend` (Port `3001`)
- `edusense_student_frontend` (Port `3002`)
- `edusense_iam_db` (Port `3307->3306`, healthy)
- `edusense_staff_db` (Port `3308->3306`, healthy)
- `edusense_student_db` (Port `3309->3306`, healthy)

---

## 🌐 7. Testing & Verification

Open your web browser and navigate using your **EC2 Public IP** or **Public DNS** (standard HTTP port 80, no port number required in the URL):

### 1. Web Portals (Staff & Student)
| Portal | Direct Browser URL | Default Credentials | Description |
|---|---|---|---|
| **Staff Portal** | `http://<EC2_PUBLIC_IP>/` | User: `admin`<br>Pass: `admin123` | Master management, Student IAM governance, Excel upload |
| **Faculty Mentors** | `http://<EC2_PUBLIC_IP>/` | User: `staff`<br>Pass: `staff123` | Marksheet workbench, Risk analytics, Mentorship |
| **Student Portal** | `http://<EC2_PUBLIC_IP>/student` | Roll No: `21ad001`<br>DOB: `15-05-2005` | 8-Semester Marksheet tabs, CGPA progression, Attendance |

> [!TIP]
> Both portals are served on Port 80 via the NGINX reverse proxy. Users can easily jump between portals using the switch links at the bottom of the sign-in forms (e.g. `/student/login` $\leftrightarrow$ `/login`).

### 2. Microservice Health Check Endpoints
Verify all microservices are responding via NGINX ingress:
- **IAM Health**: `http://<EC2_PUBLIC_IP>/iam/health` `-> {"status": "healthy", "service": "iam-service"}`
- **Staff Backend**: `http://<EC2_PUBLIC_IP>/api/staff/health` `-> {"status": "healthy", "service": "staff-backend"}`
- **Student Backend**: `http://<EC2_PUBLIC_IP>/api/student/health` `-> {"status": "healthy", "service": "student-backend"}`

---

## 🛠️ 8. Useful Operational Commands

### View Live Logs
```bash
# View combined logs
docker compose logs -f

# View logs for a specific service
docker compose logs -f staff-backend
docker compose logs -f nginx-gateway
```

### Inspect Container Resource Usage
```bash
docker stats
```

### Restart a Specific Container
```bash
docker compose restart staff-frontend
```

### Stop All Services
```bash
# Stop containers without losing database data
docker compose down

# Stop containers and purge database volumes (clean reset)
docker compose down -v
```

---

## 🔍 Troubleshooting Tips

1. **Cannot connect to `http://<EC2_PUBLIC_IP>` in browser:**
   - Check EC2 Security Group inbound rules: ensure Port `80` (HTTP) allows traffic from `0.0.0.0/0` (or your IP).
   - Run `curl -I http://localhost` inside the EC2 terminal to verify NGINX is responding locally.

2. **MySQL Containers restarting or unhealthy:**
   - Check `docker compose logs iam_db` or `docker compose logs staff_db`.
   - If memory is low, ensure swap space was created (`free -h`).

3. **Port conflict on Port 80:**
   - If Apache2 or another process is pre-installed and listening on port 80, run `sudo systemctl stop apache2 && sudo systemctl disable apache2` or change `GATEWAY_PORT` in `.env`.
