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
        # Decisions table user_id
        cur.execute("ALTER TABLE decisions ADD COLUMN IF NOT EXISTS user_id VARCHAR(64);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_decisions_user_id ON decisions(user_id);")

        # Feedback table user_id
        cur.execute("ALTER TABLE feedback ADD COLUMN IF NOT EXISTS user_id VARCHAR(64);")
        cur.execute("CREATE INDEX IF NOT EXISTS idx_feedback_user_id ON feedback(user_id);")

        conn.commit()
        print("Neon DB: decisions and feedback tables updated with user_id!")

sqlite_path = "agrisense.db"
if os.path.exists(sqlite_path):
    import sqlite3
    sconn = sqlite3.connect(sqlite_path)
    scur = sconn.cursor()
    scur.execute("PRAGMA table_info(decisions);")
    cols = [c[1] for c in scur.fetchall()]
    if "user_id" not in cols:
        scur.execute("ALTER TABLE decisions ADD COLUMN user_id VARCHAR(64);")
    scur.execute("PRAGMA table_info(feedback);")
    cols = [c[1] for c in scur.fetchall()]
    if "user_id" not in cols:
        scur.execute("ALTER TABLE feedback ADD COLUMN user_id VARCHAR(64);")
    sconn.commit()
    sconn.close()
    print("Local SQLite agrisense.db updated with user_id for decisions and feedback.")
