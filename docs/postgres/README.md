# Tùy chọn: PostgreSQL thay cho DuckDB

Chỉ là file viết sẵn để thể hiện pipeline chuyển được sang warehouse có máy chủ. Dự án hiện không dùng Docker,
các file này chưa được chạy thử.

1. `copy docs\postgres\.env.example docs\postgres\.env`, đổi mật khẩu (file `.env` bị git bỏ qua).
2. `docker compose --env-file docs\postgres\.env -f docs\postgres\docker-compose.yml up -d`, chờ trạng thái healthy.
3. Nạp Parquet vào bảng `raw.daily_prices` (cùng cột với contracts/raw_schema.md), ví dụ bằng DuckDB:
   ```sql
   INSTALL postgres; LOAD postgres;
   ATTACH 'host=localhost user=vnstock password=... dbname=vnstock' AS pg (TYPE postgres);
   CREATE SCHEMA IF NOT EXISTS pg.raw;
   CREATE OR REPLACE TABLE pg.raw.daily_prices AS
     SELECT * FROM read_parquet('D:/Projects/Stock/data/raw/daily_prices/*.parquet');
   ```
4. Gộp `profiles.postgres.example.yml` vào `dbt/profiles.yml`, rồi `dbt build --target postgres`.
   Model staging cần đọc `source('raw', 'daily_prices')` thay vì `read_parquet` khi chạy trên Postgres.
