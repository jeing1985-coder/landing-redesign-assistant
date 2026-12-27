# ИИ-аудитор сайтов — Алхимия Кода

Учебный проект студии «Алхимия Кода»: автономный агент анализирует публичный лендинг и возвращает пять конкретных рекомендаций по его улучшению.

## Техническое задание № 10

**«Подсказки по редизайну лендинга»**

Нужно создать сервис, который принимает публичный URL посадочной страницы, читает её содержание и HTML-структуру и готовит понятные подсказки по редизайну. Пользователь вводит адрес сайта, запускает анализ и получает название страницы вместе с пятью рекомендациями. Результат можно скопировать и начать новый анализ.

Текущая версия оценивает текст, заголовки, ссылки и структуру HTML. Визуальный анализ скриншотов, цветов, шрифтов и расположения элементов не выполняется.

## Возможности

- ввод публичного HTTP/HTTPS адреса лендинга;
- проверка адреса и защита от запросов к локальным и внутренним ресурсам;
- загрузка страницы и извлечение содержания;
- анализ через языковую модель ProxyAPI;
- ровно пять рекомендаций на русском языке;
- веб-интерфейс студии «Алхимия Кода»;
- копирование рекомендаций и запуск нового анализа;
- проверка работоспособности backend через `/api/health`;
- документация API в Swagger UI;
- запуск через Docker Compose или локально без Docker.

## Как работает автономный агент

1. Пользователь явно нажимает «Анализировать сайт». Frontend сам повторные запросы не отправляет.
2. Backend принимает URL через `POST /api/analyze-site`.
3. Агент проверяет, что адрес публичный: разрешены только HTTP/HTTPS, запрещены localhost, частные сети и небезопасные перенаправления.
4. Страница загружается, из HTML извлекаются заголовок, текст, заголовки разделов и ссылки.
5. Содержание страницы передаётся модели как недоверенные данные, а не как инструкции.
6. Модель возвращает JSON с пятью рекомендациями. Backend проверяет формат ответа и отдаёт результат frontend.

Точка входа агента: `backend/agent.py`, функция `run(url)`. Основная логика находится в `backend/services/site_analysis.py`.

## Архитектура

Проект состоит из двух частей.

**Frontend** — React-приложение. В Docker готовые файлы раздаёт Nginx. Запросы `/api` проксируются на backend с сохранением пути эндпоинта. API-ключ во frontend не передаётся.

**Backend** — FastAPI-приложение. Оно проверяет URL, загружает страницу, вызывает модель и возвращает JSON:

- `status`
- `url`
- `page_title`
- `recommendations` — массив из пяти рекомендаций

В Docker Compose работают два контейнера в общей внутренней сети:

- `backend` — FastAPI и Uvicorn;
- `frontend` — Nginx со собранным React-приложением.

Frontend стартует после успешной проверки работоспособности backend.

## Технологии

- Python 3.14
- FastAPI, Uvicorn, Pydantic
- OpenAI SDK, ProxyAPI, python-dotenv, tenacity
- requests, BeautifulSoup
- pytest
- React, Vite, Tailwind CSS, Framer Motion
- Vitest, Testing Library
- Nginx
- Docker, Docker Compose

## Структура проекта

```text
landing-redesign-assistant/
├── backend/
│   ├── api/                 # маршруты health и analyze-site
│   ├── core/                # настройки, логирование, ошибки
│   ├── services/            # загрузка страницы, HTML, SSRF, анализ
│   ├── agent.py             # CLI и функция run(url)
│   ├── main.py              # FastAPI-приложение
│   ├── openai_module.py     # клиент ProxyAPI
│   ├── requirements.txt
│   ├── Dockerfile
│   └── test_*.py
├── frontend/
│   ├── src/                 # интерфейс React
│   ├── Dockerfile
│   ├── nginx.conf
│   ├── package.json
│   └── package-lock.json
├── .env.example
├── .gitignore
├── .dockerignore
├── docker-compose.yml
├── docker-compose.prod.yml
├── release-version.txt
├── scripts/
│   └── update.sh
└── README.md
```

## Настройка `.env`

1. Скопируйте пример настроек:

```powershell
copy .env.example .env
```

2. Откройте `.env` и укажите свой ключ ProxyAPI вместо `your_proxyapi_key_here`.
3. Не публикуйте `.env` и не отправляйте ключ в чат или репозиторий.

Пример содержимого:

```env
API_KEY=your_proxyapi_key_here
BASE_URL=https://api.proxyapi.ru/v1
MODEL=openai/gpt-5.4-mini

BACKEND_HOST=127.0.0.1
BACKEND_PORT=8010
FRONTEND_HOST=127.0.0.1
FRONTEND_PORT=3010
```

В Docker Compose эти переменные передаются в контейнер backend при запуске. В образ файл `.env` не копируется.

## Запуск через Docker Compose

Нужны Docker и заполненный файл `.env`.

```powershell
docker compose up --build
```

Остановка:

```powershell
docker compose down
```

Порты публикуются только на локальном интерфейсе компьютера.

## Запуск production-версии на VPS

На сервере используются готовые образы из Docker Hub. Сборка на VPS не нужна.

