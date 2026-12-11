# ToDo и Short URL

Два независимых API на FastAPI. Каждый сервис использует свой файл SQLite и создаёт таблицу при запуске.

| Сервис | Swagger UI | Файл SQLite в контейнере |
| --- | --- | --- |
| ToDo | [localhost:8000/docs](http://localhost:8000/docs) | `/app/data/todo.db` |
| Short URL | [localhost:8001/docs](http://localhost:8001/docs) | `/app/data/shorturl.db` |

## Локальный запуск без Docker

Требуется Python 3.10 или новее. Выполните команды из корня проекта.

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r todo_app/requirements.txt -r shorturl_app/requirements.txt
```

Запустите сервисы в двух терминалах.

```bash
.venv/bin/python -m uvicorn todo_app.main:app --port 8000
```

```bash
.venv/bin/python -m uvicorn shorturl_app.main:app --port 8001
```

При локальном запуске базы создаются в `todo_app/data/` и `shorturl_app/data/`. Переменная `DATA_DIR` задаёт другой каталог для базы соответствующего сервиса.

## Запуск через Docker

```bash
docker build -t todo-service:latest todo_app/
docker build -t shorturl-service:latest shorturl_app/
docker volume create todo_data
docker volume create shorturl_data

docker run -d --name my-fastapi-todo -p 8000:80 -v todo_data:/app/data todo-service:latest
docker run -d --name my-fastapi-shorturl -p 8001:80 -v shorturl_data:/app/data shorturl-service:latest
```

Оба контейнера записывают данные в именованные тома. После удаления контейнеров их можно запустить повторно с теми же командами `docker run` и использовать сохранённые данные.

## Эндпоинты

| Сервис | Метод и путь | Результат |
| --- | --- | --- |
| ToDo | `POST /items` | Создаёт задачу и возвращает её с ID (201). |
| ToDo | `GET /items` | Возвращает список задач (200). |
| ToDo | `GET /items/{item_id}` | Возвращает задачу по ID (200). |
| ToDo | `PUT /items/{item_id}` | Заменяет поля задачи и возвращает её (200). |
| ToDo | `DELETE /items/{item_id}` | Удаляет задачу (204). |
| Short URL | `POST /shorten` | Принимает HTTP или HTTPS URL и возвращает `short_id`, `full_url` и `short_url` (201). |
| Short URL | `GET /{short_id}` | Возвращает редирект на полный URL (307). |
| Short URL | `GET /stats/{short_id}` | Возвращает JSON с `short_id` и `full_url` (200). |

Для POST и PUT в ToDo поле `title` обязательно, `description` по умолчанию равно `null`, `completed` равно `false`. Запросы по неизвестному ID возвращают 404.

```bash
curl -fsS -H 'Content-Type: application/json' \
  -d '{"title":"Проверить ToDo"}' http://localhost:8000/items
curl -fsS http://localhost:8000/items

curl -fsS -H 'Content-Type: application/json' \
  -d '{"url":"https://example.org/articles/fastapi"}' http://localhost:8001/shorten
```

Подставьте полученный `short_id` в следующие команды. Первая покажет HTTP-статус редиректа и заголовок `Location`.

```bash
curl -i "http://localhost:8001/SHORT_ID"
curl -fsS "http://localhost:8001/stats/SHORT_ID"
```

## Проверка контейнеров

Для полной проверки через `curl` на macOS или Linux нужны Docker, Bash и Python 3. Освободите порты 8000 и 8001 перед запуском.

```bash
bash scripts/check-docker.sh
```

Скрипт собирает и запускает образы, проверяет Swagger UI и API, перезапускает контейнеры и пересоздаёт их с теми же томами. После обеих операций он сверяет значения тестовой задачи и короткой ссылки. В конце проверяет удаление задачи. Контейнеры остаются запущенными. Если они уже были созданы этими инструкциями, перед повторной проверкой остановите и удалите их следующими командами.

```bash
docker stop my-fastapi-todo my-fastapi-shorturl
docker rm my-fastapi-todo my-fastapi-shorturl
```

## Публикация и запуск образов из Docker Hub

Подставьте свой логин Docker Hub вместо `YOUR_DOCKERHUB_USERNAME`.

```bash
DOCKERHUB_USER=YOUR_DOCKERHUB_USERNAME
docker login
docker tag todo-service:latest "$DOCKERHUB_USER/todo-service:latest"
docker tag shorturl-service:latest "$DOCKERHUB_USER/shorturl-service:latest"
docker push "$DOCKERHUB_USER/todo-service:latest"
docker push "$DOCKERHUB_USER/shorturl-service:latest"
```

Если репозитории на Docker Hub создаются вручную, задайте им имена `todo-service` и `shorturl-service` и выберите публичный доступ. Для запуска опубликованных образов выполните следующие команды на хосте с подходящей архитектурой и свободными портами.

```bash
docker volume create todo_data
docker volume create shorturl_data
docker run -d -p 8000:80 -v todo_data:/app/data "$DOCKERHUB_USER/todo-service:latest"
docker run -d -p 8001:80 -v shorturl_data:/app/data "$DOCKERHUB_USER/shorturl-service:latest"
```

## Публикация кода на GitHub

После локальной проверки создайте пустой публичный репозиторий `my-fastapi-project` через [GitHub](https://github.com/new), затем из корня проекта выполните команды, подставив свой логин.

```bash
git init -b main
git add .
git commit -m "Implement ToDo and Short URL FastAPI services"
git remote add origin https://github.com/YOUR_GITHUB_USERNAME/my-fastapi-project.git
git push -u origin main
```
