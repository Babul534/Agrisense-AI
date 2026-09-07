import os
import psycopg
from dotenv import load_dotenv

load_dotenv()
raw_url = os.environ.get("DATABASE_URL", "")
url = (
    raw_url.replace("postgresql+asyncpg://", "postgresql://")
    .replace("&channel_binding=require", "")
    .replace("?channel_binding=require", "")
)
if "sslmode=" not in url and "ssl=" in url:
    url = url.replace("ssl=require", "sslmode=require")

with psycopg.connect(url) as conn:
    with conn.cursor() as cur:
        cur.execute("""
            SELECT table_name, column_name, data_type
            FROM information_schema.columns
            WHERE table_schema = 'public'
            ORDER BY table_name, ordinal_position;
        """)
        rows = cur.fetchall()
        print("=== TABLES & COLUMNS CREATED IN NEON DATABASE ===")
        current_table = ""
        for t, c, d in rows:
            if t != current_table:
                current_table = t
                print(f"\nTable: {t}")
            print(f"  - {c}: {d}")
