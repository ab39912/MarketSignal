
-- ============================================================
-- MarketSignal: AWS S3 Storage Integration & External Stage
-- ============================================================
-- Purpose:
--   1. Connect Snowflake to AWS S3 using an IAM role
--   2. Create an external stage for SEC data
--   3. Verify that Snowflake can list S3 objects
--
-- Prerequisite:
--   AWS IAM role and S3 read policy must already exist.
--   Replace YOUR_AWS_ACCOUNT_ID with your actual account ID.
-- ============================================================

USE ROLE ACCOUNTADMIN;
USE DATABASE MARKETSIGNAL;
USE SCHEMA RAW;
USE WAREHOUSE MARKETSIGNAL_WH;

-- Create AWS S3 storage integration
CREATE STORAGE INTEGRATION IF NOT EXISTS MARKETSIGNAL_S3_INT
    TYPE = EXTERNAL_STAGE
    STORAGE_PROVIDER = 'S3'
    ENABLED = TRUE
    STORAGE_AWS_ROLE_ARN =
        'arn:aws:iam::YOUR_AWS_ACCOUNT_ID:role/MarketSignalSnowflakeRole'
    STORAGE_ALLOWED_LOCATIONS =
        ('s3://marketsignal-data-ab39912/raw/');

-- Display storage integration details
DESC INTEGRATION MARKETSIGNAL_S3_INT;

-- Verify storage integration
SHOW STORAGE INTEGRATIONS;

-- Create external stage for SEC data
CREATE STAGE IF NOT EXISTS MARKETSIGNAL.RAW.SEC_STAGE
    URL = 's3://marketsignal-data-ab39912/raw/sec/'
    STORAGE_INTEGRATION = MARKETSIGNAL_S3_INT
    FILE_FORMAT = (TYPE = JSON);

-- Verify access to SEC files in AWS S3
LIST @MARKETSIGNAL.RAW.SEC_STAGE;
