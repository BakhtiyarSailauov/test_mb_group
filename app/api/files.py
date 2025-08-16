import os
from fastapi import APIRouter, Depends, HTTPException, UploadFile, File, Form, status
from fastapi.responses import FileResponse
from sqlalchemy import or_, and_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app import schemas, models
from app.database import get_session
from app.api.auth import get_current_user

router = APIRouter(prefix="/files", tags=["Files"])

ALLOWED_EXTENSIONS = {
    "USER": {"pdf"},
    "MANAGER": {"pdf", "doc", "docx"},
    "ADMIN": {"pdf", "doc", "docx"}
}
MAX_FILE_SIZE = {
    "USER": 10 * 1024 * 1024,       # 10 MB
    "MANAGER": 50 * 1024 * 1024,    # 50 MB
    "ADMIN": 100 * 1024 * 1024      # 100 MB
}
UPLOAD_DIR = "uploads"

@router.post("/upload", response_model=schemas.FileRead)
async def upload_file(visibility: schemas.Visibility = Form(...),
                      uploaded_file: UploadFile = File(...),
                      current_user: models.User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_session)):
    filename = uploaded_file.filename
    if not filename:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="No file provided")
    ext = filename.split(".")[-1].lower()
    if ext not in ALLOWED_EXTENSIONS.get(current_user.role, set()):
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File type not allowed for your role")
    if current_user.role == "USER" and visibility == schemas.Visibility.PUBLIC:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You are not allowed to create public files")
    os.makedirs(UPLOAD_DIR, exist_ok=True)
    base_name, _ = os.path.splitext(filename)
    unique_name = f"{base_name}_{os.urandom(8).hex()}.{ext}"
    stored_path = os.path.join(UPLOAD_DIR, unique_name)
    total_size = 0
    with open(stored_path, "wb") as out_file:
        while True:
            chunk = await uploaded_file.read(1024 * 1024)  # 1 MB at a time
            if not chunk:
                break
            total_size += len(chunk)
            if total_size > MAX_FILE_SIZE[current_user.role]:
                out_file.close()
                os.remove(stored_path)  # delete partial file
                raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="File exceeds allowed size for your role")
            out_file.write(chunk)
    file_obj = models.File(
        original_filename=filename,
        stored_filename=unique_name,
        content_type=uploaded_file.content_type or "application/octet-stream",
        size=total_size,
        visibility=visibility.value,
        owner_id=current_user.id
    )
    db.add(file_obj)
    await db.commit()
    await db.refresh(file_obj)
    try:
        from app.worker import extract_metadata
        extract_metadata.delay(file_obj.id)
    except Exception as e:
        print("Celery task dispatch error:", e)
    return file_obj

@router.get("/{file_id}", response_model=schemas.FileRead)
async def get_file_info(file_id: int,
                        current_user: models.User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_session)):
    file = await db.get(models.File, file_id)
    if file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    if current_user.role != "ADMIN":
        if file.owner_id == current_user.id:
            pass
        elif file.visibility == "PRIVATE":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        elif file.visibility == "DEPARTMENT":
            owner = await db.get(models.User, file.owner_id)
            if current_user.role == "MANAGER":
                if file.visibility != "DEPARTMENT":
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
            else:
                if owner is None or owner.department != current_user.department:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        elif file.visibility == "PUBLIC":
            pass
    return file

@router.get("/{file_id}/download")
async def download_file(file_id: int,
                        current_user: models.User = Depends(get_current_user),
                        db: AsyncSession = Depends(get_session)):
    file = await db.get(models.File, file_id)
    if file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    if current_user.role != "ADMIN":
        if file.owner_id == current_user.id:
            pass
        elif file.visibility == "PRIVATE":
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        elif file.visibility == "DEPARTMENT":
            owner = await db.get(models.User, file.owner_id)
            if current_user.role == "MANAGER":
                if file.visibility != "DEPARTMENT":
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
            else:
                if owner is None or owner.department != current_user.department:
                    raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Access denied")
        elif file.visibility == "PUBLIC":
            pass
    file.download_count += 1
    await db.commit()
    file_path = os.path.join(UPLOAD_DIR, file.stored_filename)
    if not os.path.exists(file_path):
        raise HTTPException(status_code=status.HTTP_500_INTERNAL_SERVER_ERROR, detail="File not found on server")
    return FileResponse(file_path, media_type=file.content_type, filename=file.original_filename)

@router.get("/")
async def list_files(current_user: models.User = Depends(get_current_user),
                     db: AsyncSession = Depends(get_session)):
    if current_user.role == "ADMIN":
        result = await db.execute(select(models.File))
        files = result.scalars().all()
        return files
    elif current_user.role == "MANAGER":
        result = await db.execute(
            select(models.File).join(models.User, models.File.owner_id == models.User.id).where(
                or_(
                    models.File.visibility == "PUBLIC",
                    models.File.visibility == "DEPARTMENT",
                    models.File.owner_id == current_user.id,
                    and_(models.User.department == current_user.department, models.File.visibility != "PRIVATE")
                )
            )
        )
        files = result.scalars().all()
        return files
    else:
        result = await db.execute(
            select(models.File).join(models.User, models.File.owner_id == models.User.id).where(
                or_(
                    models.File.visibility == "PUBLIC",
                    models.File.owner_id == current_user.id,
                    and_(models.File.visibility == "DEPARTMENT", models.User.department == current_user.department)
                )
            )
        )
        files = result.scalars().all()
        return files

@router.delete("/{file_id}")
async def delete_file(file_id: int,
                      current_user: models.User = Depends(get_current_user),
                      db: AsyncSession = Depends(get_session)):
    file = await db.get(models.File, file_id)
    if file is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="File not found")
    if current_user.role == "ADMIN":
        pass
    elif current_user.role == "MANAGER":
        owner = await db.get(models.User, file.owner_id)
        if owner is None or owner.department != current_user.department:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this file")
    else:
        if file.owner_id != current_user.id:
            raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not authorized to delete this file")
    file_path = os.path.join(UPLOAD_DIR, file.stored_filename)
    await db.delete(file)
    await db.commit()
    try:
        if os.path.exists(file_path):
            os.remove(file_path)
    except Exception as e:
        print("Warning: could not delete file from disk:", e)
    return {"detail": "File deleted successfully"}
