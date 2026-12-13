"""Формы добавления и изменения записей (п. 5.4 ТЗ, рисунок 11)."""

from tkinter import messagebox

import rules
from rules import (
    ROLES, STATUS_ASSIGNED, STATUS_NEW, STATUS_ON_WAY, ValidationError,
    allowed_statuses, calc_cost, format_date, format_money, format_number,
)
from widgets import Field, FormDialog, unique_labels

NOT_ASSIGNED = "— не назначен —"
COST_HINT = "рассчитывается автоматически"


# ---------- Справочники ----------

def client_form(master, db, client_id=None):
    record = db.get_client(client_id) if client_id else None
    values = {}
    if record:
        values = {"name": record["name"], "phone": rules.format_phone(record["phone"]),
                  "email": record["email"] or "", "address": record["address"] or ""}

    def save(v):
        data = {"name": rules.text(v["name"], "Наименование / ФИО", 150),
                "phone": rules.phone(v["phone"]),
                "email": rules.email(v["email"]) or None,
                "address": rules.text(v["address"], "Адрес", 255, optional=True) or None}
        db.save_client(data, client_id)

    fields = [Field("name", "Наименование / ФИО"), Field("phone", "Телефон"),
              Field("email", "E-mail"), Field("address", "Адрес")]
    title = "Изменение клиента" if client_id else "Новый клиент"
    return FormDialog(master, title, fields, values, save).show()


def driver_form(master, db, driver_id=None):
    record = db.get_driver(driver_id) if driver_id else None
    values = dict(record) if record else {}
    if record:
        values["phone"] = rules.format_phone(record["phone"])

    def save(v):
        data = {"full_name": rules.text(v["full_name"], "ФИО", 100),
                "phone": rules.phone(v["phone"]),
                "license_number": rules.text(v["license_number"],
                                             "Номер водительского удостоверения", 20)}
        db.save_driver(data, driver_id)

    fields = [Field("full_name", "ФИО"), Field("phone", "Телефон"),
              Field("license_number", "Номер водительского удостоверения")]
    title = "Изменение водителя" if driver_id else "Новый водитель"
    return FormDialog(master, title, fields, values, save).show()


def vehicle_form(master, db, vehicle_id=None):
    record = db.get_vehicle(vehicle_id) if vehicle_id else None
    values = {}
    if record:
        values = {"plate_number": record["plate_number"], "model": record["model"],
                  "capacity_kg": format_number(record["capacity_kg"]),
                  "rate_per_km": format_number(record["rate_per_km"])}

    def save(v):
        data = {"plate_number": rules.text(v["plate_number"], "Гос. номер", 15).upper(),
                "model": rules.text(v["model"], "Модель", 100),
                "capacity_kg": rules.positive_number(v["capacity_kg"], "Грузоподъёмность, кг"),
                "rate_per_km": rules.positive_number(v["rate_per_km"], "Тариф, руб./км")}
        db.save_vehicle(data, vehicle_id)

    fields = [Field("plate_number", "Гос. номер", hint="например, А123ВС43"), Field("model", "Модель"),
              Field("capacity_kg", "Грузоподъёмность, кг"), Field("rate_per_km", "Тариф, руб./км")]
    title = "Изменение транспортного средства" if vehicle_id else "Новое транспортное средство"
    return FormDialog(master, title, fields, values, save).show()


def user_form(master, db, user_id=None):
    record = db.get_user(user_id) if user_id else None
    values = dict(record) if record else {"role": rules.ROLE_DISPATCHER}

    def save(v):
        full_name = rules.text(v["full_name"], "ФИО", 100)
        if not v["role"]:
            raise ValidationError("Выберите роль пользователя.")
        if record:
            password = rules.password(v["password"], v["confirm"], optional=True)
            db.update_user(user_id, full_name, v["role"], password)
        else:
            login = rules.login(v["login"])
            password = rules.password(v["password"], v["confirm"])
            db.create_user(login, full_name, v["role"], password)

    fields = [Field("login", "Логин", "display" if record else "entry"),
              Field("full_name", "ФИО"),
              Field("role", "Роль", "combo", ROLES),
              Field("password", "Пароль", "password",
                    hint="пусто – не менять" if record else "не менее 6 символов"),
              Field("confirm", "Подтверждение пароля", "password")]
    title = "Изменение пользователя" if user_id else "Новый пользователь"
    return FormDialog(master, title, fields, values, save).show()


