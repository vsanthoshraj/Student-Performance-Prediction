-- Staff Database Schema for EduSense Microservices Architecture
-- Production Grade Schema with Mentorship & Audit Logging

CREATE DATABASE IF NOT EXISTS `staff_db` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE `staff_db`;

-- Staffs Master Table
CREATE TABLE IF NOT EXISTS `staffs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(100) NOT NULL,
    `designation` VARCHAR(100) NOT NULL,
    `department` VARCHAR(100) NOT NULL,
    `email` VARCHAR(100) NOT NULL UNIQUE,
    `phone` VARCHAR(30) DEFAULT '',
    `role` VARCHAR(50) DEFAULT 'Faculty Advisor',
    `is_active` TINYINT(1) DEFAULT 1,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX `idx_staff_dept` (`department`),
    INDEX `idx_staff_email` (`email`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Departments Master Table
CREATE TABLE IF NOT EXISTS `departments` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `name` VARCHAR(100) NOT NULL UNIQUE,
    `code` VARCHAR(20) NOT NULL UNIQUE,
    `hod` VARCHAR(100) NOT NULL,
    `email` VARCHAR(100) DEFAULT '',
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Academic Years Master Table
CREATE TABLE IF NOT EXISTS `academic_years` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `year_name` VARCHAR(100) NOT NULL UNIQUE,
    `batch` VARCHAR(50) NOT NULL,
    `is_active` TINYINT(1) DEFAULT 1,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Settings Table (System Risk Thresholds, Gemini API, SMTP)
CREATE TABLE IF NOT EXISTS `settings` (
    `setting_key` VARCHAR(50) PRIMARY KEY,
    `setting_value` TEXT,
    `description` VARCHAR(255) DEFAULT NULL,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Alert Logs Table
CREATE TABLE IF NOT EXISTS `alert_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `student_id` VARCHAR(50) NOT NULL,
    `email` VARCHAR(100) NOT NULL,
    `parent_phone` VARCHAR(30) DEFAULT '',
    `channel` VARCHAR(30) DEFAULT 'Email',
    `alert_type` VARCHAR(50) DEFAULT 'Academic Risk Warning',
    `risk_status` VARCHAR(20) DEFAULT 'At Risk',
    `message` TEXT NOT NULL,
    `sent_status` VARCHAR(20) DEFAULT 'Sent',
    `sent_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_alert_student` (`student_id`),
    INDEX `idx_alert_sent` (`sent_at`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Staff-Student Mentorship Table (Advising Allocation)
CREATE TABLE IF NOT EXISTS `staff_student_mentorship` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `staff_id` INT NOT NULL,
    `student_id` VARCHAR(50) NOT NULL,
    `academic_year` VARCHAR(50) NOT NULL DEFAULT '2026-2030',
    `notes` TEXT DEFAULT NULL,
    `status` VARCHAR(20) DEFAULT 'Active', -- 'Active', 'Completed', 'Escalated'
    `assigned_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY `unique_mentorship` (`staff_id`, `student_id`),
    INDEX `idx_mentor_staff` (`staff_id`),
    INDEX `idx_mentor_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Staff Audit Logs Table (Administrative Tracking)
CREATE TABLE IF NOT EXISTS `staff_audit_logs` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `staff_email` VARCHAR(100) NOT NULL,
    `action` VARCHAR(100) NOT NULL,
    `entity_type` VARCHAR(50) NOT NULL,
    `entity_id` VARCHAR(100) DEFAULT NULL,
    `details` TEXT DEFAULT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_audit_email` (`staff_email`),
    INDEX `idx_audit_action` (`action`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Seed Default Master Data
INSERT INTO `staffs` (`name`, `designation`, `department`, `email`, `phone`, `role`) VALUES
('G. Alisha Evangeline', 'Assistant Professor', 'Artificial Intelligence & Data Science', 'alisha@college.edu', '+91 94441 23456', 'Head Faculty Advisor'),
('Dr. S. Ramesh', 'Professor & HOD', 'Computer Science & Engineering', 'ramesh@college.edu', '+91 94442 34567', 'HOD & Chief Mentor'),
('Dr. K. Vijay', 'Associate Professor', 'Electronics & Communication Engineering', 'vijay@college.edu', '+91 94443 45678', 'Academic Coordinator')
ON DUPLICATE KEY UPDATE `name` = VALUES(`name`);

INSERT INTO `departments` (`name`, `code`, `hod`, `email`) VALUES
('Artificial Intelligence & Data Science', 'AI&DS', 'Dr. G. Evangeline', 'aids@college.edu'),
('Computer Science & Engineering', 'CSE', 'Dr. S. Ramesh', 'cse@college.edu'),
('Electronics & Communication Engineering', 'ECE', 'Dr. K. Vijay', 'ece@college.edu')
ON DUPLICATE KEY UPDATE `name` = VALUES(`name`);

INSERT INTO `academic_years` (`year_name`, `batch`, `is_active`) VALUES
('III Year (2023 - 2027)', '2023-2027', 1),
('I Year (2026 - 2030)', '2026-2030', 1)
ON DUPLICATE KEY UPDATE `year_name` = VALUES(`year_name`);

INSERT INTO `settings` (`setting_key`, `setting_value`, `description`) VALUES
('attendance_threshold', '75', 'Minimum attendance percentage requirement'),
('marks_threshold', '60', 'Minimum internal assessment marks threshold'),
('assignment_threshold', '70', 'Minimum assignment score requirement'),
('gemini_api_key', '', 'Google Gemini AI API Key for Academic Assistant'),
('smtp_server', 'smtp.gmail.com', 'SMTP Mail Server Host'),
('smtp_port', '587', 'SMTP TLS Port'),
('smtp_username', '', 'SMTP Account Username / Email'),
('smtp_password', '', 'SMTP Account App Password'),
('sender_email', 'alerts@college.edu', 'From address for academic notification emails'),
('auto_alert_at_risk', '1', 'Automatically send email alert when student is At Risk'),
('enable_parent_sms_alerts', '1', 'Dispatch parent SMS/WhatsApp alerts alongside email warnings'),
('cc_parent_email', '1', 'Copy parent email on academic risk advisory emails'),
('twilio_account_sid', '', 'Twilio Account SID for Parent SMS & WhatsApp alerts'),
('twilio_auth_token', '', 'Twilio Auth Token for Parent SMS & WhatsApp alerts'),
('twilio_from_number', '', 'Twilio SMS Sender Phone Number (+1...)'),
('twilio_whatsapp_number', '', 'Twilio WhatsApp Sender Number (whatsapp:+1...)'),
('alert_webhook_url', '', 'Optional Webhook URL for SMS/WhatsApp/Alert gateway'),
('sms_alert_template', 'EduSense Alert: {student_name} ({student_id}) is {status}. Att: {attendance}%, Internal: {internal_marks}/40 (IAT1: {iat1}/50, IAT2: {iat2}/50, MCQ: {mcq}/20). Please contact {department} Faculty Advisor.', 'Default SMS / WhatsApp message template for parents'),
('alert_email_subject', '[CRITICAL AT-RISK ALERT] Immediate Academic Intervention Required — {student_name} ({student_id})', 'Default Subject Template for At-Risk Alerts'),
('alert_email_template', 'Dear {student_name},\n\nThis is an automated academic advisory notice from EduSense Academic Intelligence System.\n\nACADEMIC STATUS EVALUATION:\n------------------------------------------\nStudent ID   : {student_id}\nStudent Name : {student_name}\nDepartment   : {department}\nAttendance   : {attendance}%\nMarks Avg    : {marks}/100\nRisk Standing: {status}\n\nIDENTIFIED CONCERNS & DEFICITS:\n{reasons}\n\nMANDATORY ACTION REQUIRED:\n  • {recommendation}\n  • Schedule an advising review with your Department Faculty Advisor within 48 hours.\n  • Attend remedial problem-solving sessions and submit all outstanding assignments.\n\nEduSense Academic Monitoring Cell\nDepartment of {department}', 'Default Email Body Template for At-Risk Alerts')
ON DUPLICATE KEY UPDATE `setting_value` = VALUES(`setting_value`);
