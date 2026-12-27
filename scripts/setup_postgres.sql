-- Trace Optional PostgreSQL Database Bootstrap Script
-- NOTE: Trace runs out of the box using localhost SQLite storage (backend/storage/trace_local.db).
-- Run this script only if opting into an external PostgreSQL 18 server.

\set ON_ERROR_STOP on

DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'trace_app') THEN
        CREATE ROLE trace_app WITH LOGIN PASSWORD 'CHANGE_ME_STRONG_PASSWORD' NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT;
    END IF;
END
$$;

SELECT 'CREATE DATABASE trace_db OWNER trace_app ENCODING ''UTF8'''
WHERE NOT EXISTS (SELECT 1 FROM pg_database WHERE datname = 'trace_db')\gexec

\c trace_db

REVOKE ALL ON SCHEMA public FROM PUBLIC;
GRANT USAGE, CREATE ON SCHEMA public TO trace_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT SELECT, INSERT, UPDATE, DELETE ON TABLES TO trace_app;
ALTER DEFAULT PRIVILEGES IN SCHEMA public GRANT USAGE, SELECT ON SEQUENCES TO trace_app;
