import os
import secrets
from datetime import datetime, timedelta

import jwt
import bcrypt
from fastapi import FastAPI, Depends, HTTPException, Request, status
from fastapi.security import HTTPBasic, HTTPBasicCredentials, HTTPBearer
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.openapi.utils import get_openapi
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.util import get_remote_address
from slowapi.errors import RateLimitExceeded
from dotenv import load_dotenv

from database import get_db_connection, init_db
from models import (
    UserCreate, UserLogin, Token, UserInDB,
    TodoCreate, TodoUpdate, Todo
)

# =============================================
# Загружаем переменные окружения
# =============================================
load_dotenv()

MODE = os.getenv("MODE", "DEV")
DOCS_USER = os.getenv("DOCS_USER", "admin")
DOCS_PASSWORD = os.getenv("DOCS_PASSWORD", "secret")
SECRET_KEY = os.getenv("SECRET_KEY", "supersecretkey")
ALGORITHM = os.getenv("ALGORITHM", "HS256")
ACCESS_TOKEN_EXPIRE_MINUTES = int(os.getenv("ACCESS_TOKEN_EXPIRE_MINUTES", "30"))

# Проверка корректности MODE
if MODE not in ["DEV", "PROD"]:
    raise ValueError(f"Недопустимое значение MODE: {MODE}. Допустимые значения: DEV, PROD")

# =============================================
# Инициализация FastAPI
# =============================================
# Отключаем стандартную документацию для кастомизации (Задание 6.3)
app = FastAPI(
    title="FastAPI Control Work",
    description="API с JWT-аутентификацией, RBAC и CRUD операциями",
    version="1.0.0",
    docs_url=None,
    redoc_url=None,
    openapi_url=None
)

# =============================================
# Задание 6.5: Rate Limiter
# =============================================
limiter = Limiter(key_func=get_remote_address)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)

# Схемы авторизации
security_basic = HTTPBasic()  # Для защиты документации
security_bearer = HTTPBearer()  # Для JWT (простой Bearer токен)


# =============================================
# Событие запуска приложения
# =============================================
@app.on_event("startup")
def startup_event():
    """Инициализация базы данных при запуске."""
    init_db()


# =============================================
# Задание 6.3: Защита/Отключение документации
# =============================================

def docs_auth(credentials: HTTPBasicCredentials):
    """Проверка учетных данных для доступа к документации."""
    correct_username = secrets.compare_digest(credentials.username, DOCS_USER)
    correct_password = secrets.compare_digest(credentials.password, DOCS_PASSWORD)
    if not (correct_username and correct_password):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect username or password",
            headers={"WWW-Authenticate": "Basic"},
        )
    return credentials


@app.get("/docs", include_in_schema=False)
def custom_swagger_ui_html(request: Request, credentials: HTTPBasicCredentials = Depends(security_basic)):
    """Защищенный эндпоинт Swagger UI (только DEV)."""
    if MODE == "PROD":
        raise HTTPException(status_code=404, detail="Not Found")
    docs_auth(credentials)
    return get_swagger_ui_html(openapi_url="/openapi.json", title="API Docs")


@app.get("/openapi.json", include_in_schema=False)
def get_open_api_endpoint(request: Request, credentials: HTTPBasicCredentials = Depends(security_basic)):
    """Защищенный эндпоинт OpenAPI JSON (только DEV)."""
    if MODE == "PROD":
        raise HTTPException(status_code=404, detail="Not Found")
    docs_auth(credentials)
    return get_openapi(title="FastAPI App", version="1.0.0", routes=app.routes)


# =============================================
# Задание 6.2, 6.4, 6.5: Вспомогательные функции
# =============================================

