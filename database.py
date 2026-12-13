"""Работа с базой данных logistics на сервере MySQL.

Все запросы выполняются с параметрами. Права пользователя проверяет сервер
MySQL по роли учётной записи (logistics_dispatcher или logistics_admin).
"""

from contextlib import contextmanager
from decimal import Decimal
import re

import mysql.connector

import config
from rules import (
    ACTIVE_STATUSES, FINAL_STATUSES, ROLE_ADMIN, ROLE_DISPATCHER,
    STATUS_ASSIGNED, STATUS_CANCELLED, STATUS_DELIVERED, STATUS_NEW, STATUSES,
    STATUSES_WITH_CREW, ValidationError, calc_cost, check_status_change, format_number,
)

DB_ROLES = {ROLE_ADMIN: "logistics_admin", ROLE_DISPATCHER: "logistics_dispatcher"}

CONNECTION_ERRORS = {2003, 2005, 2006, 2013, 2055}


def describe_db_error(error):
    """Понятный пользователю текст ошибки MySQL."""
    code = getattr(error, "errno", None)
    if code == 1045:
        return "Неверный логин или пароль."
    if code in CONNECTION_ERRORS or code is None:
        return ("Нет соединения с сервером MySQL. Проверьте, что сервер запущен "
                "и компьютер подключён к сети.")
    if code == 1049:
        return f"На сервере MySQL нет базы данных {config.DB_NAME}. Выполните скрипт sql/create_db.sql."
    if code == 1451:
        return "Запись нельзя удалить: с ней связаны заказы."
    if code == 1062:
        return "Запись с такими данными уже существует."
    if code == 1396:
        return "Учётная запись MySQL с таким логином уже существует."
    if code in (1044, 1142, 1227, 1370, 1410):
        return "Недостаточно прав для выполнения операции."
    if code == 3819:
        return "Данные не прошли проверку на сервере (недопустимое значение)."
    return f"Ошибка MySQL {code}: {error.msg}"


