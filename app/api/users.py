from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app import schemas, models
from app.database import get_session
from app.api.auth import get_current_user

router = APIRouter(prefix="/users", tags=["Users"])

@router.get("/", response_model=list[schemas.UserRead])
async def list_users(department: str = None,
                     current_user: models.User = Depends(get_current_user),
                     db: AsyncSession = Depends(get_session)):
    if current_user.role == "ADMIN":
        if department:
            result = await db.execute(select(models.User).where(models.User.department == department))
        else:
            result = await db.execute(select(models.User))
        users = result.scalars().all()
        return users
    elif current_user.role == "MANAGER":
        result = await db.execute(select(models.User).where(models.User.department == current_user.department))
        users = result.scalars().all()
        return users
    else:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")

@router.post("/", response_model=schemas.UserRead)
async def create_user(new_user: schemas.UserCreate,
                      current_user: models.User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_session)):
    if current_user.role not in ("ADMIN", "MANAGER"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    existing = await db.execute(select(models.User).where(models.User.username == new_user.username))
    if existing.scalars().first():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Username already taken")
    role = new_user.role.value if new_user.role else "USER"
    dept = new_user.department if new_user.department else current_user.department
    if current_user.role == "MANAGER":
        role = "USER"
        dept = current_user.department
    from app.api.auth import pwd_context
    hashed_pw = pwd_context.hash(new_user.password)
    user_obj = models.User(username=new_user.username, hashed_password=hashed_pw, role=role, department=dept)
    db.add(user_obj)
    await db.commit()
    await db.refresh(user_obj)
    return user_obj

@router.get("/{user_id}", response_model=schemas.UserRead)
async def get_user_detail(user_id: int,
                          current_user: models.User = Depends(get_current_user),
                          db: AsyncSession = Depends(get_session)):
    if current_user.role not in ("ADMIN", "MANAGER"):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    user = await db.get(models.User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if current_user.role == "MANAGER" and user.department != current_user.department:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to access this user")
    return user

@router.put("/{user_id}/role", response_model=schemas.UserRead)
async def update_user_role(user_id: int, role_data: schemas.UserRoleUpdate,
                           current_user: models.User = Depends(get_current_user),
                           db: AsyncSession = Depends(get_session)):
    if current_user.role != "ADMIN":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized")
    user = await db.get(models.User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    user.role = role_data.role.value
    await db.commit()
    await db.refresh(user)
    return user
