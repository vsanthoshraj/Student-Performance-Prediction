-- IAM Database Schema for EduSense Microservices Architecture

CREATE DATABASE IF NOT EXISTS `iam_db` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE `iam_db`;

-- Core Users Table (Dual Role Auth: Staff & Student)
CREATE TABLE IF NOT EXISTS `users` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `username` VARCHAR(100) UNIQUE NOT NULL,
    `password` VARCHAR(255) NOT NULL,
    `role` VARCHAR(20) NOT NULL DEFAULT 'student', -- 'staff', 'student', or 'admin'
    `student_id` VARCHAR(50) DEFAULT NULL,
    `name` VARCHAR(100) NOT NULL,
    `email` VARCHAR(100) NOT NULL,
    `is_active` TINYINT(1) DEFAULT 1,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Inter-Service Credentials & Auth Tokens
CREATE TABLE IF NOT EXISTS `service_accounts` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `service_name` VARCHAR(100) UNIQUE NOT NULL,
    `api_key` VARCHAR(255) UNIQUE NOT NULL,
    `secret_key` VARCHAR(255) NOT NULL,
    `description` VARCHAR(255),
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Token Blacklist / Active Sessions
CREATE TABLE IF NOT EXISTS `active_tokens` (
    `token_id` VARCHAR(128) PRIMARY KEY,
    `username` VARCHAR(100) NOT NULL,
    `role` VARCHAR(20) NOT NULL,
    `expires_at` DATETIME NOT NULL,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Seed Default Staff Credentials
INSERT INTO `users` (`username`, `password`, `role`, `student_id`, `name`, `email`) 
VALUES 
('admin', 'admin123', 'staff', NULL, 'System Administrator', 'admin@college.edu'),
('staff', 'staff123', 'staff', NULL, 'Faculty Mentor', 'staff@college.edu'),
('staff@college.edu', 'staff123', 'staff', NULL, 'G. Alisha Evangeline, AP/ADS', 'alisha@college.edu'),
('faculty', 'faculty123', 'staff', NULL, 'Faculty In-Charge', 'faculty@college.edu'),
('21ad001', '15-05-2005', 'student', '21ad001', 'Aarav Sharma', 'aarav.sharma@jacsi.edu.in'),
('21ad002', '22-08-2005', 'student', '21ad002', 'Bhavya Nair', 'bhavya.nair@jacsi.edu.in'),
('21ad003', '10-12-2004', 'student', '21ad003', 'Chandran R', 'chandran.r@jacsi.edu.in'),
('21ad004', '05-03-2005', 'student', '21ad004', 'Divya Prakash', 'divya.p@jacsi.edu.in'),
('21ad005', '18-11-2004', 'student', '21ad005', 'Eshwar V', 'eshwar.v@jacsi.edu.in'),
('951323243001', '15-05-2005', 'student', '951323243001', 'Aarav Sharma', 'aarav.sharma@jacsi.edu.in'),
('951323243002', '22-08-2005', 'student', '951323243002', 'Bhavya Nair', 'bhavya.nair@jacsi.edu.in'),
('951323243003', '10-12-2004', 'student', '951323243003', 'Chandran R', 'chandran.r@jacsi.edu.in'),
('951323243004', '05-03-2005', 'student', '951323243004', 'Divya Prakash', 'divya.p@jacsi.edu.in'),
('951323243005', '18-11-2004', 'student', '951323243005', 'Eshwar V', 'eshwar.v@jacsi.edu.in')
ON DUPLICATE KEY UPDATE `name` = VALUES(`name`), `password` = VALUES(`password`);

INSERT INTO `service_accounts` (`service_name`, `api_key`, `secret_key`, `description`)
VALUES
('staff_backend', 'srv_staff_key_998877', 'sec_staff_secret_998877', 'Staff Backend Microservice'),
('student_backend', 'srv_student_key_112233', 'sec_student_secret_112233', 'Student Backend Microservice'),
('staff_frontend', 'srv_staff_ui_445566', 'sec_staff_ui_secret_445566', 'Staff Frontend Web Service'),
('student_frontend', 'srv_student_ui_778899', 'sec_student_ui_secret_778899', 'Student Frontend Web Service')
ON DUPLICATE KEY UPDATE `description` = VALUES(`description`);
