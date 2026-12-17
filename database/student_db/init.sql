-- Student Database Schema for EduSense Microservices Architecture
-- Production Grade Schema with Credits, SGPA, Advising Records & Attendance Tracking

CREATE DATABASE IF NOT EXISTS `student_db` DEFAULT CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;

USE `student_db`;

-- Students Table (Master Student Profile)
CREATE TABLE IF NOT EXISTS `students` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `student_id` VARCHAR(50) UNIQUE NOT NULL,
    `name` VARCHAR(100) NOT NULL,
    `dob` VARCHAR(20) DEFAULT '',
    `email` VARCHAR(100) NOT NULL UNIQUE,
    `department` VARCHAR(100) NOT NULL,
    `year` VARCHAR(50) NOT NULL,
    `batch` VARCHAR(50) DEFAULT '',
    `phone` VARCHAR(30) DEFAULT '',
    `parent_phone` VARCHAR(30) DEFAULT '',
    `parent_email` VARCHAR(100) DEFAULT '',
    `attendance` FLOAT DEFAULT 0.0,
    `marks` FLOAT DEFAULT 0.0,
    `assignment` FLOAT DEFAULT 0.0,
    `iat1` FLOAT DEFAULT 0.0,
    `iat2` FLOAT DEFAULT 0.0,
    `mcq` FLOAT DEFAULT 0.0,
    `internal_marks` FLOAT DEFAULT 0.0,
    `cgpa` FLOAT DEFAULT 0.0,
    `status` VARCHAR(20) DEFAULT 'Good', -- 'Good', 'Warning', 'At Risk', 'Critical'
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    INDEX `idx_student_dept` (`department`),
    INDEX `idx_student_status` (`status`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Student Semester Subject Marks Table (Semesters 1-8)
CREATE TABLE IF NOT EXISTS `student_sem_marks` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `student_id` VARCHAR(50) NOT NULL,
    `sem_no` INT NOT NULL,
    `subject_code` VARCHAR(50) NOT NULL,
    `subject_name` VARCHAR(150) NOT NULL,
    `iat1` FLOAT DEFAULT 0.0,
    `iat2` FLOAT DEFAULT 0.0,
    `mcq` FLOAT DEFAULT 0.0,
    `assignment` FLOAT DEFAULT 0.0,
    `internal_marks` FLOAT DEFAULT 0.0,
    `external_marks` FLOAT DEFAULT 0.0,
    `total_marks` FLOAT DEFAULT 0.0,
    `grade` VARCHAR(10) DEFAULT 'P',
    `grade_points` INT DEFAULT 0,
    `attendance` FLOAT DEFAULT 0.0,
    `credits` INT DEFAULT 3,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY `student_sem_sub` (`student_id`, `sem_no`, `subject_code`),
    INDEX `idx_marks_student_sem` (`student_id`, `sem_no`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Student Semester Summary Table (Semesters 1-8 Aggregates)
CREATE TABLE IF NOT EXISTS `student_sem_summary` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `student_id` VARCHAR(50) NOT NULL,
    `sem_no` INT NOT NULL,
    `total_credits` INT DEFAULT 20,
    `earned_credits` INT DEFAULT 20,
    `total_marks` FLOAT DEFAULT 0.0,
    `avg_marks` FLOAT DEFAULT 0.0,
    `sgpa` FLOAT DEFAULT 0.0,
    `attendance` FLOAT DEFAULT 0.0,
    `arrear_count` INT DEFAULT 0,
    `status` VARCHAR(20) DEFAULT 'Pass', -- 'Pass' | 'Reappear'
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    `updated_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
    UNIQUE KEY `student_sem` (`student_id`, `sem_no`),
    INDEX `idx_summary_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Student Advising & Remedial Action Plans
CREATE TABLE IF NOT EXISTS `student_advising_records` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `student_id` VARCHAR(50) NOT NULL,
    `advised_by_staff_id` INT DEFAULT NULL,
    `advising_notes` TEXT NOT NULL,
    `action_plan` TEXT DEFAULT NULL,
    `target_date` DATE DEFAULT NULL,
    `status` VARCHAR(20) DEFAULT 'Open', -- 'Open', 'In Progress', 'Resolved'
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    INDEX `idx_advising_student` (`student_id`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Student Attendance Records (Monthly / Periodic Breakup)
CREATE TABLE IF NOT EXISTS `student_attendance_records` (
    `id` INT AUTO_INCREMENT PRIMARY KEY,
    `student_id` VARCHAR(50) NOT NULL,
    `month_year` VARCHAR(20) NOT NULL,
    `working_days` INT NOT NULL DEFAULT 25,
    `attended_days` INT NOT NULL DEFAULT 22,
    `percentage` FLOAT NOT NULL DEFAULT 88.0,
    `created_at` TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    UNIQUE KEY `unique_student_month` (`student_id`, `month_year`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- Seed Default Students (Dual Key: Roll No & University Reg No)
INSERT INTO `students` (`student_id`, `name`, `dob`, `email`, `department`, `year`, `batch`, `phone`, `parent_phone`, `parent_email`, `attendance`, `marks`, `assignment`, `iat1`, `iat2`, `mcq`, `internal_marks`, `cgpa`, `status`)
VALUES
('21ad001', 'Aarav Sharma', '15-05-2005', 'aarav.sharma@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43001', '+91 94430 11001', 'parent.aarav@gmail.com', 92.5, 88.0, 90.0, 44.0, 45.0, 18.0, 35.8, 8.85, 'Good'),
('21ad002', 'Bhavya Nair', '22-08-2005', 'bhavya.nair@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43002', '+91 94430 11002', 'parent.bhavya@gmail.com', 86.0, 79.5, 85.0, 40.0, 41.0, 16.0, 32.7, 8.10, 'Good'),
('21ad003', 'Chandran R', '10-12-2004', 'chandran.r@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43003', '+91 94430 11003', 'parent.chandran@gmail.com', 71.0, 58.0, 65.0, 28.0, 29.0, 12.0, 23.7, 6.40, 'Warning'),
('21ad004', 'Divya Prakash', '05-03-2005', 'divya.p@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43004', '+91 94430 11004', 'parent.divya@gmail.com', 96.0, 94.0, 95.0, 48.0, 47.0, 19.0, 38.0, 9.45, 'Good'),
('21ad005', 'Eshwar V', '18-11-2004', 'eshwar.v@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43005', '+91 94430 11005', 'parent.eshwar@gmail.com', 54.0, 42.0, 48.0, 18.0, 16.0, 8.0, 15.2, 5.10, 'At Risk'),
('951323243001', 'Aarav Sharma', '15-05-2005', 'aarav.sharma@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43001', '+91 94430 11001', 'parent.aarav@gmail.com', 92.5, 88.0, 90.0, 44.0, 45.0, 18.0, 35.8, 8.85, 'Good'),
('951323243002', 'Bhavya Nair', '22-08-2005', 'bhavya.nair@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43002', '+91 94430 11002', 'parent.bhavya@gmail.com', 86.0, 79.5, 85.0, 40.0, 41.0, 16.0, 32.7, 8.10, 'Good'),
('951323243003', 'Chandran R', '10-12-2004', 'chandran.r@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43003', '+91 94430 11003', 'parent.chandran@gmail.com', 71.0, 58.0, 65.0, 28.0, 29.0, 12.0, 23.7, 6.40, 'Warning'),
('951323243004', 'Divya Prakash', '05-03-2005', 'divya.p@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43004', '+91 94430 11004', 'parent.divya@gmail.com', 96.0, 94.0, 95.0, 48.0, 47.0, 19.0, 38.0, 9.45, 'Good'),
('951323243005', 'Eshwar V', '18-11-2004', 'eshwar.v@jacsi.edu.in', 'Artificial Intelligence & Data Science', 'III Year', '2023-2027', '+91 98765 43005', '+91 94430 11005', 'parent.eshwar@gmail.com', 54.0, 42.0, 48.0, 18.0, 16.0, 8.0, 15.2, 5.10, 'At Risk')
ON DUPLICATE KEY UPDATE `name` = VALUES(`name`), `cgpa` = VALUES(`cgpa`), `dob` = VALUES(`dob`), `parent_phone` = VALUES(`parent_phone`), `parent_email` = VALUES(`parent_email`), `iat1` = VALUES(`iat1`), `iat2` = VALUES(`iat2`), `mcq` = VALUES(`mcq`), `internal_marks` = VALUES(`internal_marks`);


