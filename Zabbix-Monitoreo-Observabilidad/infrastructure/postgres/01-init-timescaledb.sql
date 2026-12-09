-- Garantiza que la extension TimescaleDB este habilitada en la base de datos de Zabbix.
-- En el primer arranque, zabbix-server (ENABLE_TIMESCALEDB=true) creara las hypertables.
CREATE EXTENSION IF NOT EXISTS timescaledb CASCADE;
