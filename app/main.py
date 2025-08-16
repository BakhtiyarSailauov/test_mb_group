from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import models
from app.database import engine, AsyncSessionLocal
from app.config import settings
from app.api import auth, users, files

app = FastAPI(title="File Storage API",
              description="Simple file storage service with metadata extraction.",
              version="1.0")

app.include_router(auth.router)
app.include_router(users.router)
app.include_router(files.router)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

@app.on_event("startup")
async def startup_event():
    async with engine.begin() as conn:
        await conn.run_sync(models.Base.metadata.create_all)

    async with AsyncSessionLocal() as session:
        res = await session.execute(select(models.User.id).limit(1))
        exists = res.first()
        if not exists:
            from app.api.auth import pwd_context
            hashed_pw = pwd_context.hash(settings.ADMIN_PASSWORD)
            admin = models.User(
                username=settings.ADMIN_USERNAME,
                hashed_password=hashed_pw,
                role="ADMIN",
                department=settings.ADMIN_DEPARTMENT,
            )
            session.add(admin)
            await session.commit()
