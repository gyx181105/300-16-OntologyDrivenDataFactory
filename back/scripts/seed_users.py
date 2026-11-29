"""Explicit local development seed; never overwrites existing users."""
import asyncio
import secrets
from sqlalchemy import select, text
from app.models.auth import User
from app.api.v1.auth import hasher
from infrastructure.database.session import DatabaseManager
from infrastructure.database.bootstrap import bootstrap

async def main():
    db = DatabaseManager()
    if db.settings.app.environment != "development":
        raise SystemExit("Development environment required")
    await db.initialize()
    created = []
    skipped = []
    try:
        await bootstrap(db)
        async with db.transaction() as session:
            await session.execute(text("BEGIN IMMEDIATE"))
            for role in ("admin", "operator", "reviewer"):
                existing = await session.scalar(select(User).where(User.username == role))
                if existing is not None:
                    skipped.append(role)
                    continue
                password = secrets.token_urlsafe(18)
                session.add(User(username=role, role=role, password_hash=hasher.hash(password)))
                created.append((role, password))
        for username, password in created:
            print(f"Username: {username}  Password: {password}")
        for username in skipped:
            print(f"Existing account preserved: {username}")
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())