def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверка пароля против хеша."""
    return bcrypt.checkpw(plain_password.encode('utf-8'), hashed_password.encode('utf-8'))


def get_password_hash(password: str) -> str:
    """Генерация хеша пароля."""
    return bcrypt.hashpw(password.encode('utf-8'), bcrypt.gensalt()).decode('utf-8')


def create_access_token(data: dict, expires_delta: timedelta = None) -> str:
    """Создание JWT токена."""
    to_encode = data.copy()
    expire = datetime.utcnow() + (expires_delta or timedelta(minutes=ACCESS_TOKEN_EXPIRE_MINUTES))
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, SECRET_KEY, algorithm=ALGORITHM)
    return encoded_jwt


def get_user_from_db(username: str) -> dict | None:
    """Получение пользователя из БД по имени."""
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, username, password, role FROM users WHERE username = %s", (username,))
        user = cur.fetchone()
        cur.close()
        return user
    finally:
        conn.close()


def get_current_user(token_data: HTTPBearer = Depends(security_bearer)) -> dict:
    """Получение текущего пользователя из JWT токена."""
    credentials_exception = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Could not validate credentials",
        headers={"WWW-Authenticate": "Bearer"},
    )
    try:
        token = token_data.credentials
        payload = jwt.decode(token, SECRET_KEY, algorithms=[ALGORITHM])
        username: str = payload.get("sub")
        role: str = payload.get("role")
        if username is None or role is None:
            raise credentials_exception
    except jwt.InvalidTokenError:
        raise credentials_exception

    # Проверяем, существует ли пользователь в БД
    user = get_user_from_db(username)
    if user is None:
        raise credentials_exception

    return {"username": username, "role": role, "id": user["id"]}


# =============================================
# Задание 7.1: RBAC (Role-Based Access Control)
# =============================================

class RoleChecker:
    """Зависимость для проверки роли пользователя."""

    def __init__(self, allowed_roles: list):
        self.allowed_roles = allowed_roles

    def __call__(self, current_user: dict = Depends(get_current_user)) -> dict:
        if current_user["role"] not in self.allowed_roles:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Operation not permitted for this role"
            )
        return current_user


# =============================================
# Задание 6.5, 8.1: Регистрация пользователя
# =============================================

@app.post("/register", status_code=status.HTTP_201_CREATED, response_model=dict)
@limiter.limit("1/minute")
def register(request: Request, user: UserCreate):
    """
    Регистрация нового пользователя.
    
    - **username**: имя пользователя (обязательно)
    - **password**: пароль (обязательно)
    - **role**: роль (admin, user, guest), по умолчанию 'user'
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()

        # Проверка существования пользователя
        cur.execute("SELECT id FROM users WHERE username = %s", (user.username,))
        existing_user = cur.fetchone()

        if existing_user:
            raise HTTPException(status_code=409, detail="User already exists")

        # Хеширование пароля (Задание 6.2)
        hashed_password = get_password_hash(user.password)

        # Вставка нового пользователя (Задание 8.1)
        cur.execute(
            "INSERT INTO users (username, password, role) VALUES (%s, %s, %s)",
            (user.username, hashed_password, user.role)
        )
        conn.commit()
        return {"message": "New user created"}
    finally:
        conn.close()


# =============================================
# Задание 6.4, 6.5: Вход пользователя (JWT)
# =============================================

@app.post("/login", response_model=Token)
@limiter.limit("5/minute")
def login(request: Request, user: UserLogin):
    """
    Вход пользователя и получение JWT токена.
    
    - **username**: имя пользователя
    - **password**: пароль
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()

        # Поиск пользователя в БД
        cur.execute("SELECT id, username, password, role FROM users WHERE username = %s", (user.username,))
        db_user = cur.fetchone()

        # Пользователь не найден (Задание 6.5)
        if not db_user:
            raise HTTPException(status_code=404, detail="User not found")

        # Защита от тайминг-атак (Задание 6.2, 6.5)
        is_username_valid = secrets.compare_digest(user.username, db_user["username"])
        is_password_valid = verify_password(user.password, db_user["password"])

        if not (is_username_valid and is_password_valid):
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Authorization failed"
            )

        # Генерация JWT токена (Задание 6.4)
        access_token = create_access_token(
            data={"sub": db_user["username"], "role": db_user["role"]}
        )
        return {"access_token": access_token, "token_type": "bearer"}
    finally:
        conn.close()


# =============================================
# Задание 6.4: Защищенный ресурс
# =============================================

@app.get("/protected_resource")
def protected_resource(current_user: dict = Depends(get_current_user)):
    """
    Защищенный ресурс, доступный только аутентифицированным пользователям.
    """
    return {
        "message": "Access granted",
        "username": current_user["username"],
        "role": current_user["role"]
    }


# =============================================
# Задание 7.1, 8.2: CRUD для Todo с RBAC
# =============================================

@app.post("/todos", response_model=Todo, status_code=status.HTTP_201_CREATED)
def create_todo(todo: TodoCreate, current_user: dict = Depends(RoleChecker(["admin", "user"]))):
    """
    Создание новой задачи (admin, user).
    
    - **title**: заголовок задачи
    - **description**: описание (опционально)
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute(
            "INSERT INTO todos (title, description) VALUES (%s, %s) RETURNING id, title, description, completed",
            (todo.title, todo.description)
        )
        new_todo = cur.fetchone()
        conn.commit()
        return new_todo
    finally:
        conn.close()