# ---------- Заказы ----------

def _vehicle_label(v):
    return (f"{v['plate_number']} – {v['model']} ({format_number(v['capacity_kg'])} кг, "
            f"{format_money(v['rate_per_km'])} руб./км)")


def _free_vehicles(db, order_id):
    """Свободные ТС и ТС, уже назначенное на этот заказ."""
    return [v for v in db.get_vehicles() if v["busy_order"] in (None, order_id)]


def _free_drivers(db, order_id):
    return [d for d in db.get_drivers() if d["busy_order"] in (None, order_id)]


def _bind_cost(dialog, distance_getter, vehicles):
    """Пересчитывает поле «Стоимость, руб.» при изменении расстояния или транспорта."""
    def update(*_args):
        vehicle = vehicles.get(dialog.vars["vehicle"].get())
        try:
            distance = rules.positive_number(distance_getter(), "Расстояние")
        except ValidationError:
            distance = None
        if vehicle and distance:
            dialog.vars["cost"].set(format_money(calc_cost(distance, vehicle["rate_per_km"])))
        else:
            dialog.vars["cost"].set(COST_HINT)
    dialog.vars["vehicle"].trace_add("write", update)
    if "distance" in dialog.vars:
        dialog.vars["distance"].trace_add("write", update)
    update()


def order_form(master, db, order_id=None):
    order = db.get_order(order_id) if order_id else None
    if order and order["status"] in rules.FINAL_STATUSES:
        raise ValidationError(f"Заказ со статусом «{order['status']}» изменять нельзя.")

    clients = unique_labels(db.get_clients(), lambda c: c["name"])
    vehicle_records = {v["id"]: v for v in _free_vehicles(db, order_id)}
    vehicles = {label: vehicle_records[vid] for label, vid in
                unique_labels(vehicle_records.values(), _vehicle_label).items()}
    drivers = unique_labels(_free_drivers(db, order_id), lambda d: d["full_name"])
    statuses = allowed_statuses(order["status"]) if order else [STATUS_NEW, STATUS_ASSIGNED]

    values = {"status": STATUS_NEW, "vehicle": NOT_ASSIGNED, "driver": NOT_ASSIGNED}
    if order:
        values = {
            "client": next((k for k, v in clients.items() if v == order["client_id"]), ""),
            "load_address": order["load_address"], "delivery_address": order["delivery_address"],
            "cargo": order["cargo_description"], "weight": format_number(order["weight_kg"]),
            "distance": format_number(order["distance_km"]),
            "delivery_date": format_date(order["delivery_date"]),
            "vehicle": next((k for k, v in vehicles.items() if v["id"] == order["vehicle_id"]),
                            NOT_ASSIGNED),
            "driver": next((k for k, v in drivers.items() if v == order["driver_id"]), NOT_ASSIGNED),
            "status": order["status"],
        }

    def save(v):
        if not v["client"]:
            raise ValidationError("Выберите клиента.")
        delivery_date = rules.parse_date(v["delivery_date"], "Дата доставки")
        earliest = order["order_date"] if order else rules.today()
        if delivery_date < earliest:
            raise ValidationError("Дата доставки не может быть раньше даты оформления заказа "
                                  f"({format_date(earliest)}).")
        vehicle = vehicles.get(v["vehicle"])
        data = {
            "client_id": clients[v["client"]],
            "load_address": rules.text(v["load_address"], "Адрес погрузки", 255),
            "delivery_address": rules.text(v["delivery_address"], "Адрес доставки", 255),
            "cargo_description": rules.text(v["cargo"], "Описание груза", 255),
            "weight_kg": rules.positive_number(v["weight"], "Вес груза, кг"),
            "distance_km": rules.positive_number(v["distance"], "Расстояние, км"),
            "delivery_date": delivery_date,
            "vehicle_id": vehicle["id"] if vehicle else None,
            "driver_id": drivers.get(v["driver"]),
            "status": v["status"],
        }
        saved_id = db.save_order(data, order_id)
        saved = db.get_order(saved_id)
        if saved["status"] != v["status"]:
            messagebox.showinfo("Заказ сохранён", f"Водитель и ТС назначены, заказ № {saved_id} "
                                f"получил статус «{saved['status']}».", parent=dialog)

    fields = [
        Field("client", "Клиент", "combo", list(clients)),
        Field("load_address", "Адрес погрузки"),
        Field("delivery_address", "Адрес доставки"),
        Field("cargo", "Описание груза"),
        Field("weight", "Вес груза, кг"),
        Field("distance", "Расстояние, км"),
        Field("delivery_date", "Дата доставки", hint="ДД.ММ.ГГГГ"),
        Field("vehicle", "Транспорт", "combo", [NOT_ASSIGNED] + list(vehicles)),
        Field("driver", "Водитель", "combo", [NOT_ASSIGNED] + list(drivers)),
        Field("status", "Статус", "combo", statuses),
        Field("cost", "Стоимость, руб.", "display"),
    ]
    title = f"Заказ на перевозку № {order_id}" if order_id else "Заказ на перевозку"
    dialog = FormDialog(master, title, fields, values, save, width=58)
    _bind_cost(dialog, dialog.vars["distance"].get, vehicles)
    if order and order["status"] == STATUS_ON_WAY:
        # во время перевозки водителя и ТС заменить нельзя
        dialog.widgets["vehicle"].configure(state="disabled")
        dialog.widgets["driver"].configure(state="disabled")
    return dialog.show()