class Database:
    def __init__(self):
        self.conn = None
        self.user = None  # {"login", "full_name", "role"} текущего пользователя

    # ---------- Подключение ----------

    def connect(self, login, password):
        """Подключается к серверу с логином и паролем пользователя и определяет его роль."""
        self.conn = mysql.connector.connect(
            host=config.DB_HOST, port=config.DB_PORT, database=config.DB_NAME,
            user=login, password=password, charset="utf8mb4",
            collation="utf8mb4_unicode_ci", autocommit=True,
            connection_timeout=config.CONNECT_TIMEOUT,
        )
        user = self.fetch_one("SELECT login, full_name, role FROM users WHERE login = %s", (login,))
        if user is None:
            self.close()
            raise ValidationError("Учётная запись не зарегистрирована в системе. "
                                  "Обратитесь к администратору.")
        self.user = user
        self._log_session("LOGIN")

    def close(self):
        if self.conn is not None:
            if self.user is not None:
                self._log_session("LOGOUT")
            try:
                self.conn.close()
            except mysql.connector.Error:
                pass
        self.conn = None
        self.user = None

    def _log_session(self, action):
        """Запись о входе или выходе в журнал аудита (процедура log_session на сервере)."""
        try:
            cur = self.conn.cursor()
            try:
                cur.callproc("log_session", (action,))
            finally:
                cur.close()
        except mysql.connector.Error:
            pass  # отсутствие записи о сеансе не должно мешать работе пользователя

    def _require_role(self, *roles):
        """Проверка роли в прикладном коде перед изменяющим действием.
        Права дополнительно проверяет сервер MySQL (GRANT роли учётной записи)."""
        if self.user is None:
            raise ValidationError("Выполните вход в систему.")
        if self.user["role"] not in roles:
            raise ValidationError("Недостаточно прав: действие доступно ролям "
                                  + ", ".join(f"«{r}»" for r in roles) + ".")

    @property
    def is_admin(self):
        return self.user is not None and self.user["role"] == ROLE_ADMIN

    def _cursor(self):
        if self.conn is None:
            raise mysql.connector.errors.OperationalError(msg="Нет соединения", errno=2006)
        # восстанавливает соединение, если сервер его разорвал
        self.conn.ping(reconnect=True, attempts=1, delay=0)
        return self.conn.cursor(dictionary=True)

    def fetch_all(self, sql, params=()):
        cur = self._cursor()
        try:
            cur.execute(sql, params)
            return cur.fetchall()
        finally:
            cur.close()

    def fetch_one(self, sql, params=()):
        rows = self.fetch_all(sql, params)
        return rows[0] if rows else None

    def execute(self, sql, params=()):
        cur = self._cursor()
        try:
            cur.execute(sql, params)
            return cur.lastrowid
        finally:
            cur.close()

    @contextmanager
    def transaction(self):
        """Несколько запросов, которые выполняются целиком или не выполняются вовсе."""
        cur = self._cursor()
        self.conn.start_transaction()
        try:
            yield cur
            self.conn.commit()
        except BaseException:
            try:
                self.conn.rollback()
            except mysql.connector.Error:
                pass
            raise
        finally:
            cur.close()

    @staticmethod
    def _like(search, columns):
        """Условие поиска подстроки в нескольких столбцах."""
        pattern = "%" + search.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
        condition = "(" + " OR ".join(f"{c} LIKE %s" for c in columns) + ")"
        return condition, [pattern] * len(columns)

    @classmethod
    def _contact_search(cls, search, columns, phone_column):
        condition, params = cls._like(search, [*columns, phone_column])
        if re.fullmatch(r"\+?[0-9()\s-]+", search):
            digits = re.sub(r"[^0-9]", "", search)
            if re.fullmatch(r"[78][0-9]{10}", digits):
                digits = digits[1:]
            if digits:
                # The column name comes from the fixed query, never from input.
                condition = (
                    f"({condition} OR REGEXP_REPLACE({phone_column}, '[^0-9]', '') LIKE %s)"
                )
                params.append(f"%{digits}%")
        return condition, params

    def _save(self, table, data, record_id=None):
        """INSERT или UPDATE записи справочника; table и ключи data задаются программой."""
        columns = list(data)
        if record_id is None:
            sql = (f"INSERT INTO {table} ({', '.join(columns)}) "
                   f"VALUES ({', '.join(['%s'] * len(columns))})")
            return self.execute(sql, [data[c] for c in columns])
        sql = f"UPDATE {table} SET {', '.join(c + ' = %s' for c in columns)} WHERE id = %s"
        self.execute(sql, [data[c] for c in columns] + [record_id])
        return record_id

    # ---------- Клиенты ----------

    def get_clients(self, search=""):
        sql = "SELECT id, name, phone, email, address FROM clients"
        params = []
        if search:
            condition, params = self._contact_search(search, ["name", "email", "address"], "phone")
            sql += " WHERE " + condition
        return self.fetch_all(sql + " ORDER BY name", params)

    def get_client(self, client_id):
        return self.fetch_one("SELECT id, name, phone, email, address FROM clients WHERE id = %s",
                              (client_id,))

    def save_client(self, data, client_id=None):
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        return self._save("clients", data, client_id)

    def delete_client(self, client_id):
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        self.execute("DELETE FROM clients WHERE id = %s", (client_id,))

    # ---------- Водители ----------

    def get_drivers(self, search=""):
        sql = ("SELECT d.id, d.full_name, d.phone, d.license_number, "
               "(SELECT MIN(o.id) FROM orders o WHERE o.driver_id = d.id "
               " AND o.status IN (%s, %s, %s)) AS busy_order "
               "FROM drivers d")
        params = list(ACTIVE_STATUSES)
        if search:
            condition, like_params = self._contact_search(
                search, ["d.full_name", "d.license_number"], "d.phone"
            )
            sql += " WHERE " + condition
            params += like_params
        return self.fetch_all(sql + " ORDER BY d.full_name", params)

    def get_driver(self, driver_id):
        return self.fetch_one("SELECT id, full_name, phone, license_number FROM drivers WHERE id = %s",
                              (driver_id,))

    def save_driver(self, data, driver_id=None):
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        return self._save("drivers", data, driver_id)

    def delete_driver(self, driver_id):
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        self.execute("DELETE FROM drivers WHERE id = %s", (driver_id,))

    # ---------- Транспорт ----------

    def get_vehicles(self, search=""):
        sql = ("SELECT v.id, v.plate_number, v.model, v.capacity_kg, v.rate_per_km, "
               "(SELECT MIN(o.id) FROM orders o WHERE o.vehicle_id = v.id "
               " AND o.status IN (%s, %s, %s)) AS busy_order "
               "FROM vehicles v")
        params = list(ACTIVE_STATUSES)
        if search:
            condition, like_params = self._like(search, ["v.plate_number", "v.model"])
            sql += " WHERE " + condition
            params += like_params
        return self.fetch_all(sql + " ORDER BY v.plate_number", params)

    def get_vehicle(self, vehicle_id):
        return self.fetch_one("SELECT id, plate_number, model, capacity_kg, rate_per_km "
                              "FROM vehicles WHERE id = %s", (vehicle_id,))

    def save_vehicle(self, data, vehicle_id=None):
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        return self._save("vehicles", data, vehicle_id)

    def delete_vehicle(self, vehicle_id):
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        self.execute("DELETE FROM vehicles WHERE id = %s", (vehicle_id,))

    # ---------- Заказы ----------

    ORDER_SELECT = (
        "SELECT o.id, o.order_date, o.client_id, c.name AS client_name, c.phone AS client_phone, "
        "o.load_address, o.delivery_address, o.cargo_description, o.weight_kg, o.distance_km, "
        "o.delivery_date, o.vehicle_id, v.plate_number, v.model AS vehicle_model, "
        "o.driver_id, d.full_name AS driver_name, d.license_number, o.status, o.cost "
        "FROM orders o "
        "JOIN clients c ON c.id = o.client_id "
        "LEFT JOIN vehicles v ON v.id = o.vehicle_id "
        "LEFT JOIN drivers d ON d.id = o.driver_id"
    )

    def get_orders(self, search="", status=None, date_from=None, date_to=None):
        conditions, params = [], []
        if search:
            condition, like_params = self._like(
                search, ["c.name", "o.load_address", "o.delivery_address", "o.cargo_description"])
            conditions.append(condition)
            params += like_params
        if status:
            conditions.append("o.status = %s")
            params.append(status)
        if date_from:
            conditions.append("o.order_date >= %s")
            params.append(date_from)
        if date_to:
            conditions.append("o.order_date <= %s")
            params.append(date_to)
        sql = self.ORDER_SELECT
        if conditions:
            sql += " WHERE " + " AND ".join(conditions)
        return self.fetch_all(sql + " ORDER BY o.id DESC", params)

    def get_order(self, order_id):
        return self.fetch_one(self.ORDER_SELECT + " WHERE o.id = %s", (order_id,))

    def _lock_order(self, cur, order_id):
        cur.execute("SELECT * FROM orders WHERE id = %s FOR UPDATE", (order_id,))
        order = cur.fetchone()
        if order is None:
            raise ValidationError("Заказ не найден: возможно, его удалил другой пользователь.")
        return order

    @staticmethod
    def _check_vehicle(cur, vehicle_id, weight, order_id):
        """Грузоподъёмность ТС и отсутствие у него других незавершённых заказов."""
        cur.execute("SELECT id, plate_number, capacity_kg, rate_per_km FROM vehicles "
                    "WHERE id = %s FOR UPDATE", (vehicle_id,))
        vehicle = cur.fetchone()
        if vehicle is None:
            raise ValidationError("Транспортное средство не найдено.")
        if Decimal(weight) > vehicle["capacity_kg"]:
            raise ValidationError(
                f"Вес груза ({format_number(weight)} кг) превышает грузоподъёмность "
                f"ТС {vehicle['plate_number']} ({format_number(vehicle['capacity_kg'])} кг).")
        cur.execute("SELECT id FROM orders WHERE vehicle_id = %s AND status IN (%s, %s, %s) "
                    "AND id <> %s LIMIT 1", (vehicle_id, *ACTIVE_STATUSES, order_id or 0))
        busy = cur.fetchone()
        if busy:
            raise ValidationError(f"ТС {vehicle['plate_number']} занято: "
                                  f"не завершён заказ № {busy['id']}.")
        return vehicle

    @staticmethod
    def _check_driver(cur, driver_id, order_id):
        """Отсутствие у водителя других незавершённых заказов."""
        cur.execute("SELECT id, full_name FROM drivers WHERE id = %s FOR UPDATE", (driver_id,))
        driver = cur.fetchone()
        if driver is None:
            raise ValidationError("Водитель не найден.")
        cur.execute("SELECT id FROM orders WHERE driver_id = %s AND status IN (%s, %s, %s) "
                    "AND id <> %s LIMIT 1", (driver_id, *ACTIVE_STATUSES, order_id or 0))
        busy = cur.fetchone()
        if busy:
            raise ValidationError(f"Водитель {driver['full_name']} занят: "
                                  f"не завершён заказ № {busy['id']}.")
        return driver

    def save_order(self, data, order_id=None):
        """Добавляет или изменяет заказ. data: client_id, load_address, delivery_address,
        cargo_description, weight_kg, distance_km, delivery_date, vehicle_id, driver_id, status."""
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        data = dict(data)
        with self.transaction() as cur:
            current = None
            if order_id is not None:
                current = self._lock_order(cur, order_id)
                if current["status"] in FINAL_STATUSES:
                    raise ValidationError(f"Заказ со статусом «{current['status']}» изменять нельзя.")
                check_status_change(current["status"], data["status"])
            elif data["status"] not in (STATUS_NEW, STATUS_ASSIGNED):
                raise ValidationError("Новый заказ может иметь статус «Новый» или «Назначен».")

            vehicle_id, driver_id = data["vehicle_id"], data["driver_id"]
            if data["status"] == STATUS_NEW and vehicle_id and driver_id:
                data["status"] = STATUS_ASSIGNED  # водитель и ТС назначены
            if data["status"] in STATUSES_WITH_CREW and not (vehicle_id and driver_id):
                raise ValidationError(f"Для статуса «{data['status']}» назначьте водителя "
                                      "и транспортное средство.")

            check_busy = data["status"] in ACTIVE_STATUSES
            data["cost"] = None
            if vehicle_id:
                vehicle = (self._check_vehicle(cur, vehicle_id, data["weight_kg"], order_id)
                           if check_busy else None)
                unchanged = (current is not None and current["vehicle_id"] == vehicle_id
                             and current["distance_km"] == data["distance_km"]
                             and current["cost"] is not None)
                if unchanged:
                    data["cost"] = current["cost"]  # стоимость уже рассчитана по тарифу на момент назначения
                else:
                    if vehicle is None:
                        cur.execute("SELECT rate_per_km FROM vehicles WHERE id = %s", (vehicle_id,))
                        vehicle = cur.fetchone()
                    data["cost"] = calc_cost(data["distance_km"], vehicle["rate_per_km"])
            if driver_id and check_busy:
                self._check_driver(cur, driver_id, order_id)

            columns = ["client_id", "load_address", "delivery_address", "cargo_description",
                       "weight_kg", "distance_km", "delivery_date", "vehicle_id", "driver_id",
                       "status", "cost"]
            values = [data[c] for c in columns]
            if order_id is None:
                cur.execute(f"INSERT INTO orders ({', '.join(columns)}) "
                            f"VALUES ({', '.join(['%s'] * len(columns))})", values)
                return cur.lastrowid
            cur.execute(f"UPDATE orders SET {', '.join(c + ' = %s' for c in columns)} WHERE id = %s",
                        values + [order_id])
            return order_id

    def assign_order(self, order_id, vehicle_id, driver_id):
        """Назначает водителя и ТС, рассчитывает стоимость и ставит статус «Назначен»."""
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        with self.transaction() as cur:
            order = self._lock_order(cur, order_id)
            if order["status"] not in (STATUS_NEW, STATUS_ASSIGNED):
                raise ValidationError("Назначить водителя и ТС можно только для заказа "
                                      "со статусом «Новый» или «Назначен».")
            vehicle = self._check_vehicle(cur, vehicle_id, order["weight_kg"], order_id)
            self._check_driver(cur, driver_id, order_id)
            cost = calc_cost(order["distance_km"], vehicle["rate_per_km"])
            cur.execute("UPDATE orders SET vehicle_id = %s, driver_id = %s, cost = %s, status = %s "
                        "WHERE id = %s", (vehicle_id, driver_id, cost, STATUS_ASSIGNED, order_id))
            return cost

    def change_status(self, order_id, new_status):
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        with self.transaction() as cur:
            order = self._lock_order(cur, order_id)
            check_status_change(order["status"], new_status)
            if new_status in STATUSES_WITH_CREW and not (order["vehicle_id"] and order["driver_id"]):
                raise ValidationError("Сначала назначьте водителя и транспортное средство "
                                      "(кнопка «Назначить водителя и ТС»).")
            cur.execute("UPDATE orders SET status = %s WHERE id = %s", (new_status, order_id))

    def delete_order(self, order_id):
        self._require_role(ROLE_ADMIN, ROLE_DISPATCHER)
        with self.transaction() as cur:
            order = self._lock_order(cur, order_id)
            if order["status"] not in (STATUS_NEW, STATUS_CANCELLED):
                raise ValidationError(
                    f"Заказ со статусом «{order['status']}» удалить нельзя: он участвует в учёте "
                    "перевозок. Удалить можно новый или отменённый заказ.")
            cur.execute("DELETE FROM orders WHERE id = %s", (order_id,))

    # ---------- Отчёты (п. 5.5.1 ТЗ) ----------

    def report_orders(self, date_from, date_to):
        """Количество заказов по каждому статусу и сумма их стоимости."""
        rows = self.fetch_all(
            "SELECT status, COUNT(*) AS cnt, COALESCE(SUM(cost), 0) AS total FROM orders "
            "WHERE order_date BETWEEN %s AND %s GROUP BY status", (date_from, date_to))
        by_status = {r["status"]: r for r in rows}
        return [{"status": s,
                 "cnt": by_status[s]["cnt"] if s in by_status else 0,
                 "total": by_status[s]["total"] if s in by_status else Decimal("0")}
                for s in STATUSES]

    def report_drivers(self, date_from, date_to):
        """Количество доставленных заказов и их сумма по каждому водителю."""
        return self.fetch_all(
            "SELECT d.full_name, COUNT(o.id) AS cnt, COALESCE(SUM(o.cost), 0) AS total "
            "FROM drivers d LEFT JOIN orders o ON o.driver_id = d.id AND o.status = %s "
            "AND o.order_date BETWEEN %s AND %s "
            "GROUP BY d.id, d.full_name ORDER BY cnt DESC, d.full_name",
            (STATUS_DELIVERED, date_from, date_to))

    def report_vehicles(self, date_from, date_to):
        """Количество перевозок и суммарный пробег по каждому транспортному средству."""
        return self.fetch_all(
            "SELECT v.plate_number, v.model, COUNT(o.id) AS cnt, "
            "COALESCE(SUM(o.distance_km), 0) AS distance "
            "FROM vehicles v LEFT JOIN orders o ON o.vehicle_id = v.id AND o.status = %s "
            "AND o.order_date BETWEEN %s AND %s "
            "GROUP BY v.id, v.plate_number, v.model ORDER BY cnt DESC, v.plate_number",
            (STATUS_DELIVERED, date_from, date_to))

    # ---------- Пользователи (только администратор) ----------

    def get_users(self, search=""):
        sql = "SELECT id, login, full_name, role FROM users"
        params = []
        if search:
            condition, params = self._like(search, ["login", "full_name", "role"])
            sql += " WHERE " + condition
        return self.fetch_all(sql + " ORDER BY full_name", params)

    def get_user(self, user_id):
        return self.fetch_one("SELECT id, login, full_name, role FROM users WHERE id = %s", (user_id,))

    def create_user(self, login, full_name, role, password):
        """Создаёт учётную запись MySQL, назначает ей роль и регистрирует пользователя в системе."""
        self._require_role(ROLE_ADMIN)
        db_role = DB_ROLES[role]
        self.execute("CREATE USER %s@'%%' IDENTIFIED BY %s", (login, password))
        try:
            self.execute(f"GRANT {db_role} TO %s@'%%'", (login,))
            self.execute(f"SET DEFAULT ROLE {db_role} TO %s@'%%'", (login,))
            self.execute("INSERT INTO users (login, full_name, role) VALUES (%s, %s, %s)",
                         (login, full_name, role))
        except mysql.connector.Error:
            try:
                self.execute("DROP USER IF EXISTS %s@'%%'", (login,))
            except mysql.connector.Error:
                pass
            raise

    def update_user(self, user_id, full_name, role, password=None):
        self._require_role(ROLE_ADMIN)
        user = self.get_user(user_id)
        if user is None:
            raise ValidationError("Пользователь не найден.")
        if user["login"] == self.user["login"] and role != user["role"]:
            raise ValidationError("Нельзя изменить роль своей учётной записи.")
        login = user["login"]
        if role != user["role"]:
            self.execute(f"GRANT {DB_ROLES[role]} TO %s@'%%'", (login,))
            self.execute(f"REVOKE {DB_ROLES[user['role']]} FROM %s@'%%'", (login,))
            self.execute(f"SET DEFAULT ROLE {DB_ROLES[role]} TO %s@'%%'", (login,))
        if password:
            self.execute("ALTER USER %s@'%%' IDENTIFIED BY %s", (login, password))
        self.execute("UPDATE users SET full_name = %s, role = %s WHERE id = %s",
                     (full_name, role, user_id))
        if login == self.user["login"]:
            self.user["full_name"] = full_name

    def delete_user(self, user_id):
        self._require_role(ROLE_ADMIN)
        user = self.get_user(user_id)
        if user is None:
            raise ValidationError("Пользователь не найден.")
        if user["login"] == self.user["login"]:
            raise ValidationError("Нельзя удалить свою учётную запись.")
        self.execute("DROP USER IF EXISTS %s@'%%'", (user["login"],))
        self.execute("DELETE FROM users WHERE id = %s", (user_id,))

    # ---------- Журнал аудита (только администратор) ----------

    def get_audit(self, search=""):
        """Последние 500 событий журнала аудита (сервер разрешает чтение только роли администратора)."""
        self._require_role(ROLE_ADMIN)
        sql = ("SELECT id, event_time, db_user, action, table_name, record_id, details "
               "FROM audit_log")
        params = []
        if search:
            condition, params = self._like(search, ["db_user", "action", "table_name", "details"])
            sql += " WHERE " + condition
        return self.fetch_all(sql + " ORDER BY id DESC LIMIT 500", params)
