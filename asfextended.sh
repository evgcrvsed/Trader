#!/usr/bin/env bash
# ASFExtended на своём сервере: поставить, обновить, перезапустить. Запускать от root, рядом появится папка ASFExtended.
#
#   bash asfextended.sh               скачать последнюю версию с GitHub и запустить или перезапустить бота
#   bash asfextended.sh bot.site.ru   то же и открыть кабинет по https на своём домене
#   bash asfextended.sh password      сменить пароль кабинета
#   bash asfextended.sh auto          обновляться самому: раз в 5 минут смотреть, нет ли новой версии
#   bash asfextended.sh manual        снова обновлять только вручную
#
# Если на сервере стоит «Любимая ферма» со своим доменом, кабинет откроется на том же домене, но на другом порту.
# Сама игра при этом не меняется: бот только читает сертификат, который она уже получила.
# База и ключ к ней живут внутри Docker, обновление их не трогает. Копия базы перед ним ложится в ASFExtended/backups.
[ -n "${BASH_VERSION:-}" ] || exec bash "$0" "$@"
set -Eeuo pipefail

REPO="${ASFEXTENDED_REPO:-https://github.com/evgcrvsed/ASFExtended.git}"
unset DOMAIN PORT CERT COMPOSE_FILE COMPOSE_PROJECT_NAME COMPOSE_PROFILES    # настройки берём только из файла ASFExtended/.env

say()   { printf '\033[1;32m%s\033[0m\n' "$*"; }
warn()  { printf '\033[1;33m%s\033[0m\n' "$*"; }
fail()  { printf '\n\033[1;31m%s\033[0m\n' "$*" >&2; exit 1; }
quiet() { "$@" >"$log" 2>&1 || { tail -n 25 "$log"; return 1; }; }          # подробности видны, только если что-то не вышло

compose() { (cd "$dir" && docker compose "$@"); }                           # какие файлы брать, записано в .env
g()       { git -c safe.directory='*' -c gc.autoDetach=false -c maintenance.autoDetach=false -C "$dir" "$@"; }
get()     { sed -n "s/^$1=//p" "$dir/.env" 2>/dev/null | tail -n 1; }
put()     {
  touch "$dir/.env"
  { grep -v "^$1=" "$dir/.env" || true; [ -z "$2" ] || echo "$1=$2"; } >"$dir/.env.new"
  mv "$dir/.env.new" "$dir/.env"
}
busy()    { (exec 3<>"/dev/tcp/127.0.0.1/$1") 2>/dev/null; }

prepare() {
  if ! command -v git >/dev/null || ! command -v curl >/dev/null; then
    say "Ставлю git и curl…"
    quiet apt-get update && quiet apt-get install -y git curl || fail "Поставь git и curl и запусти скрипт ещё раз."
  fi
  if ! docker compose version >/dev/null 2>&1; then
    say "Ставлю Docker официальным скриптом get.docker.com…"
    curl -fsSL https://get.docker.com -o "$log.sh" && sh "$log.sh" || fail "Docker не поставился, причина выше."
  fi
  docker info >/dev/null 2>&1 || fail "Docker не отвечает. Проверь: systemctl status docker"
}

download() {
  if [ ! -d "$dir/.git" ]; then
    say "Скачиваю бота с GitHub…"
    quiet git clone --quiet --depth 1 "$REPO" "$dir" || fail "Скачать не получилось, причина выше."
  elif [ -z "${OLD_VERSION:-}" ]; then
    say "Скачиваю последнюю версию с GitHub…"
    OLD_VERSION="$(g rev-parse HEAD)"
    if quiet g fetch --quiet --depth 1 "$REPO" main; then g reset --quiet --hard FETCH_HEAD
    else warn "GitHub не ответил, запускаю ту версию, что уже стоит."; fi
  fi
  if [ "$dir" != "$here" ] && ! cmp -s "$dir/asfextended.sh" "$here/asfextended.sh" && bash -n "$dir/asfextended.sh"; then    # скрипт обновляет и себя
    cp "$dir/asfextended.sh" "$here/asfextended.sh.new" && mv "$here/asfextended.sh.new" "$here/asfextended.sh"
    OLD_VERSION="${OLD_VERSION:-new}" exec bash "$here/asfextended.sh" "$@"
  fi
}

