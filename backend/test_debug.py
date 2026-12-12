import asyncio
import os
import ssl
import time
import asyncpg
from dotenv import load_dotenv

load_dotenv()

async def main():
    db_url = os.environ.get("DATABASE_URL", "").replace("postgresql+asyncpg://", "postgresql://")
    if not db_url:
        raise RuntimeError("DATABASE_URL not set in .env")
    ctx = ssl.create_default_context()
    ctx.check_hostname = False
    ctx.verify_mode = ssl.CERT_NONE

    print("Step 1: Connecting without statement_cache_size...", flush=True)
    t0 = time.time()
    conn1 = await asyncpg.connect(
        dsn=db_url,
        ssl=ctx,
        timeout=30
    )
    print(f"Step 1 connected in {time.time()-t0:.2f}s!", flush=True)
    res = await conn1.fetchval("SELECT 1")
    print(f"SELECT 1 result: {res}", flush=True)

    print("Step 2: Testing prepared statement behavior on conn1...", flush=True)
    try:
        stmt1 = await conn1.prepare("SELECT 1 AS num")
        v1 = await stmt1.fetchval()
        print("stmt1:", v1, flush=True)
        stmt2 = await conn1.prepare("SELECT 2 AS num")
        v2 = await stmt2.fetchval()
        print("stmt2:", v2, flush=True)
    except Exception as e:
        print(f"Prepared statement error on conn1: {type(e)}: {e}", flush=True)
    await conn1.close()

    print("\nStep 3: Connecting with statement_cache_size=0...", flush=True)
    t0 = time.time()
    conn2 = await asyncpg.connect(
        dsn=db_url,
        ssl=ctx,
        statement_cache_size=0,
        timeout=30
    )
    print(f"Step 3 connected in {time.time()-t0:.2f}s!", flush=True)
    res2 = await conn2.fetchval("SELECT 2")
    print(f"SELECT 2 result: {res2}", flush=True)
    await conn2.close()

if __name__ == "__main__":
    asyncio.run(main())
