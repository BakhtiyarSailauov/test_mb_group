# File Storage API

Простое файловое хранилище с извлечением метаданных. Реализовано на **FastAPI**, с использованием **PostgreSQL/SQLite**, **Redis** и **Celery** для фоновой обработки задач.

## Возможности
- Регистрация и авторизация пользователей (JWT).
- Поддержка ролей: USER, MANAGER, ADMIN.
- Загрузка файлов с указанием уровня доступа (PRIVATE, DEPARTMENT, PUBLIC).
- Хранение и просмотр метаданных документов (PDF, DOCX).
- Асинхронное извлечение метаданных через Celery.
- Базовые примеры интеграции с Redis и PostgreSQL.
- Документация API в Swagger UI.

## Требования
- Python 3.10+
- pip / venv
- Redis (для Celery)
- PostgreSQL (для боевого режима) или SQLite (для локального запуска)

## Установка и запуск
```bash
1. Клонируем проект и переходим в папку
git clone <ссылка-на-репозиторий>
cd <папка-с-проектом>

2. Создаем и активируем виртуальное окружение
python -m venv .venv
.venv\Scripts\activate   # Windows
source .venv/bin/activate  # Linux/Mac

3. Устанавливаем зависимости
pip install -r requirements.txt

4. Создаем файл .env (пример содержимого):
echo DATABASE_URL=sqlite+aiosqlite:///./dev.db > .env
echo JWT_SECRET=devsecret >> .env
echo ADMIN_USERNAME=admin >> .env
echo ADMIN_PASSWORD=admin123 >> .env
echo ADMIN_DEPARTMENT=IT >> .env
echo CELERY_BROKER_URL=redis://localhost:6379/0 >> .env
echo CELERY_RESULT_BACKEND=redis://localhost:6379/0 >> .env

5. Запускаем Redis (только если установлен Docker)
docker run -d --name redis -p 6379:6379 redis:7

6. Запускаем сервер FastAPI
uvicorn app.main:app --reload

# (сервер будет доступен на http://127.0.0.1:8000, Swagger UI на http://127.0.0.1:8000/docs)

7. В другом терминале запускаем Celery-воркер
set PYTHONPATH=%cd%   # Windows
export PYTHONPATH=$(pwd)   # Linux/Mac
celery -A app.worker.celery worker --loglevel=info