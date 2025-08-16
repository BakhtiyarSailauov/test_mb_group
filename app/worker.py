import os
from celery import Celery
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from app.config import settings
from app import models

celery = Celery(
    "worker",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

@celery.task(name="extract_metadata")
def extract_metadata(file_id: int):
    db_url = settings.DATABASE_URL
    if db_url.startswith("postgresql+asyncpg://"):
        db_url = db_url.replace("postgresql+asyncpg://", "postgresql://")
    elif db_url.startswith("sqlite+aiosqlite:///"):
        db_url = db_url.replace("sqlite+aiosqlite:///", "sqlite:///")
    engine = create_engine(db_url)
    Session = sessionmaker(bind=engine)
    session = Session()
    try:
        file = session.query(models.File).filter(models.File.id == file_id).first()
        if not file:
            return
        file_path = os.path.join("uploads", file.stored_filename)
        if not os.path.exists(file_path):
            return
        ext = file.original_filename.split(".")[-1].lower()
        if ext == "pdf":
            try:
                from PyPDF2 import PdfReader
                reader = PdfReader(file_path)
                file.pages = len(reader.pages)
                info = reader.metadata
                if info:
                    file.title = info.title if info.title else None
                    file.author = info.author if info.author else None
                    if info.creation_date:
                        file.creation_date = str(info.creation_date)
                    if hasattr(info, "producer") and info.producer:
                        file.creator_program = info.producer
                    elif hasattr(info, "creator") and info.creator:
                        file.creator_program = info.creator
            except Exception as e:
                print("PDF metadata extraction error:", e)
        elif ext in ("docx", "doc"):
            try:
                import docx
                doc = docx.Document(file_path)
                file.paragraphs = len(doc.paragraphs)
                file.tables = len(doc.tables)
                cp = doc.core_properties
                file.title = cp.title if cp.title else None
                file.author = cp.author if cp.author else None
                if cp.created:
                    file.creation_date = cp.created.strftime("%Y-%m-%d %H:%M:%S")
            except Exception as e:
                print("DOC/DOCX metadata extraction error:", e)
        file.metadata_extracted = True
        session.commit()
    except Exception as err:
        session.rollback()
        print("Metadata extraction task failed:", err)
    finally:
        session.close()
