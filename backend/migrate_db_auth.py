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

print("Connecting to Neon PostgreSQL...")
with psycopg.connect(url) as conn:
    with conn.cursor() as cur:
        # 1. Add user_id column to farms if not exists
        print("Adding user_id column to farms...")
        cur.execute("""
            ALTER TABLE farms ADD COLUMN IF NOT EXISTS user_id VARCHAR(64);
        """)
        
        # 2. Add index on user_id
        cur.execute("""
            CREATE INDEX IF NOT EXISTS idx_farms_user_id ON farms(user_id);
        """)

        # 3. Check existing farms without user_id
        cur.execute("SELECT farm_id, owner_name FROM farms WHERE user_id IS NULL;")
        orphaned = cur.fetchall()
        print(f"Found {len(orphaned)} farms without user_id.")

        # 4. Find user id for Babul Singh / babulraj@gmail.com
        cur.execute("SELECT id FROM users WHERE email = 'babulraj@gmail.com';")
        user_row = cur.fetchone()
        if not user_row:
            cur.execute("SELECT id FROM users LIMIT 1;")
            user_row = cur.fetchone()

        if user_row and orphaned:
            owner_user_id = user_row[0]
            print(f"Migrating orphaned farms to user {owner_user_id}...")
            cur.execute("UPDATE farms SET user_id = %s WHERE user_id IS NULL;", (owner_user_id,))
        
        conn.commit()

        # Verify
        cur.execute("SELECT farm_id, owner_name, user_id FROM farms;")
        rows = cur.fetchall()
        print("Updated farms in Neon DB:")
        for r in rows:
            print(f"  farm_id={r[0]}, owner={r[1]}, user_id={r[2]}")

# Also update local SQLite agrisense.db if it exists
sqlite_path = "agrisense.db"
if os.path.exists(sqlite_path):
    import sqlite3
    print("Updating local SQLite agrisense.db...")
    sconn = sqlite3.connect(sqlite_path)
    scur = sconn.cursor()
    scur.execute("PRAGMA table_info(farms);")
    cols = [c[1] for c in scur.fetchall()]
    if "user_id" not in cols:
        scur.execute("ALTER TABLE farms ADD COLUMN user_id VARCHAR(64);")
        scur.execute("CREATE INDEX IF NOT EXISTS idx_farms_user_id ON farms(user_id);")
        sconn.commit()
    sconn.close()
    print("Local SQLite agrisense.db updated successfully.")

print("Migration completed successfully!")
