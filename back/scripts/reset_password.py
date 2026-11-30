"""Local password recovery. Run from back with the backend stopped."""
import asyncio
import sys
from getpass import getpass
from sqlalchemy import select, delete, text
from app.models.auth import User, LoginSession
from app.api.v1.auth import hasher
from infrastructure.database.session import DatabaseManager

async def main():
    if len(sys.argv) != 2:
        raise SystemExit("Usage: python -m scripts.reset_password USERNAME")
    username = sys.argv[1]
    password = getpass("New password: ")
    if not 12 <= len(password) <= 256:
        raise SystemExit("Password must contain 12-256 characters")
    if password != getpass("Confirm password: "):
        raise SystemExit("Passwords do not match")
    encoded = hasher.hash(password)
    db = DatabaseManager()
    await db.initialize()
    try:
        async with db.transaction() as session:
            await session.execute(text("BEGIN IMMEDIATE"))
            user = await session.scalar(select(User).where(User.username == username))
            if user is None:
                raise SystemExit("Account not found")
            user.password_hash = encoded
            await session.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
        print(f"Password reset successfully: {username}")
    finally:
        await db.close()

if __name__ == "__main__":
    asyncio.run(main())
