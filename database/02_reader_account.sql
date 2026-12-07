-- Run once as a DBA after 01_schema_and_sample_data.sql on a fresh local MySQL instance.
-- MySQL 8.0.18+ generates a private password and displays it once. Save it privately.
-- Deliberately fails if this login exists; never resets an existing password.
CREATE USER 'sales_reader'@'localhost' IDENTIFIED BY RANDOM PASSWORD;
GRANT 'salespool_reader'@'localhost' TO 'sales_reader'@'localhost';
SET DEFAULT ROLE 'salespool_reader'@'localhost' TO 'sales_reader'@'localhost';
SHOW GRANTS FOR 'sales_reader'@'localhost' USING 'salespool_reader'@'localhost';
