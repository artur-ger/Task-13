import pytest
from httpx import AsyncClient
from main_api import app
from database_operations import StudentDB
import os
import asyncio
from sqlalchemy.orm import sessionmaker


# Используем временную БД для тестов
TEST_DB = "test_students.db"

@pytest.fixture(scope="session", autouse=True)
def cleanup_test_db():
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)
    yield
    if os.path.exists(TEST_DB):
        os.remove(TEST_DB)

# Фикстура для создания тестового клиента
@pytest.fixture(scope="function")
async def client():
    # Создаём временную БД в памяти (лучше, чем файл)
    from models import Base
    from sqlalchemy import create_engine
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(bind=engine)

    # Подменяем БД в приложении (если нужно)
    # Но лучше передавать напрямую в StudentDB
    test_db = StudentDB(db_url="sqlite:///:memory:")
    # Если в StudentDB есть метод для установки engine — используйте его
    # Или замените engine вручную
    test_db.engine = engine
    test_db.session = sessionmaker(bind=engine)()

    # Заменяем БД в app (если вы обращаетесь к app.state.db)
    # Но в ваших тестах вы не используете app.state.db — вы создали test_db

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac


# Фикстура для получения токена
@pytest.fixture(scope="function")
async def auth_token(client):
    # Регистрация
    await client.post("/auth/register", json={"username": "testuser", "password": "123456"})
    # Вход
    response = await client.post("/auth/login", json={"username": "testuser", "password": "123456"})
    return response.json()["token"]

# === ТЕСТЫ ===

@pytest.mark.asyncio
async def test_register_user(client):
    response = await client.post("/auth/register", json={"username": "user1", "password": "pass1"})
    assert response.status_code == 200
    assert response.json()["message"] == "User registered successfully"

@pytest.mark.asyncio
async def test_register_duplicate_user(client):
    await client.post("/auth/register", json={"username": "user2", "password": "pass2"})
    response = await client.post("/auth/register", json={"username": "user2", "password": "pass2"})
    assert response.status_code == 400
    assert response.json()["detail"] == "Username already exists"

@pytest.mark.asyncio
async def test_login_user(auth_token):
    assert auth_token is not None
    assert isinstance(auth_token, str)

@pytest.mark.asyncio
async def test_login_invalid_credentials(client):
    response = await client.post("/auth/login", json={"username": "wrong", "password": "wrong"})
    assert response.status_code == 401
    assert response.json()["detail"] == "Invalid credentials"

@pytest.mark.asyncio
async def test_get_students_unauthorized(client):
    response = await client.get("/students/")
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_get_students_authorized(client, auth_token):
    response = await client.get("/students/", headers={"Authorization": f"Bearer {auth_token}"})
    assert response.status_code == 200
    assert isinstance(response.json(), list)

@pytest.mark.asyncio
async def test_create_student(client, auth_token):
    student_data = {
        "last_name": "Тестов",
        "first_name": "Тест",
        "faculty": "ФПМИ",
        "subject": "Информатика",
        "score": 95.0
    }
    response = await client.post(
        "/students/",
        json=student_data,
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert response.status_code == 200
    data = response.json()
    assert data["last_name"] == "Тестов"
    assert data["score"] == 95.0

@pytest.mark.asyncio
async def test_create_student_unauthorized(client):
    student_data = {"last_name": "Тест", "first_name": "Тест", "faculty": "ФПМИ", "subject": "Математика", "score": 80.0}
    response = await client.post("/students/", json=student_data)
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_load_csv_unauthorized(client):
    response = await client.post("/load-csv/", json="students.csv")
    assert response.status_code == 401

@pytest.mark.asyncio
async def test_load_csv_authorized(client, auth_token):
    # Даже если файла нет — фоновая задача стартует
    response = await client.post(
        "/load-csv/",
        json="students.csv",
        headers={"Authorization": f"Bearer {auth_token}"}
    )
    assert response.status_code == 200
    assert "background" in response.json()["message"]