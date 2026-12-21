# HAProxy Manager API

Base URL: https://haproxy.example.com/api
В разделе «Доступ» создайте токен. Сохраните его сразу: сервер хранит только SHA-256.
Передавайте Authorization: Bearer <TOKEN>. Для Bearer CSRF не нужен.
Токен управляет всеми релеями; создать другие токены или сменить пароль он не может.
Отзыв токена действует немедленно. Передавайте токен только по HTTPS.

GET /hosts — {hosts: [...]}
GET /routes — {routes: [...]}
GET /state?hours=24 — состояние, ресурсы, история, трафик; hours: 1,6,24,168.
GET /docs — эта документация в поле documentation.

Все POST принимают Content-Type: application/json, максимум 65536 байт.
POST /hosts/save
  {"name":"Relay","address":"192.0.2.10","ssh_user":"root","ssh_port":22,
   "install_agent":true,"bootstrap_password":"ONE_TIME_SSH_PASSWORD"}
  При создании install_agent=true по умолчанию. Ответ: {id, installed}.
  При сбое SSH: {id, installed:false, error}; хост сохранён для повторной установки.
  Сохраните id: повторяйте запрос с id, чтобы не создавать дубликаты.
  Пароль не сохраняется в БД, истории или файлах. SSH использует временный askpass.
  Нужен Python 3 на хосте; для не-root нужен sudo без пароля.
  Агент передаётся по SSH; ключ панели устанавливается с ограничением по исходному
  IP SSH-соединения и forced command. Другие ключи сохраняются.
  Без пароля используется CONTROL_BOOTSTRAP_SSH_KEY, если он настроен, иначе ключ
  панели. Уже ограниченный ключ не позволяет первоначально загрузить агент.
  На существующем хосте установка по умолчанию отключена.
  adopt=true разрешает замену существующего HAProxy-конфига при применении.
POST /hosts/install — {"id":"HOST_ID","bootstrap_password":"OPTIONAL"}
  Повторная подготовка. Если рабочий агент уже доступен и пароль не передан,
  устанавливает HAProxy через него. С паролем повторно передаёт файлы агента.
POST /hosts/preview — {"id":"HOST_ID"}; ответ {config}.
POST /hosts/apply — {"id":"HOST_ID"}; проверить и применить черновик.
POST /hosts/rollback — {"id":"HOST_ID","version":123}; версия из state.history.
POST /hosts/probe — {"id":"HOST_ID"}; проверка направлений.
POST /hosts/refresh — {"id":"HOST_ID"}; опрос метрик.
POST /hosts/delete — {"id":"HOST_ID"}; сначала удалить направления и применить.
POST /hosts/detach — {"id":"HOST_ID"}; исключить недоступный релей и его направления из панели без SSH. Конфигурация на релейном сервере сохраняется.

POST /routes/save
  {"host_id":"HOST_ID","name":"Node","protocol":"tcp","listen_port":443,
   "upstream":"node.example.com","upstream_port":443,"sni":"node.example.com",
   "enabled":true,"upload_mbps":0,"download_mbps":0,"proxy_protocol":false}
  Ответ {id}. Для изменения передайте id. protocol: tcp, udp, websocket.
  0 Мбит/с — без ограничения. После сохранения вызовите /hosts/apply.
POST /routes/delete — {"id":"ROUTE_ID"}; после удаления также нужен apply.

Пример (токен предварительно задайте в переменной HAPROXY_TOKEN):
  curl -H "Authorization: Bearer $HAPROXY_TOKEN" \
    https://haproxy.example.com/api/hosts
  curl -H "Authorization: Bearer $HAPROXY_TOKEN" -H 'Content-Type: application/json' \
    -d '{"id":"HOST_ID"}' https://haproxy.example.com/api/hosts/apply

Коды: 200 успех (для hosts/save также проверьте installed), 201 токен создан,
400 ошибка данных/операции, 401 нет авторизации, 403 запрещено, 404 неизвестный путь,
429 ограничение входа, 500 внутренняя ошибка. Ошибки: {error: "сообщение"}.

Управление токенами только через сессию панели + X-CSRF-Token:
GET /tokens; POST /tokens/create {name} => {id,token}; POST /tokens/revoke {id}.
Вход: POST /login {username,password}; cookie relay_session и csrf в ответе.
