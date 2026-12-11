# ToDo и Short URL

В рамках задания я разработал два независимых микросервиса на FastAPI. ToDo хранит задачи и поддерживает их создание, просмотр, изменение и удаление. Short URL создаёт короткие ссылки, перенаправляет по идентификатору и возвращает сведения об исходном URL.

Для каждого сервиса я настроил отдельную базу SQLite и автоматическое создание таблицы при запуске. Приложения запускаются через Uvicorn на порту 80 внутри контейнера. Файлы баз хранятся в именованных томах `todo_data` и `shorturl_data`, подключённых к `/app/data`.

| Сервис | Swagger UI | Файл SQLite в контейнере |
| --- | --- | --- |
| ToDo | [localhost:8000/docs](http://localhost:8000/docs) | `/app/data/todo.db` |
| Short URL | [localhost:8001/docs](http://localhost:8001/docs) | `/app/data/shorturl.db` |

## Локальный запуск без Docker

Из корня проекта на macOS или Linux с Python 3.10 или новее:

```bash
python3 -m venv .venv
.venv/bin/python -m pip install -r todo_app/requirements.txt -r shorturl_app/requirements.txt
```

Команды для двух отдельных терминалов:

```bash
.venv/bin/python -m uvicorn todo_app.main:app --port 8000
```

```bash
.venv/bin/python -m uvicorn shorturl_app.main:app --port 8001
```

При локальном запуске базы создаются в `todo_app/data/` и `shorturl_app/data/`. Переменная `DATA_DIR` задаёт другой каталог для базы соответствующего сервиса.

## Сборка и запуск через Docker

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

В следующих запросах `SHORT_ID` заменяется на значение `short_id` из ответа `POST /shorten`. Ответ на первый запрос содержит статус редиректа и заголовок `Location`.

```bash
curl -i "http://localhost:8001/SHORT_ID"
curl -fsS "http://localhost:8001/stats/SHORT_ID"
```

## Что я проверил

Я запустил оба контейнера локально и проверил через `curl`, что открывается `/docs`, а эндпоинты отвечают на запросы. В ToDo я создал задачу, получил её в списке и по ID, затем изменил описание и статус. В Short URL я создал ссылку и проверил редирект `307` и ответ `/stats/{short_id}` с исходным URL.

Затем я перезапустил оба контейнера и пересоздал их с теми же томами. В обоих случаях задача и короткая ссылка остались доступны. В конце удаление задачи вернуло `204`, а повторный запрос по её ID вернул `404`.

Для повторной проверки из корня проекта предусмотрен скрипт. Нужны Docker, Bash, Python 3 и свободные порты 8000 и 8001.

```bash
bash scripts/check-docker.sh
```

Скрипт оставляет контейнеры `my-fastapi-todo` и `my-fastapi-shorturl` запущенными. Если они уже существуют, для повторного прогона их можно удалить командой `docker rm -f my-fastapi-todo my-fastapi-shorturl`. Именованные тома при этом сохранятся.

## Публикация и запуск готовых образов

После локальной проверки я загрузил исходники в публичный репозиторий GitHub и опубликовал оба образа с тегом `latest` на Docker Hub. Сборка и локальная проверка выполнены на `linux/arm64`.

- [Исходники на GitHub](https://github.com/zowoveme/my-fastapi-project)
- [Образ ToDo на Docker Hub](https://hub.docker.com/r/zowoveme/todo-service/tags)
- [Образ Short URL на Docker Hub](https://hub.docker.com/r/zowoveme/shorturl-service/tags)

Запуск опубликованных образов на совместимом хосте со свободными портами 8000 и 8001:

```bash
docker volume create todo_data
docker volume create shorturl_data
docker run -d -p 8000:80 -v todo_data:/app/data zowoveme/todo-service:latest
docker run -d -p 8001:80 -v shorturl_data:/app/data zowoveme/shorturl-service:latest
```