def assign_form(master, db, order_id):
    """Окно «Назначить водителя и ТС» для выбранного заказа."""
    order = db.get_order(order_id)
    if order is None:
        raise ValidationError("Заказ не найден.")
    if order["status"] not in (STATUS_NEW, STATUS_ASSIGNED):
        raise ValidationError("Назначить водителя и ТС можно только для заказа "
                              "со статусом «Новый» или «Назначен».")
    vehicle_records = _free_vehicles(db, order_id)
    vehicles = {label: next(v for v in vehicle_records if v["id"] == vid) for label, vid in
                unique_labels(vehicle_records, _vehicle_label).items()}
    drivers = unique_labels(_free_drivers(db, order_id), lambda d: d["full_name"])
    if not vehicles or not drivers:
        raise ValidationError("Нет свободных " + ("транспортных средств." if not vehicles
                                                  else "водителей."))

    values = {
        "order": f"№ {order_id}, {order['client_name']}",
        "cargo": f"{order['cargo_description']}, {format_number(order['weight_kg'])} кг",
        "distance": format_number(order["distance_km"]),
        "vehicle": next((k for k, v in vehicles.items() if v["id"] == order["vehicle_id"]), ""),
        "driver": next((k for k, v in drivers.items() if v == order["driver_id"]), ""),
    }

    def save(v):
        if not v["vehicle"] or not v["driver"]:
            raise ValidationError("Выберите транспортное средство и водителя.")
        db.assign_order(order_id, vehicles[v["vehicle"]]["id"], drivers[v["driver"]])

    fields = [Field("order", "Заказ", "display"), Field("cargo", "Груз", "display"),
              Field("distance", "Расстояние, км", "display"),
              Field("vehicle", "Транспорт", "combo", list(vehicles)),
              Field("driver", "Водитель", "combo", list(drivers)),
              Field("cost", "Стоимость, руб.", "display")]
    dialog = FormDialog(master, "Назначение водителя и ТС", fields, values, save, width=58,
                        ok_text="Назначить")
    _bind_cost(dialog, lambda: values["distance"], vehicles)
    return dialog.show()


def status_form(master, db, order_id):
    """Окно «Сменить статус»: следующий статус по порядку или отмена до начала перевозки."""
    order = db.get_order(order_id)
    if order is None:
        raise ValidationError("Заказ не найден.")
    choices = allowed_statuses(order["status"])[1:]
    if not choices:
        raise ValidationError(f"Статус «{order['status']}» окончательный, сменить его нельзя.")

    def save(v):
        if not v["status"]:
            raise ValidationError("Выберите новый статус.")
        db.change_status(order_id, v["status"])

    fields = [Field("order", "Заказ", "display"), Field("current", "Текущий статус", "display"),
              Field("status", "Новый статус", "combo", choices)]
    values = {"order": f"№ {order_id}, {order['client_name']}", "current": order["status"],
              "status": choices[0]}
    return FormDialog(master, "Смена статуса заказа", fields, values, save, width=40).show()
