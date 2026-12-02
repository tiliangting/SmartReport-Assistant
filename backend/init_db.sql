-- 智能周报生成系统 - 数据库初始化脚本
-- 注意：后端启动时会自动建库建表并写入初始数据（含管理员账号），
-- 本脚本用于手动初始化或了解表结构。
-- 执行方式: mysql -uroot -p < init_db.sql

CREATE DATABASE IF NOT EXISTS `weekly_report`
  DEFAULT CHARACTER SET utf8mb4
  COLLATE utf8mb4_unicode_ci;

USE `weekly_report`;

-- 用户表
CREATE TABLE IF NOT EXISTS `users` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `openid` VARCHAR(128) NOT NULL COMMENT '微信 openid（开发模式为 dev_ 前缀模拟值）',
  `nickname` VARCHAR(64) DEFAULT '微信用户',
  `avatar` VARCHAR(512) DEFAULT '',
  `role` VARCHAR(16) DEFAULT 'user' COMMENT 'user / admin',
  `password_hash` VARCHAR(256) DEFAULT NULL COMMENT '管理员密码（PBKDF2）',
  `style_settings` TEXT COMMENT 'JSON: 详略偏好/语气/常用术语',
  `is_active` TINYINT(1) DEFAULT 1,
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_openid` (`openid`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 每日工作记录表
CREATE TABLE IF NOT EXISTS `work_records` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `record_date` DATE NOT NULL,
  `content` TEXT NOT NULL,
  `task_type` VARCHAR(32) DEFAULT '其他' COMMENT '开发/会议/文档/沟通/测试/学习/其他',
  `source` VARCHAR(16) DEFAULT 'text' COMMENT 'text / voice',
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_user_date` (`user_id`, `record_date`),
  CONSTRAINT `fk_records_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 周报表
CREATE TABLE IF NOT EXISTS `weekly_reports` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `user_id` INT NOT NULL,
  `week_start` DATE NOT NULL COMMENT '周一日期',
  `week_end` DATE NOT NULL COMMENT '周日日期',
  `title` VARCHAR(128) DEFAULT '',
  `content` TEXT NOT NULL,
  `template_code` VARCHAR(32) DEFAULT 'internet' COMMENT 'internet/traditional/okr/自定义',
  `status` VARCHAR(16) DEFAULT 'draft' COMMENT 'draft 草稿 / final 定稿',
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  `updated_at` DATETIME DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  KEY `idx_user_week` (`user_id`, `week_start`),
  CONSTRAINT `fk_reports_user` FOREIGN KEY (`user_id`) REFERENCES `users` (`id`) ON DELETE CASCADE
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 周报模板表
CREATE TABLE IF NOT EXISTS `templates` (
  `id` INT NOT NULL AUTO_INCREMENT,
  `name` VARCHAR(64) NOT NULL,
  `code` VARCHAR(32) NOT NULL COMMENT '模板标识，生成周报时使用',
  `description` VARCHAR(256) DEFAULT '',
  `structure` TEXT NOT NULL COMMENT 'JSON: [{section, tips, keywords}]',
  `is_system` TINYINT(1) DEFAULT 0 COMMENT '系统内置模板不可删除',
  `created_at` DATETIME DEFAULT CURRENT_TIMESTAMP,
  PRIMARY KEY (`id`),
  UNIQUE KEY `uk_code` (`code`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;

-- 系统配置表
CREATE TABLE IF NOT EXISTS `system_configs` (
  `key` VARCHAR(64) NOT NULL,
  `value` TEXT,
  `description` VARCHAR(256) DEFAULT '',
  PRIMARY KEY (`key`)
) ENGINE=InnoDB DEFAULT CHARSET=utf8mb4;
