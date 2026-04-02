from pydantic import BaseModel, ConfigDict
from typing import Optional


# =============================================
# Задание 6.2: Модели пользователей
# =============================================

class UserBase(BaseModel):
    """Базовая модель пользователя."""
    username: str


class User(UserBase):
    """Модель пользователя с паролем (для регистрации)."""
    password: str


class UserInDB(UserBase):
    """Модель пользователя в БД (с хешем пароля)."""
    id: int
    hashed_password: str
    role: str = "user"

    model_config = ConfigDict(from_attributes=True)


class UserCreate(UserBase):
    """Модель для регистрации пользователя."""
    password: str
    role: str = "user"  # admin, user, guest


class UserLogin(BaseModel):
    """Модель для входа пользователя."""
    username: str
    password: str


class Token(BaseModel):
    """Модель токена доступа."""
    access_token: str
    token_type: str = "bearer"


# =============================================
# Задание 8.2: Модели Todo
# =============================================

class TodoBase(BaseModel):
    """Базовая модель задачи."""
    title: str
    description: Optional[str] = None


class TodoCreate(TodoBase):
    """Модель для создания задачи."""
    pass


class TodoUpdate(TodoBase):
    """Модель для обновления задачи."""
    completed: bool


class Todo(TodoBase):
    """Модель задачи для ответа."""
    id: int
    completed: bool

    model_config = ConfigDict(from_attributes=True)
