from sqlalchemy import Column, Integer, String, ForeignKey, Boolean
from sqlalchemy.orm import relationship
from sqlalchemy.ext.declarative import declarative_base

Base = declarative_base()

class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(150), unique=True, nullable=False, index=True)
    hashed_password = Column(String, nullable=False)
    role = Column(String(10), nullable=False, default="USER")
    department = Column(String(100), nullable=False)

    files = relationship("File", back_populates="owner")

class File(Base):
    __tablename__ = "files"
    id = Column(Integer, primary_key=True, index=True)
    original_filename = Column(String, nullable=False)
    stored_filename = Column(String, nullable=False, unique=True)
    content_type = Column(String(50), nullable=False)
    size = Column(Integer, nullable=False)
    visibility = Column(String(20), nullable=False)
    owner_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    download_count = Column(Integer, nullable=False, default=0)
    metadata_extracted = Column(Boolean, nullable=False, default=False)
    author = Column(String(200))
    title = Column(String(300))
    creation_date = Column(String(100))
    pages = Column(Integer)
    paragraphs = Column(Integer)
    tables = Column(Integer)
    creator_program = Column(String(100))

    owner = relationship("User", back_populates="files")
