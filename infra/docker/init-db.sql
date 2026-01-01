-- Initialize EurW&B database
-- This script runs when the PostgreSQL container starts for the first time

-- Enable UUID extension
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Enable pg_trgm for text search
CREATE EXTENSION IF NOT EXISTS pg_trgm;

-- Create application schema (optional, using public by default)
-- CREATE SCHEMA IF NOT EXISTS eurwb;

-- Grant permissions
GRANT ALL PRIVILEGES ON DATABASE eurwb TO eurwb;
