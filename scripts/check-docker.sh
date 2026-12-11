#!/usr/bin/env bash
set -euo pipefail

cd "$(dirname "$0")/.."

todo=http://localhost:8000
shorturl=http://localhost:8001
todo_container=my-fastapi-todo
short_container=my-fastapi-shorturl

wait_for_api() {
    for attempt in {1..30}; do
        if curl -fsS "$1/openapi.json" >/dev/null 2>&1; then
            return
        fi
        sleep 1
    done
    docker logs "$2"
    return 1
}

json_field() {
    python3 -c 'import json, sys; print(json.load(sys.stdin)[sys.argv[1]])' "$1"
}

assert_status() {
    local expected=$1
    shift
    local actual
    actual=$(curl -sS -o /dev/null -w '%{http_code}' "$@")
    if [[ "$actual" != "$expected" ]]; then
        printf 'Ожидался HTTP %s, получен %s\n' "$expected" "$actual" >&2
        return 1
    fi
}

start_services() {
    docker run -d --name "$todo_container" -p 8000:80 -v todo_data:/app/data todo-service:latest
    docker run -d --name "$short_container" -p 8001:80 -v shorturl_data:/app/data shorturl-service:latest
    wait_for_api "$todo" "$todo_container"
    wait_for_api "$shorturl" "$short_container"
}

assert_persistence() {
    local saved_task saved_link
    saved_task=$(curl -fsS "$todo/items/$task_id")
    saved_link=$(curl -fsS "$shorturl/stats/$short_id")
    [[ "$saved_task" == "$updated" ]]
    [[ "$saved_link" == "$stats" ]]
    printf 'Сохранённая задача: %s\nСохранённая ссылка: %s\n' "$saved_task" "$saved_link"
}

docker info >/dev/null
for container in "$todo_container" "$short_container"; do
    if docker container inspect "$container" >/dev/null 2>&1; then
        printf 'Контейнер %s уже существует. Для повторной проверки удалите проверочные контейнеры по инструкции в README.\n' "$container" >&2
        exit 1
    fi
done
docker build -t todo-service:latest todo_app/
docker build -t shorturl-service:latest shorturl_app/
docker volume create todo_data
docker volume create shorturl_data
start_services

assert_status 200 "$todo/docs"
assert_status 200 "$shorturl/docs"
printf '\nSwagger UI обоих сервисов доступен.\n'

created=$(curl -fsS -H 'Content-Type: application/json' -d '{"title":"Docker check"}' "$todo/items")
task_id=$(json_field id <<<"$created")
[[ "$(json_field completed <<<"$created")" == False ]]
[[ "$(curl -fsS "$todo/items/$task_id")" == "$created" ]]
curl -fsS "$todo/items" | python3 -c '
import json, sys
assert any(item["id"] == int(sys.argv[1]) for item in json.load(sys.stdin))
' "$task_id"
updated=$(curl -fsS -X PUT -H 'Content-Type: application/json' \
    -d '{"title":"Docker check","description":"Persistent task","completed":true}' "$todo/items/$task_id")
[[ "$(json_field completed <<<"$updated")" == True ]]
[[ "$(json_field description <<<"$updated")" == 'Persistent task' ]]
printf 'ToDo POST, GET, PUT: %s\n' "$updated"

full_url='https://example.org/articles/fastapi?source=docker'
link=$(curl -fsS -H 'Content-Type: application/json' \
    -d '{"url":"https://example.org/articles/fastapi?source=docker"}' "$shorturl/shorten")
short_id=$(json_field short_id <<<"$link")
[[ "$(json_field short_url <<<"$link")" == "$shorturl/$short_id" ]]
redirect=$(curl -fsS -o /dev/null -w '%{http_code} %{redirect_url}' "$shorturl/$short_id")
[[ "$redirect" == "307 $full_url" ]]
stats=$(curl -fsS "$shorturl/stats/$short_id")
[[ "$(json_field full_url <<<"$stats")" == "$full_url" ]]
assert_status 404 "$shorturl/stats/missing-id"
assert_status 404 "$shorturl/missing-id"
assert_status 422 -H 'Content-Type: application/json' -d '{"url":"invalid"}' "$shorturl/shorten"
printf 'Short URL POST, GET и stats: %s\nРедирект: %s\n' "$link" "$redirect"

docker restart "$todo_container" "$short_container"
wait_for_api "$todo" "$todo_container"
wait_for_api "$shorturl" "$short_container"
printf '\nДанные после перезапуска контейнеров\n'
assert_persistence

docker rm -f "$todo_container" "$short_container"
start_services
printf '\nДанные после пересоздания контейнеров с теми же томами\n'
assert_persistence

assert_status 204 -X DELETE "$todo/items/$task_id"
assert_status 404 "$todo/items/$task_id"
printf '\nToDo DELETE вернул 204. Все проверки пройдены.\n'
