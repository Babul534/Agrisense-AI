import os, asyncio
from dotenv import load_dotenv
load_dotenv()

from app.db.database import ping_db, _DATABASE_URL, engine
from sqlalchemy import text

async def run_audit():
    print("=== AUDIT ITEM 1: CONFIRM CONNECTION TO NEON DATABASE ===")
    try:
        await ping_db()
        print("Status: SUCCESS - Connected to Neon database successfully.")
        safe_url = _DATABASE_URL.split("@")[-1] if "@" in _DATABASE_URL else _DATABASE_URL
        print(f"Target Database Host: {safe_url}")
    except Exception as e:
        print(f"Status: FAIL - Connection error: {e}")
        import traceback
        traceback.print_exc()

    print("\n=== AUDIT ITEM 2: CONFIRM ALL EXPECTED TABLES EXIST ===")
    try:
        async with engine.connect() as conn:
            query = text("""
                SELECT table_name, column_name, data_type 
                FROM information_schema.columns 
                WHERE table_schema = 'public' 
                ORDER BY table_name, ordinal_position;
            """)
            res = await conn.execute(query)
            rows = res.fetchall()
            
            tables = {}
            for t_name, c_name, d_type in rows:
                tables.setdefault(t_name, []).append(f"{c_name} ({d_type})")
            
            print(f"Total tables found in public schema: {len(tables)}")
            for t_name, cols in tables.items():
                print(f"\nTable: '{t_name}'")
                for col in cols:
                    print(f"  - {col}")
                    
            expected = {"farms", "fields", "alembic_version"}
            missing = expected - set(tables.keys())
            if not missing:
                print("\nStatus: SUCCESS - All expected tables ('farms', 'fields', 'alembic_version') exist.")
            else:
                print(f"\nStatus: FAIL - Missing tables: {missing}")
    except Exception as e:
        print(f"Status: FAIL - Query error: {e}")
        import traceback
        traceback.print_exc()
        
    await engine.dispose()

if __name__ == "__main__":
    asyncio.run(run_audit())
