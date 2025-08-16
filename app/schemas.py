from typing import Optional
from pydantic import BaseModel
from enum import Enum

class Role(str, Enum):
    USER = "USER"
    MANAGER = "MANAGER"
    ADMIN = "ADMIN"

class Visibility(str, Enum):
    PRIVATE = "PRIVATE"
    DEPARTMENT = "DEPARTMENT"
    PUBLIC = "PUBLIC"

class UserCreate(BaseModel):
    username: str
    password: str
    role: Optional[Role] = Role.USER
    department: Optional[str] = None

    class Config:
        schema_extra = {
            "example": {
                "username": "johndoe",
                "password": "secret123",
                "role": "USER",
                "department": "Sales"
            }
        }

class UserRead(BaseModel):
    id: int
    username: str
    role: Role
    department: str

    class Config:
        orm_mode = True

class UserRoleUpdate(BaseModel):
    role: Role

class LoginRequest(BaseModel):
    username: str
    password: str

class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"

class FileRead(BaseModel):
    id: int
    original_filename: str
    visibility: Visibility
    size: int
    content_type: str
    download_count: int
    metadata_extracted: bool
    author: Optional[str] = None
    title: Optional[str] = None
    creation_date: Optional[str] = None
    pages: Optional[int] = None
    paragraphs: Optional[int] = None
    tables: Optional[int] = None
    creator_program: Optional[str] = None

    class Config:
        orm_mode = True