game_cert() {                                                               # самый свежий сертификат, который получила игра
  [ -n "$(docker ps -q --filter label=com.docker.compose.project=ferma --filter label=com.docker.compose.service=https)" ] || return 0
  docker run --rm -v ferma_https:/game:ro caddy:2-alpine sh -c 'ls -t /game/caddy/certificates/*/*/*.crt 2>/dev/null | head -n 1' 2>/dev/null || true
}

choose_address() {
  local cert port
  if [ -n "$arg" ]; then
    put COMPOSE_FILE docker-compose.yml:server/domain.yml; put DOMAIN "$arg"; put CERT ""; put PORT ""
  elif [ "$(get COMPOSE_FILE)" != docker-compose.yml:server/domain.yml ]; then
    cert="$(game_cert)"
    if [ -n "$cert" ]; then
      put COMPOSE_FILE docker-compose.yml:server/game.yml; put DOMAIN "$(basename "$cert" .crt)"; put CERT "${cert%.crt}"
      if [ -z "$(get PORT)" ]; then
        for port in $(seq 8443 8543); do busy "$port" || break; done
        put PORT "$port"
      fi
    else
      put COMPOSE_FILE docker-compose.yml; put DOMAIN ""; put CERT ""; put PORT ""
    fi
  fi
}
address() {
  local domain port; domain="$(get DOMAIN)"; port="$(get PORT)"
  [ -z "$domain" ] || echo "https://$domain${port:+:$port}"
}

backup() {                                                                  # новая версия может переделать таблицы, поэтому копию снимаем до неё
  copy=""
  [ -n "$(compose ps -q db 2>/dev/null)" ] || return 0
  mkdir -p "$dir/backups"; chmod 700 "$dir/backups"
  copy="$dir/backups/asfextended-$(date +%F-%H%M%S).dump"
  compose exec -T db pg_dump -U asfextended -Fc asfextended </dev/null >"$copy" && [ -s "$copy" ] || { rm -f "$copy"; fail "Копия базы не получилась, дальше не иду. Хватает ли места? Проверь: df -h"; }
  find "$dir/backups" -name 'asfextended-*.dump' | sort -r | tail -n +11 | while IFS= read -r old_copy; do rm -f "$old_copy"; done
}
restore() {                                                                 # разворачиваем рядом и только потом меняем местами
  compose exec -T db sh -c 'dropdb -U asfextended --if-exists asfextended_new && createdb -U asfextended asfextended_new && pg_restore -U asfextended -d asfextended_new --no-owner --exit-on-error' <"$copy" \
  && compose exec -T db psql -q -U asfextended -d postgres -v ON_ERROR_STOP=1 -c 'drop database if exists asfextended_old' \
       -c 'alter database asfextended rename to asfextended_old' -c 'alter database asfextended_new rename to asfextended' -c 'drop database asfextended_old' </dev/null
}

start() { quiet compose up -d --build --wait --remove-orphans; }
undo() {
  warn "Новая версия не запустилась, возвращаю прежнюю…"
  compose logs --no-log-prefix --tail 15 bot || true
  quiet compose rm -sf bot || true
  g rev-parse HEAD >"$dir/.git/asfextended-broken"
  g reset --quiet --hard "$OLD_VERSION"
  [ -z "$copy" ] || quiet restore || warn "База осталась как есть, её копия лежит в $copy"
  start || fail "Прежняя версия тоже не запустилась. Покажи этот вывод тому, кто помогает с ботом."
  fail "Работает прежняя версия. Новая не запустилась, причина выше."
}

set_password() {
  local first second
  { : </dev/tty; } 2>/dev/null || { warn "Пароль кабинета ещё не задан. Задай его из консоли сервера: bash asfextended.sh password"; return; }
  while true; do
    read -rsp "Придумай пароль для кабинета, от 10 символов: " first </dev/tty; echo
    read -rsp "Ещё раз: " second </dev/tty; echo
    if [ "$first" != "$second" ]; then warn "Пароли не совпали."
    elif printf '%s\n' "$first" | compose exec -T bot python main.py set-password; then return; fi
  done
}
has_password() { [ "$(compose exec -T db psql -U asfextended -At -c "select count(*) from settings where name = 'cabinet_password'" </dev/null)" = 1 ]; }

