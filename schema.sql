CREATE DATABASE IF NOT EXISTS campus_portal CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci;
USE campus_portal;

CREATE TABLE IF NOT EXISTS users (
    id INT AUTO_INCREMENT PRIMARY KEY,
    username VARCHAR(60) NOT NULL UNIQUE,
    password_hash VARCHAR(255) NOT NULL,
    full_name VARCHAR(120) NOT NULL,
    role ENUM('admin','security','lab_incharge','user') NOT NULL DEFAULT 'user',
    is_active TINYINT(1) NOT NULL DEFAULT 1,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS locations (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL UNIQUE,
    access_type ENUM('general','restricted') NOT NULL DEFAULT 'general',
    is_active TINYINT(1) NOT NULL DEFAULT 1
);

CREATE TABLE IF NOT EXISTS visitors (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    usn VARCHAR(40) NULL,
    department VARCHAR(100) NOT NULL,
    destination VARCHAR(120) NOT NULL,
    purpose VARCHAR(255) NOT NULL,
    qr_token VARCHAR(100) NOT NULL UNIQUE,
    status ENUM('registered','checked_in','checked_out') NOT NULL DEFAULT 'registered',
    registered_by INT NOT NULL,
    checkin_at DATETIME NULL,
    checkout_at DATETIME NULL,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    CONSTRAINT fk_visitor_user FOREIGN KEY (registered_by) REFERENCES users(id)
);

CREATE TABLE IF NOT EXISTS assets (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    asset_code VARCHAR(60) NOT NULL UNIQUE,
    description VARCHAR(255) NULL,
    status ENUM('available','checked_out') NOT NULL DEFAULT 'available'
);

CREATE TABLE IF NOT EXISTS lab_equipment (
    id INT AUTO_INCREMENT PRIMARY KEY,
    name VARCHAR(120) NOT NULL,
    equipment_code VARCHAR(60) NOT NULL UNIQUE,
    description VARCHAR(255) NULL,
    status ENUM('available','checked_out') NOT NULL DEFAULT 'available'
);

CREATE TABLE IF NOT EXISTS borrow_requests (
    id INT AUTO_INCREMENT PRIMARY KEY,
    visitor_id INT NOT NULL,
    item_type ENUM('asset','equipment') NOT NULL,
    item_id INT NOT NULL,
    requested_by INT NOT NULL,
    approved_by INT NULL,
    due_date DATE NULL,
    status ENUM('pending','approved','rejected','checked_out','returned') NOT NULL DEFAULT 'pending',
    qr_token VARCHAR(100) NULL UNIQUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
    issued_at DATETIME NULL,
    returned_at DATETIME NULL,
    CONSTRAINT fk_borrow_visitor FOREIGN KEY (visitor_id) REFERENCES visitors(id),
    CONSTRAINT fk_borrow_requester FOREIGN KEY (requested_by) REFERENCES users(id),
    CONSTRAINT fk_borrow_approver FOREIGN KEY (approved_by) REFERENCES users(id)
);

INSERT IGNORE INTO locations (name, access_type) VALUES
('Main Reception','general'),
('HOD Office','restricted'),
('Computer Science Laboratory','restricted'),
('Electronics Laboratory','restricted'),
('Library','general');
