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
        cur.execute("SELECT farm_id, owner_name, location FROM farms;")
        farms = cur.fetchall()
        print(f"Farms count: {len(farms)}")
        for f in farms:
            print(f"  Farm: id={f[0]}, owner={f[1]}, loc={f[2]}")

        cur.execute("SELECT id, email, full_name FROM users;")
        users = cur.fetchall()
        print(f"Users count: {len(users)}")
        for u in users:
            print(f"  User: id={u[0]}, email={u[1]}, name={u[2]}")