@app.get("/todos/{todo_id}", response_model=Todo)
def get_todo(todo_id: int, current_user: dict = Depends(RoleChecker(["admin", "user", "guest"]))):
    """
    Получение задачи по ID (admin, user, guest).
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()
        cur.execute("SELECT id, title, description, completed FROM todos WHERE id = %s", (todo_id,))
        todo = cur.fetchone()
        if not todo:
            raise HTTPException(status_code=404, detail="Todo not found")
        return todo
    finally:
        conn.close()


@app.put("/todos/{todo_id}", response_model=Todo)
def update_todo(todo_id: int, todo: TodoUpdate, current_user: dict = Depends(RoleChecker(["admin", "user"]))):
    """
    Обновление задачи (admin, user).
    
    - **title**: новый заголовок
    - **description**: новое описание
    - **completed**: статус завершения
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()

        # Проверка существования задачи
        cur.execute("SELECT id FROM todos WHERE id = %s", (todo_id,))
        existing_todo = cur.fetchone()
        if not existing_todo:
            raise HTTPException(status_code=404, detail="Todo not found")

        cur.execute(
            "UPDATE todos SET title = %s, description = %s, completed = %s WHERE id = %s RETURNING id, title, description, completed",
            (todo.title, todo.description, todo.completed, todo_id)
        )
        updated_todo = cur.fetchone()
        conn.commit()
        return updated_todo
    finally:
        conn.close()


@app.delete("/todos/{todo_id}")
def delete_todo(todo_id: int, current_user: dict = Depends(RoleChecker(["admin"]))):
    """
    Удаление задачи (только admin).
    """
    conn = get_db_connection()
    try:
        cur = conn.cursor()

        # Проверка существования задачи
        cur.execute("SELECT id FROM todos WHERE id = %s", (todo_id,))
        existing_todo = cur.fetchone()
        if not existing_todo:
            raise HTTPException(status_code=404, detail="Todo not found")

        cur.execute("DELETE FROM todos WHERE id = %s", (todo_id,))
        conn.commit()
        return {"message": "Todo deleted successfully"}
    finally:
        conn.close()


# =============================================
# Задание 7.1: Эндпоинты для демонстрации RBAC
# =============================================

@app.get("/admin/only", response_model=dict)
def admin_only_endpoint(current_user: dict = Depends(RoleChecker(["admin"]))):
    """Эндпоинт только для администраторов."""
    return {"message": "Admin access granted", "username": current_user["username"]}


@app.get("/user/only", response_model=dict)
def user_only_endpoint(current_user: dict = Depends(RoleChecker(["admin", "user"]))):
    """Эндпоинт для пользователей и администраторов."""
    return {"message": "User access granted", "username": current_user["username"]}


@app.get("/guest/only", response_model=dict)
def guest_only_endpoint(current_user: dict = Depends(RoleChecker(["admin", "user", "guest"]))):
    """Эндпоинт для всех ролей (включая гостей)."""
    return {"message": "Guest access granted", "username": current_user["username"]}
