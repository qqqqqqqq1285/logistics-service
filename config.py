import os

DB_HOST = os.getenv("LOGISTICS_DB_HOST", "127.0.0.1")
DB_PORT = 3306
DB_NAME = "logistics"
CONNECT_TIMEOUT = 10      # секунд ожидания ответа сервера
# Сервер принимает только шифрованные подключения (TLS): драйвер включает их сам.

APP_TITLE = "ИС службы логистики"
