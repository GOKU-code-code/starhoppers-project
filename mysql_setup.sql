-- ─────────────────────────────────────────────────────────────────────────────
-- StarHopers — MySQL initial setup
-- Run this once as a MySQL root / admin user:
--   mysql -u root -p < mysql_setup.sql
-- ─────────────────────────────────────────────────────────────────────────────

-- 1. Create the database
CREATE DATABASE IF NOT EXISTS starhoppers
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;

-- 2. Create a dedicated user (change the password!)
CREATE USER IF NOT EXISTS 'starhoppers_user'@'localhost'
    IDENTIFIED BY 'your_strong_password_here';

-- 3. Grant only the permissions the app needs
GRANT SELECT, INSERT, UPDATE, DELETE, CREATE, DROP, INDEX, ALTER
    ON starhoppers.*
    TO 'starhoppers_user'@'localhost';

FLUSH PRIVILEGES;

-- 4. Switch to the new database
USE starhoppers;

-- ─────────────────────────────────────────────────────────────────────────────
-- Tables are created automatically by SQLAlchemy (init_db in database.py).
-- The statements below are shown for reference only — you don't need to
-- run them manually.
-- ─────────────────────────────────────────────────────────────────────────────

-- sessions
-- CREATE TABLE IF NOT EXISTS sessions (
--     id           INT AUTO_INCREMENT PRIMARY KEY,
--     session_id   VARCHAR(32) NOT NULL UNIQUE,
--     filename     VARCHAR(255) NOT NULL,
--     status       VARCHAR(20) DEFAULT 'processing',
--     created_at   DATETIME DEFAULT CURRENT_TIMESTAMP,
--     completed_at DATETIME NULL,
--     INDEX idx_session_id (session_id)
-- ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- detections
-- CREATE TABLE IF NOT EXISTS detections (
--     id           INT AUTO_INCREMENT PRIMARY KEY,
--     session_id   VARCHAR(32) NOT NULL,
--     frame_number INT NOT NULL,
--     vehicle_id   VARCHAR(16) NOT NULL,
--     vehicle_type VARCHAR(20) NOT NULL,
--     confidence   FLOAT NOT NULL,
--     x1 FLOAT, y1 FLOAT, x2 FLOAT, y2 FLOAT,
--     timestamp    DATETIME DEFAULT CURRENT_TIMESTAMP,
--     INDEX idx_session_id (session_id),
--     INDEX idx_frame (frame_number)
-- ) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
