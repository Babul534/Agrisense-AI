import asyncio
import os
import sys
from dotenv import load_dotenv

load_dotenv()
url = os.environ.get("DATABASE_URL")
print("Original URL:", url)

# Let's test with asyncpg directly first
import asyncpg

async def test_asyncpg():
    # Parse URL without driver prefix
    clean_url = url.replace("postgresql+asyncpg://", "postgresql://")
    print("Testing asyncpg.connect directly with:", clean_url)
    try:
        conn = await asyncpg.connect(clean_url)
        res = await conn.fetchval("SELECT 1")
        print("asyncpg direct connect result:", res)
        await conn.close()
    except Exception as e:
        print("asyncpg direct connect error:", type(e), e)

asyncio.run(test_asyncpg())
