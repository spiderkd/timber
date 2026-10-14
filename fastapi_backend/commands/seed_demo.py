"""Idempotently seed only a dedicated fictional account, never a personal world."""
import asyncio
import os
import secrets

from fastapi_users.password import PasswordHelper
from sqlalchemy import select

from app.database import async_session_maker
from app.models import Entry, EntryType, Revision, User, World


async def main():
    async with async_session_maker() as db:
        email = "fictional-demo@example.com"
        user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user:
            print("Separate fictional demo account already exists; unchanged.")
            return
        password = os.environ.get("DEMO_PASSWORD") or secrets.token_urlsafe(24)
        user = User(email=email, hashed_password=PasswordHelper().hash(password), is_active=True, is_verified=True, is_superuser=False)
        db.add(user)
        await db.flush()
        world = World(owner_id=user.id, name="The Saltlands", description="Fictional demonstration only.")
        db.add(world)
        await db.flush()
        for title, kind, text in [("Mira Voss", EntryType.CHARACTER, "Mira keeps the lighthouse through the winter fog."), ("The Glass Guild", EntryType.FACTION, "The guild collects stories carried by the sea."), ("The lighthouse keeper", EntryType.JOURNAL, "Every evening, Mira climbed the hundred and twelve steps to light a lamp nobody at sea could see.")]:
            content = {"type": "doc", "content": [{"type": "paragraph", "content": [{"type": "text", "text": text}]}]}
            entry = Entry(owner_id=user.id, world_id=world.id, title=title, entry_type=kind, content=content, plain_text=text, revision_number=1)
            db.add(entry)
            await db.flush()
            db.add(Revision(entry_id=entry.id, number=1, title=title, content=content, plain_text=text, provenance="demo"))
        await db.commit()
        print(f"Fictional demo account: {email}")
        if not os.environ.get("DEMO_PASSWORD"):
            print(f"Generated demo password (shown only once): {password}")


if __name__ == "__main__":
    asyncio.run(main())
