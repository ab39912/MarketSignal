
-- ============================================================
-- MarketSignal: Snowflake Database & Warehouse Setup
-- ============================================================
-- Purpose:
--   1. Create the MarketSignal database
--   2. Create RAW, SILVER, and GOLD schemas
--   3. Configure an X-Small compute warehouse
--   4. Verify database and schema creation
-- ============================================================

USE ROLE ACCOUNTADMIN;

-- Create database
CREATE DATABASE IF NOT EXISTS MARKETSIGNAL;

-- Create medallion architecture schemas
CREATE SCHEMA IF NOT EXISTS MARKETSIGNAL.RAW;
CREATE SCHEMA IF NOT EXISTS MARKETSIGNAL.SILVER;
CREATE SCHEMA IF NOT EXISTS MARKETSIGNAL.GOLD;

-- Create compute warehouse
CREATE WAREHOUSE IF NOT EXISTS MARKETSIGNAL_WH
    WITH WAREHOUSE_SIZE = 'XSMALL'
    AUTO_SUSPEND = 60
    AUTO_RESUME = TRUE
    INITIALLY_SUSPENDED = TRUE;

-- Set active database, schema and warehouse
USE DATABASE MARKETSIGNAL;
USE SCHEMA RAW;
USE WAREHOUSE MARKETSIGNAL_WH;

-- Verify database creation
SHOW DATABASES LIKE 'MARKETSIGNAL';

-- Verify schemas
SHOW SCHEMAS IN DATABASE MARKETSIGNAL;
