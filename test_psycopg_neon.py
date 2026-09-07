import os, sys, traceback
from dotenv import load_dotenv
load_dotenv()

from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

raw = os.environ.get("DATABASE_URL", "")
url = (
    raw.replace("postgresql+asyncpg://", "postgresql+psycopg://")
    .replace("&channel_binding=require", "")
    .replace("?channel_binding=require", "")
)
if "sslmode=" not in url and "ssl=" in url:
    url = url.replace("ssl=require", "sslmode=require")

print("Testing URL:", url.split("@")[-1])
try:
    engine = create_engine(url, connect_args={"connect_timeout": 10})
    Session = sessionmaker(bind=engine)
    with Session() as s:
        cnt = s.execute(text("SELECT count(*) FROM farms")).scalar()
        print("SUCCESS! Farms count in Neon:", cnt)
except Exception as e:
    print("FAILED with exception:")
    traceback.print_exc()