auto() {                                                                    # репозиторий открытый: сервер сам смотрит, нет ли новой версии, и ключи не нужны
  command -v systemctl >/dev/null || fail "На этом сервере нет systemd, обновляй командой: bash asfextended.sh"
  cat >/etc/systemd/system/asfextended-update.service <<UNIT
[Unit]
Description=Обновление ASFExtended с GitHub
Wants=network-online.target
After=network-online.target docker.service

[Service]
Type=oneshot
ExecStart=/bin/bash "$here/asfextended.sh" check
UNIT
  cat >/etc/systemd/system/asfextended-update.timer <<UNIT
[Unit]
Description=Проверка новой версии ASFExtended каждые 5 минут

[Timer]
OnBootSec=2min
OnUnitInactiveSec=5min

[Install]
WantedBy=timers.target
UNIT
  systemctl daemon-reload && systemctl enable --quiet --now asfextended-update.timer && systemctl start --no-block asfextended-update.service
  say "Готово: через 5 минут после пуша бот обновится сам. Выключить: bash asfextended.sh manual"
  echo "Что происходило при обновлениях: journalctl -u asfextended-update"
}
manual() {
  systemctl disable --quiet --now asfextended-update.timer 2>/dev/null || true
  rm -f /etc/systemd/system/asfextended-update.service /etc/systemd/system/asfextended-update.timer; systemctl daemon-reload
  say "Сам бот больше не обновляется. Обновить: bash asfextended.sh"
}
has_news() {                                                                # версию, которая уже не запустилась, второй раз не пробуем
  local new; new="$(git ls-remote "$REPO" refs/heads/main | cut -f 1)"
  [ -n "$new" ] && [ "$new" != "$(g rev-parse HEAD)" ] && [ "$new" != "$(cat "$dir/.git/asfextended-broken" 2>/dev/null)" ]
}

check_https() {                                                             # первый сертификат на свой домен получают около минуты
  local url i; url="$(address)"
  for i in $(seq 40); do
    curl -fsS -o /dev/null --max-time 5 --connect-to "::127.0.0.1:" "$url/api/session" 2>"$log" && return 0
    sleep 3
  done; return 1
}

main() {
  [ "$(id -u)" = 0 ] || exec sudo -E bash "$0" "$@"
  local arg="${1:-}" url port
  trap '' HUP                                                               # пропала связь с сервером: доделываем без окна
  here="$(cd "$(dirname "$0")" && pwd)"; dir="$here/ASFExtended"
  [ ! -f "$here/docker-compose.yml" ] || dir="$here"                        # скрипт запустили из самой папки проекта
  log="$(mktemp)"; trap 'rm -f "$log" "$log.sh"' EXIT

  case "$arg" in
    password|auto|manual) [ "$arg" != password ] || arg=set_password; "$arg"; exit;;
    check) has_news || exit 0; arg=""; set --;;
  esac
  exec 9>"$here/.asfextended.lock"; flock -n 9 || fail "Скрипт уже работает в другом окне, подожди, пока он закончит."
  arg="${arg#*://}"; arg="${arg%%/*}"
  [ -z "$arg" ] || [[ "$arg" =~ ^[A-Za-z0-9.-]+\.[A-Za-z0-9-]*[A-Za-z][A-Za-z0-9-]*$ ]] || fail "Не понял «$arg». Нужен домен, например bot.site.ru"

  prepare
  download "$@"
  choose_address
  backup
  say "Собираю и запускаю, первый раз это пара минут…"
  if ! start; then
    [ -n "${OLD_VERSION:-}" ] && [ "$OLD_VERSION" != new ] && [ "$OLD_VERSION" != "$(g rev-parse HEAD)" ] && undo
    fail "Запустить не получилось, причина выше."
  fi
  docker image prune -f --filter label=com.docker.compose.project=asfextended >/dev/null 2>&1 || true
  has_password || set_password

  url="$(address)"; port="$(get PORT)"; port="${port:-443}"
  if [ -z "$url" ]; then
    say "Бот работает, но кабинет виден только на самом сервере."
    echo "Чтобы заходить с телефона, направь на этот сервер домен и запусти: bash asfextended.sh твой.домен"
  elif check_https; then
    say "Готово. Кабинет: $url"
    echo "Не открывается с телефона? Разреши порт $port в панели хостинга."
  else
    warn "Бот работает, но $url пока не отвечает: $(tail -n 1 "$log")"
    echo "Проверь, что домен ведёт на этот сервер, а порт $port открыт в панели хостинга, и запусти скрипт ещё раз."
  fi
}

main "$@"; exit
