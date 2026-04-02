# FastAPI Control Work 🐝

Приложение FastAPI с JWT-аутентификацией, RBAC и CRUD операциями.

## 📋 Выполненные задания

- **6.2** — Аутентификация с хешированием паролей (PassLib + Bcrypt)
- **6.3** — Защита документации (DEV/PROD режимы)
- **6.4** — JWT-аутентификация
- **6.5** — Регистрация, логин, Rate Limiting
- **7.1** — RBAC (роли: admin, user, guest)
- **8.1** — Таблица users в PostgreSQL
- **8.2** — CRUD для Todo

## 🚀 Установка и запуск

### 1. Установка зависимостей

```bash
pip install -r requirements.txt
```

### 2. Настройка переменных окружения

Скопируйте `.env.example` в `.env` и настройте значения:

```bash
# Для Linux/Mac
cp .env.example .env

# Для Windows (PowerShell)
Copy-Item .env.example .env
```

### 3. Запуск сервера

```bash
uvicorn main:app --reload
```

Сервер запустится на `http://localhost:8000`

## 🧪 Тестирование API

### Регистрация пользователя

```bash
curl -X POST http://localhost:8000/register \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "qwerty123"}'
```

**Ответ (201):**
```json
{"message": "New user created"}
```

### Вход (получение JWT токена)

```bash
curl -X POST http://localhost:8000/login \
  -H "Content-Type: application/json" \
  -d '{"username": "alice", "password": "qwerty123"}'
```

**Ответ (200):**
```json
{
  "access_token": "eyJhbGci...",
  "token_type": "bearer"
}
```

### Доступ к защищенному ресурсу

```bash
curl http://localhost:8000/protected_resource \
  -H "Authorization: Bearer <your_token>"
```

### CRUD операции с Todo

**Создание задачи:**
```bash
curl -X POST http://localhost:8000/todos \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your_token>" \
  -d '{"title": "Buy groceries", "description": "Milk, eggs, bread"}'
```

**Получение задачи:**
```bash
curl http://localhost:8000/todos/1 \
  -H "Authorization: Bearer <your_token>"
```

**Обновление задачи:**
```bash
curl -X PUT http://localhost:8000/todos/1 \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer <your_token>" \
  -d '{"title": "Updated", "description": "New desc", "completed": true}'
```

**Удаление задачи (только admin):**
```bash
curl -X DELETE http://localhost:8000/todos/1 \
  -H "Authorization: Bearer <admin_token>"
```

### Доступ к документации (только DEV режим)

```bash
curl -u admin:secret http://localhost:8000/docs
```

## 📁 Структура проекта

```
FastApiKR3/
├── main.py           # Основное приложение, эндпоинты
├── models.py         # Pydantic модели
├── database.py       # Подключение к БД, инициализация таблиц
├── requirements.txt  # Зависимости
├── .env              # Переменные окружения (не коммитить)
├── .env.example      # Шаблон переменных окружения
└── README.md         # Документация
```

## 🔐 Роли и разрешения

| Роль    | /todos (POST) | /todos (GET) | /todos (PUT) | /todos (DELETE) | /admin/only |
|---------|---------------|--------------|--------------|-----------------|-------------|
| admin   | ✅            | ✅           | ✅           | ✅              | ✅          |
| user    | ✅            | ✅           | ✅           | ❌              | ❌          |
| guest   | ❌            | ✅           | ❌           | ❌              | ❌          |

## ⚙️ Переменные окружения

| Переменная               | Описание                          | По умолчанию     |
|--------------------------|-----------------------------------|------------------|
| `MODE`                   | Режим работы (DEV/PROD)           | `DEV`            |
| `SECRET_KEY`             | Секретный ключ для JWT            | `supersecretkey` |
| `ALGORITHM`              | Алгоритм JWT                      | `HS256`          |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Время жизни токена (мин)      | `30`             |
| `DOCS_USER`              | Логин для документации            | `admin`          |
| `DOCS_PASSWORD`          | Пароль для документации           | `secret`         |
| `DB_HOST`                | Хост PostgreSQL                   | `localhost`      |
| `DB_PORT`                | Порт PostgreSQL                   | `5432`           |
| `DB_USER`                | Пользователь PostgreSQL           | `postgres`       |
| `DB_PASSWORD`            | Пароль PostgreSQL                 | `postgres`       |
| `DB_NAME`                | Имя базы данных                   | `postgres`       |

## 📝 Заметки

- В режиме `PROD` документация (`/docs`, `/openapi.json`, `/redoc`) возвращает `404`
- Rate limiting: `/register` — 1 запрос/мин, `/login` — 5 запросов/мин
- Пароли хранятся в хешированном виде (bcrypt)
