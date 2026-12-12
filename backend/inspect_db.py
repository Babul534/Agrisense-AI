from app.db.database import get_db_session, engine
from app.db.repository import _FarmRow
from app.models.user import UserORM
from sqlalchemy import text, inspect

insp = inspect(engine)
print("Tables:", insp.get_table_names())
for table in insp.get_table_names():
    cols = [c["name"] for c in insp.get_columns(table)]
    print(f"Table {table}: {cols}")

with get_db_session() as s:
    farms = s.query(_FarmRow).all()
    print("Farms count:", len(farms))
    for f in farms:
        print("Farm:", f.farm_id, f.owner_name, f.location)
    users = s.query(UserORM).all()
    print("Users count:", len(users))
    for u in users:
        print("User:", u.id, u.email, u.full_name)
