from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from datetime import datetime, timedelta
import jwt

from app import schemas, models
from app.config import settings
from app.database import get_session
from sqlalchemy.ext.asyncio import AsyncSession
from passlib.context import CryptContext

router = APIRouter(prefix="/auth", tags=["Authentication"])

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/auth/login")
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")

async def get_current_user(token: str = Depends(oauth2_scheme), db: AsyncSession = Depends(get_session)) -> models.User:
    """Decode JWT token and retrieve current user."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        payload = jwt.decode(token, settings.JWT_SECRET, algorithms=["HS256"])
    except jwt.ExpiredSignatureError:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Token expired")
    except jwt.PyJWTError:
        raise credentials_exception
    user_id: int = payload.get("sub")
    if user_id is None:
        raise credentials_exception
    user = await db.get(models.User, user_id)
    if user is None:
        raise credentials_exception
    return user

@router.post("/login", response_model=schemas.TokenResponse)
async def login(login_data: schemas.LoginRequest, db: AsyncSession = Depends(get_session)):
    from sqlalchemy.future import select
    result = await db.execute(select(models.User).where(models.User.username == login_data.username))
    user = result.scalars().first()
    if user is None or not pwd_context.verify(login_data.password, user.hashed_password):
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Incorrect username or password")
    expire = datetime.utcnow() + timedelta(hours=24)
    to_encode = {"sub": user.id, "exp": expire}
    token = jwt.encode(to_encode, settings.JWT_SECRET, algorithm="HS256")
    return {"access_token": token, "token_type": "bearer"}

@router.get("/me", response_model=schemas.UserRead)
async def get_my_profile(current_user: models.User = Depends(get_current_user)):
    return current_user
