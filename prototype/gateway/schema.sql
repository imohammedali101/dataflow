-- THROWAWAY PROTOTYPE. Gateway-owned database `kg`, separate from RAGFlow's own schema.
CREATE DATABASE IF NOT EXISTS kg CHARACTER SET utf8mb4 COLLATE utf8mb4_0900_as_cs;
USE kg;
CREATE TABLE IF NOT EXISTS policy_rev(id TINYINT PRIMARY KEY, rev BIGINT NOT NULL);
INSERT IGNORE INTO policy_rev VALUES(1,1);
CREATE TABLE IF NOT EXISTS users(id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(80) UNIQUE, token_hash BINARY(32) UNIQUE, is_admin BOOL DEFAULT 0, disabled BOOL DEFAULT 0, token_expires DATETIME NULL);
CREATE TABLE IF NOT EXISTS grps(id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(80) UNIQUE);
CREATE TABLE IF NOT EXISTS members(grp INT, usr INT, expires DATETIME NULL, PRIMARY KEY(grp,usr));
-- domain = one RAGFlow tenant and therefore one index and one set of keyword statistics
CREATE TABLE IF NOT EXISTS domains(id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(80) UNIQUE, api_key VARCHAR(200) NOT NULL);
CREATE TABLE IF NOT EXISTS collections(id INT AUTO_INCREMENT PRIMARY KEY, name VARCHAR(120) UNIQUE, domain INT NOT NULL, rf_dataset VARCHAR(64) NOT NULL);
CREATE TABLE IF NOT EXISTS docs(id INT AUTO_INCREMENT PRIMARY KEY, handle CHAR(26) UNIQUE NOT NULL, collection INT NOT NULL, title VARCHAR(400), doc_key VARCHAR(400) NOT NULL, owner INT NULL, restricted BOOL DEFAULT 0, deleted BOOL DEFAULT 0, active_version INT NULL, UNIQUE(collection,doc_key(300)));
CREATE TABLE IF NOT EXISTS versions(id INT AUTO_INCREMENT PRIMARY KEY, doc INT NOT NULL, n INT NOT NULL, sha CHAR(64) NOT NULL, rev VARCHAR(20), state VARCHAR(20) NOT NULL, meta JSON, rf_doc VARCHAR(64) NULL, lang CHAR(2) NULL, created DATETIME DEFAULT CURRENT_TIMESTAMP, UNIQUE(doc,n), KEY(sha), KEY(rf_doc));
CREATE TABLE IF NOT EXISTS spans(version INT, i INT, unit INT, kind VARCHAR(16), src VARCHAR(16), conf DOUBLE NULL, txt MEDIUMTEXT, loc JSON, hidden BOOL DEFAULT 0, PRIMARY KEY(version,i));
CREATE TABLE IF NOT EXISTS chunks(version INT, i INT, first_span INT, last_span INT, rf_chunk VARCHAR(64) NULL, search_text MEDIUMTEXT, PRIMARY KEY(version,i), KEY(rf_chunk));
CREATE TABLE IF NOT EXISTS tabs(version INT, t INT, name VARCHAR(200), cols JSON, data LONGTEXT, PRIMARY KEY(version,t));
CREATE TABLE IF NOT EXISTS evidence(id CHAR(26) PRIMARY KEY, version INT NOT NULL, first_span INT, last_span INT, UNIQUE(version,first_span,last_span));
CREATE TABLE IF NOT EXISTS links(a INT, b INT, va INT, vb INT, type VARCHAR(24), conf DOUBLE, why JSON, PRIMARY KEY(a,b,type), KEY(b));
-- effect: 1 allow, 0 deny. subject: user or group. object: collection or doc. op '*' = every read operation.
CREATE TABLE IF NOT EXISTS grants(id INT AUTO_INCREMENT PRIMARY KEY, stype CHAR(1), sid INT, otype CHAR(1), oid INT, op VARCHAR(12), effect BOOL, expires DATETIME NULL, KEY(stype,sid));
CREATE TABLE IF NOT EXISTS audit(id BIGINT AUTO_INCREMENT PRIMARY KEY, at DATETIME(3) DEFAULT CURRENT_TIMESTAMP(3), usr INT, tool VARCHAR(24), outcome VARCHAR(16), rev BIGINT, detail JSON);
CREATE TABLE IF NOT EXISTS imports(path VARCHAR(500) PRIMARY KEY, collection INT, sha CHAR(64), size BIGINT, step VARCHAR(16), state VARCHAR(16), attempts INT DEFAULT 0, err VARCHAR(300), version INT NULL, t_extract DOUBLE, t_index DOUBLE, updated TIMESTAMP DEFAULT CURRENT_TIMESTAMP ON UPDATE CURRENT_TIMESTAMP, KEY(step));
