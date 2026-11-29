"""Run from back: uv run python -m scripts.create_user operator operator"""
import asyncio
import sys
from getpass import getpass
from sqlalchemy import select
from app.models.auth import User
from app.api.v1.auth import hasher
from infrastructure.database.session import DatabaseManager
from infrastructure.database.bootstrap import bootstrap

async def main():
    if len(sys.argv)!=3 or sys.argv[2] not in ("admin","operator","reviewer"):
        raise SystemExit("Usage: python -m scripts.create_user USERNAME ROLE")
    username,role=sys.argv[1:]
    if not username.strip() or len(username)>80:
        raise SystemExit("Invalid username")
    password=getpass("Password: ")
    if not 12<=len(password)<=256 or password!=getpass("Confirm password: "):
        raise SystemExit("Password mismatch or invalid length (12-256)")
    db=DatabaseManager()
    await db.initialize()
    try:
        await bootstrap(db)
        async with db.transaction() as session:
            if await session.scalar(select(User).where(User.username==username)):
                raise SystemExit("User already exists")
            session.add(User(username=username,role=role,password_hash=hasher.hash(password)))
    finally:
        await db.close()

if __name__=="__main__":
    asyncio.run(main())