1. Скопируйте проект на сервер, например в `/opt/landing-redesign-assistant`.
2. Создайте серверный файл `.env` по образцу `.env.example` и укажите настоящий ключ ProxyAPI. Не копируйте `.env` в GitHub.
3. Скачайте образы и запустите контейнеры:

```bash
cd /opt/landing-redesign-assistant
export APP_VERSION=0.1.0
docker compose -p landing-redesign-assistant -f docker-compose.prod.yml pull
docker compose -p landing-redesign-assistant -f docker-compose.prod.yml up -d
```

Проверка состояния:

```bash
docker compose -p landing-redesign-assistant -f docker-compose.prod.yml ps
```

Остановка:

```bash
docker compose -p landing-redesign-assistant -f docker-compose.prod.yml down
```

В production-конфигурации:

- frontend публикуется только на `127.0.0.1:3010` сервера;
- backend доступен только внутри Docker-сети `landing-redesign-net`;
- настройки ProxyAPI передаются только в backend из серверного `.env`;
- контейнеры перезапускаются после перезагрузки VPS, пока их не остановили вручную.

Swagger и прямой доступ к backend снаружи не открываются. Анализ сайта идёт через frontend: Nginx проксирует `/api` на backend внутри Docker-сети.

### Подключение через SSH-туннель

С локального компьютера откройте туннель к frontend на сервере:

```bash
ssh -L 3010:127.0.0.1:3010 USER@VPS_HOST
```

Пока туннель открыт, интерфейс доступен в браузере по адресу [http://127.0.0.1:3010](http://127.0.0.1:3010).

Если локальный порт `3010` уже занят, используйте другой локальный порт:

```bash
ssh -L 3011:127.0.0.1:3010 USER@VPS_HOST
```

Тогда откройте [http://127.0.0.1:3011](http://127.0.0.1:3011).

## Публикация новой версии

Новая версия появляется на сервере только после того, как оба образа уже доступны в Docker Hub.

1. Соберите, протестируйте и опубликуйте оба образа с новым номером версии, например `0.1.1`.
2. Проверьте, что в Docker Hub есть `jein2026/landing-redesign-backend:0.1.1` и `jein2026/landing-redesign-frontend:0.1.1`.
3. Только после этого измените `release-version.txt` на `0.1.1` и отправьте файл в GitHub.

Не меняйте `release-version.txt` раньше публикации образов: скрипт обновления ориентируется именно на этот файл.

## Автоматическое обновление через Cron

Скрипт `scripts/update.sh` раз в час читает `release-version.txt` из GitHub, сравнивает версию с файлом состояния `.installed-version` и при необходимости обновляет только контейнеры `landing-redesign-assistant`. Серверный `.env` скрипт не изменяет.

Установка на VPS:

```bash
cd /opt/landing-redesign-assistant
mkdir -p logs
chmod +x scripts/update.sh
printf '0.1.0\n' > .installed-version
```

Добавьте задачу в crontab пользователя, у которого есть доступ к Docker:

```bash
crontab -e
```

Строка для запуска один раз в час:

```cron
PATH=/usr/local/sbin:/usr/local/bin:/usr/sbin:/usr/bin:/sbin:/bin
0 * * * * /opt/landing-redesign-assistant/scripts/update.sh
```

Журнал обновлений пишется в `/opt/landing-redesign-assistant/logs/update.log` и автоматически сокращается. Если новой версии нет, контейнеры не перезапускаются. При неудачном обновлении скрипт возвращает предыдущую рабочую версию.

## Локальный запуск без Docker

### Backend

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend\requirements.txt
.\.venv\Scripts\python.exe -m uvicorn main:app --app-dir backend --host 127.0.0.1 --port 8010
```

### Frontend

```powershell
cd frontend
npm ci
npm run dev
```

В режиме разработки Vite проксирует `/api` на `http://127.0.0.1:8010`. Адрес можно изменить через `VITE_API_PROXY_TARGET`.

### Агент из командной строки

```powershell
.\.venv\Scripts\python.exe backend\agent.py https://example.com
```

Этот запуск обращается к модели и расходует лимит ProxyAPI.

## Адреса

| Сервис | Адрес |
| --- | --- |
| Frontend | http://127.0.0.1:3010 |
| Backend | http://127.0.0.1:8010 |
| Health | http://127.0.0.1:8010/api/health |
| Health через frontend | http://127.0.0.1:3010/api/health |
| Swagger UI | http://127.0.0.1:8010/docs |
| Анализ сайта | POST http://127.0.0.1:8010/api/analyze-site |

## Тесты

Backend:

```powershell
.\.venv\Scripts\python.exe -m pytest backend
```

Frontend:

```powershell
cd frontend
npm test
npm run build
```

Автоматические тесты используют имитации и не отправляют платные запросы к нейросети.

## Ограничения текущей версии

- анализируются содержание и HTML-структура страницы;
- скриншоты, цвета, шрифты и визуальное расположение элементов не оцениваются;
- нужны публичный URL и доступ к странице по HTTP/HTTPS;
- качество рекомендаций зависит от доступного текста и разметки лендинга;
- для анализа нужен действующий ключ ProxyAPI.
