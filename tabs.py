"""Вкладки главного окна: «Заказы», «Клиенты», «Водители», «Транспорт», «Отчёты», «Пользователи», «Журнал аудита»."""

import csv
import tkinter as tk
from datetime import date
from tkinter import filedialog, messagebox, ttk

import dialogs
import rules
from rules import (
    STATUS_CANCELLED, STATUS_DELIVERED, STATUS_NEW, STATUSES, STATUSES_WITH_CREW, ValidationError,
    format_date, format_money, format_number,
)
from waybill import open_waybill
from widgets import Table, filter_field, handle_errors

ALL_STATUSES = "Все"


def state_text(busy_order):
    return f"Занят (заказ № {busy_order})" if busy_order else "Свободен"


class ReferenceTab(ttk.Frame):
    """Вкладка со строкой поиска, таблицей записей, кнопками «Добавить», «Изменить», «Удалить»
    и счётчиком записей."""

    columns = ()           # (заголовок, ширина, выравнивание)
    badge_column = None    # столбец с цветными метками (статус, состояние)
    count_text = "Всего записей: {}"
    delete_question = "Удалить запись «{}»?"

    def __init__(self, master, db):
        super().__init__(master, padding=(24, 18, 24, 20))
        self.db = db
        self.search_var = tk.StringVar()
        self.build_filters()
        self.table = Table(self, self.columns, self.badge_column)
        self.table.pack(fill="both", expand=True, pady=(16, 16))
        self.table.tree.bind("<Double-1>", lambda _e: self.on_edit())
        buttons = ttk.Frame(self)
        buttons.pack(fill="x")
        for index, (text, command) in enumerate(self.button_list()):
            ttk.Button(buttons, text=text, command=command,
                       style="Primary.TButton" if index == 0 else "TButton"
                       ).pack(side="left", padx=(0, 10))
        self.count_label = ttk.Label(buttons, style="Count.TLabel")
        self.count_label.pack(side="right")
        self.records = {}

    def build_filters(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        entry = filter_field(bar, 0, "Поиск", ttk.Entry(bar, textvariable=self.search_var, width=48))
        entry.bind("<Return>", lambda _e: self.refresh())
        ttk.Button(bar, text="Найти", style="Primary.TButton", width=10,
                   command=self.refresh).grid(row=1, column=1, sticky="w")
        return bar

    def button_list(self):
        return [("Добавить", self.on_add), ("Изменить", self.on_edit), ("Удалить", self.on_delete)]

    # методы, которые задают конкретные вкладки
    def load(self):
        raise NotImplementedError

    def row_values(self, record):
        raise NotImplementedError

    def record_name(self, record):
        return str(record["id"])

    def open_form(self, record_id=None):
        raise NotImplementedError

    def delete_record(self, record_id):
        raise NotImplementedError

    @handle_errors
    def refresh(self):
        records = self.load()
        self.records = {r["id"]: r for r in records}
        self.table.fill([(r["id"], self.row_values(r)) for r in records])
        self.count_label.configure(text=self.count_text.format(len(records)))

    def selected(self):
        record_id = self.table.selected_id()
        if record_id is None:
            raise ValidationError("Выберите запись в таблице.")
        return record_id

    @handle_errors
    def on_add(self):
        if self.open_form():
            self.refresh()

    @handle_errors
    def on_edit(self):
        if self.open_form(self.selected()):
            self.refresh()

    @handle_errors
    def on_delete(self):
        record_id = self.selected()
        name = self.record_name(self.records[record_id])
        if messagebox.askyesno("Подтверждение удаления", self.delete_question.format(name),
                               parent=self.winfo_toplevel()):
            self.delete_record(record_id)
            self.refresh()


class ClientsTab(ReferenceTab):
    columns = (("№", 40, "center"), ("Наименование / ФИО", 280, "w"), ("Телефон", 150, "w"),
               ("E-mail", 200, "w"), ("Адрес", 340, "w"))
    count_text = "Всего клиентов: {}"
    delete_question = "Удалить клиента «{}»?"

    def load(self):
        return self.db.get_clients(self.search_var.get().strip())

    def row_values(self, r):
        return (r["id"], r["name"], rules.format_phone(r["phone"]), r["email"] or "", r["address"] or "")

    def record_name(self, r):
        return r["name"]

    def open_form(self, record_id=None):
        return dialogs.client_form(self, self.db, record_id)

    def delete_record(self, record_id):
        self.db.delete_client(record_id)


class DriversTab(ReferenceTab):
    columns = (("№", 40, "center"), ("ФИО", 320, "w"), ("Телефон", 180, "w"),
               ("Номер водительского удостоверения", 260, "center"), ("Состояние", 200, "w"))
    badge_column = 4
    count_text = "Всего водителей: {}"
    delete_question = "Удалить водителя «{}»?"

    def load(self):
        return self.db.get_drivers(self.search_var.get().strip())

    def row_values(self, r):
        return (r["id"], r["full_name"], rules.format_phone(r["phone"]),
                r["license_number"], state_text(r["busy_order"]))

    def record_name(self, r):
        return r["full_name"]

    def open_form(self, record_id=None):
        return dialogs.driver_form(self, self.db, record_id)

    def delete_record(self, record_id):
        self.db.delete_driver(record_id)


class VehiclesTab(ReferenceTab):
    columns = (("№", 40, "center"), ("Гос. номер", 130, "center"), ("Модель", 270, "w"),
               ("Грузоподъёмность, кг", 190, "e"), ("Тариф, руб./км", 160, "e"),
               ("Состояние", 200, "w"))
    badge_column = 5
    count_text = "Всего транспортных средств: {}"
    delete_question = "Удалить транспортное средство «{}»?"

    def load(self):
        return self.db.get_vehicles(self.search_var.get().strip())

    def row_values(self, r):
        return (r["id"], r["plate_number"], r["model"], format_number(r["capacity_kg"]),
                format_money(r["rate_per_km"]), state_text(r["busy_order"]))

    def record_name(self, r):
        return f"{r['plate_number']} {r['model']}"

    def open_form(self, record_id=None):
        return dialogs.vehicle_form(self, self.db, record_id)

    def delete_record(self, record_id):
        self.db.delete_vehicle(record_id)


class UsersTab(ReferenceTab):
    columns = (("№", 40, "center"), ("Логин", 220, "w"), ("ФИО", 500, "w"), ("Роль", 240, "w"))
    count_text = "Всего пользователей: {}"
    delete_question = "Удалить пользователя «{}»? Учётная запись MySQL также будет удалена."

    def load(self):
        return self.db.get_users(self.search_var.get().strip())

    def row_values(self, r):
        return (r["id"], r["login"], r["full_name"], r["role"])

    def record_name(self, r):
        return f"{r['full_name']} ({r['login']})"

    def open_form(self, record_id=None):
        return dialogs.user_form(self, self.db, record_id)

    def delete_record(self, record_id):
        self.db.delete_user(record_id)


class OrdersTab(ReferenceTab):
    columns = (("№", 40, "center"), ("Дата", 84, "center"), ("Клиент", 150, "w"),
               ("Откуда", 160, "w"), ("Куда", 150, "w"), ("Вес, кг", 70, "e"),
               ("Транспорт", 130, "w"), ("Водитель", 110, "w"), ("Стоимость", 90, "e"),
               ("Статус", 112, "w"))
    badge_column = 9
    count_text = "Всего заказов: {}"
    delete_question = "Удалить заказ № {}?"

    def __init__(self, master, db, user_name):
        self.status_var = tk.StringVar(value=ALL_STATUSES)
        self.from_var = tk.StringVar()
        self.to_var = tk.StringVar()
        self.user_name = user_name
        super().__init__(master, db)

    def build_filters(self):
        bar = ttk.Frame(self)
        bar.pack(fill="x")
        search = filter_field(bar, 0, "Поиск (клиент, адрес или груз)",
                              ttk.Entry(bar, textvariable=self.search_var, width=32))
        filter_field(bar, 1, "Статус", ttk.Combobox(bar, textvariable=self.status_var,
                                                    values=(ALL_STATUSES,) + STATUSES,
                                                    state="readonly", width=14))
        date_from = filter_field(bar, 2, "Период с", ttk.Entry(bar, textvariable=self.from_var, width=13))
        date_to = filter_field(bar, 3, "по", ttk.Entry(bar, textvariable=self.to_var, width=13))
        ttk.Button(bar, text="Найти", style="Primary.TButton", width=10,
                   command=self.refresh).grid(row=1, column=4, sticky="w")
        for entry in (search, date_from, date_to):
            entry.bind("<Return>", lambda _e: self.refresh())
        self.status_var.trace_add("write", lambda *_a: self.refresh())

    def button_list(self):
        return super().button_list() + [("Назначить водителя и ТС", self.on_assign),
                                        ("Сменить статус", self.on_status),
                                        ("Документ перевозки", self.on_waybill)]

    def load(self):
        date_from = rules.parse_date(self.from_var.get(), "Период с", optional=True)
        date_to = rules.parse_date(self.to_var.get(), "по", optional=True)
        if date_from and date_to and date_from > date_to:
            raise ValidationError("Начало периода должно быть не позже его окончания.")
        status = self.status_var.get()
        return self.db.get_orders(self.search_var.get().strip(),
                                  None if status == ALL_STATUSES else status, date_from, date_to)

    def row_values(self, r):
        vehicle = f"{r['plate_number']} {r['vehicle_model']}" if r["vehicle_id"] else ""
        return (r["id"], format_date(r["order_date"]), r["client_name"], r["load_address"],
                r["delivery_address"], format_number(r["weight_kg"]), vehicle,
                rules.short_name(r["driver_name"]) if r["driver_name"] else "",
                format_money(r["cost"]), r["status"])

    def record_name(self, r):
        return r["id"]

    def open_form(self, record_id=None):
        return dialogs.order_form(self, self.db, record_id)

    @handle_errors
    def on_delete(self):
        record_id = self.selected()
        if self.records[record_id]["status"] not in (STATUS_NEW, STATUS_CANCELLED):
            raise ValidationError("Удалить можно только новый или отменённый заказ.")
        super().on_delete()

    def delete_record(self, record_id):
        self.db.delete_order(record_id)

    @handle_errors
    def on_assign(self):
        if dialogs.assign_form(self, self.db, self.selected()):
            self.refresh()

    @handle_errors
    def on_status(self):
        if dialogs.status_form(self, self.db, self.selected()):
            self.refresh()

    @handle_errors
    def on_waybill(self):
        order = self.db.get_order(self.selected())
        if order is None:
            raise ValidationError("Заказ не найден.")
        if order["status"] not in STATUSES_WITH_CREW:
            raise ValidationError("Документ перевозки формируется после назначения водителя и ТС "
                                  "(для заказов со статусом «Назначен», «В пути» или «Доставлен»).")
        open_waybill(order, self.user_name)


class ReportsTab(ttk.Frame):
    """Вкладка «Отчёты» (рисунок 9): отчёт за период, итоговая строка и сохранение в CSV."""

    REPORTS = ("Заказы за период", "Работа водителей", "Загрузка транспорта")

    def __init__(self, master, db):
        super().__init__(master, padding=(24, 18, 24, 20))
        self.db = db
        today = date.today()
        self.report_var = tk.StringVar(value=self.REPORTS[0])
        self.from_var = tk.StringVar(value=format_date(today.replace(day=1)))
        self.to_var = tk.StringVar(value=format_date(today))
        self.result = None  # (название, период, заголовки, строки, итог)

        bar = ttk.Frame(self)
        bar.pack(fill="x")
        filter_field(bar, 0, "Отчёт", ttk.Combobox(bar, textvariable=self.report_var,
                                                   values=self.REPORTS, state="readonly", width=28))
        filter_field(bar, 1, "Период с", ttk.Entry(bar, textvariable=self.from_var, width=13))
        filter_field(bar, 2, "по", ttk.Entry(bar, textvariable=self.to_var, width=13))
        ttk.Button(bar, text="Сформировать", style="Primary.TButton",
                   command=self.build).grid(row=1, column=3, sticky="w", padx=(0, 12))
        ttk.Button(bar, text="Сохранить в CSV", command=self.save_csv).grid(row=1, column=4, sticky="w")
        self.table = Table(self)
        self.table.pack(fill="both", expand=True, pady=16)
        self.total_label = ttk.Label(self, text="", style="Total.TLabel")
        self.total_label.pack(anchor="w")
        self.report_var.trace_add("write", lambda *_a: self.build())

    def refresh(self):
        self.build()

    def period(self):
        date_from = rules.parse_date(self.from_var.get(), "Период с")
        date_to = rules.parse_date(self.to_var.get(), "по")
        if date_from > date_to:
            raise ValidationError("Начало периода должно быть не позже его окончания.")
        return date_from, date_to

    @handle_errors
    def build(self):
        date_from, date_to = self.period()
        report = self.report_var.get()
        if report == self.REPORTS[0]:
            columns = (("Показатель", 520, "w"), ("Количество", 200, "center"),
                       ("Сумма, руб.", 260, "e"))
            data = self.db.report_orders(date_from, date_to)
            rows = [(f"Заказы со статусом «{r['status']}»", r["cnt"], format_money(r["total"]))
                    for r in data]
            rows.append(("Всего заказов", sum(r["cnt"] for r in data), ""))
            delivered = next(r for r in data if r["status"] == STATUS_DELIVERED)
            total = (f"Итого доставлено заказов: {delivered['cnt']} "
                     f"на сумму {format_money(delivered['total'])} руб.")
        elif report == self.REPORTS[1]:
            columns = (("Водитель", 520, "w"), ("Выполнено заказов", 200, "center"),
                       ("Сумма, руб.", 260, "e"))
            data = self.db.report_drivers(date_from, date_to)
            rows = [(r["full_name"], r["cnt"], format_money(r["total"])) for r in data]
            total = (f"Итого выполнено заказов: {sum(r['cnt'] for r in data)} на сумму "
                     f"{format_money(sum(r['total'] for r in data))} руб.")
        else:
            columns = (("Транспортное средство", 520, "w"), ("Количество перевозок", 200, "center"),
                       ("Пробег, км", 260, "e"))
            data = self.db.report_vehicles(date_from, date_to)
            rows = [(f"{r['plate_number']} {r['model']}", r["cnt"], format_number(r["distance"]))
                    for r in data]
            total = (f"Итого перевозок: {sum(r['cnt'] for r in data)}, общий пробег "
                     f"{format_number(sum(r['distance'] for r in data))} км.")
        self.table.set_columns(columns)
        self.table.fill(list(enumerate(rows, start=1)))
        self.total_label.configure(text=total)
        period = f"с {format_date(date_from)} по {format_date(date_to)}"
        self.result = (report, period, [c[0] for c in columns], rows, total)

    @handle_errors
    def save_csv(self):
        if self.result is None:
            raise ValidationError("Сначала сформируйте отчёт.")
        report, period, headings, rows, total = self.result
        path = filedialog.asksaveasfilename(
            parent=self.winfo_toplevel(), title="Сохранить отчёт", defaultextension=".csv",
            filetypes=[("Файлы CSV", "*.csv")],
            initialfile=f"{report} {period.replace('.', '-')}.csv")
        if not path:
            return
        try:
            # utf-8-sig: Microsoft Excel распознаёт кодировку UTF-8 по метке в начале файла
            with open(path, "w", newline="", encoding="utf-8-sig") as file:
                writer = csv.writer(file, delimiter=";")
                writer.writerow([f"{report} {period}"])
                writer.writerow(headings)
                # суммы без пробелов между разрядами, чтобы Excel распознал их как числа
                writer.writerows((name, count, value.replace(" ", "")) for name, count, value in rows)
                writer.writerow([total])
        except OSError as error:
            raise ValidationError(f"Не удалось сохранить файл: {error.strerror}.") from None
        messagebox.showinfo("Отчёт сохранён", f"Отчёт сохранён в файл:\n{path}",
                            parent=self.winfo_toplevel())


class AuditTab(ReferenceTab):
    """Вкладка «Журнал аудита» (только администратор): просмотр без возможности изменения."""

    columns = (("№", 50, "center"), ("Дата и время", 150, "center"), ("Пользователь", 150, "w"),
               ("Действие", 90, "center"), ("Таблица", 90, "w"), ("Запись", 60, "center"),
               ("Подробности", 560, "w"))
    count_text = "Показано событий: {} (последние 500)"

    def button_list(self):
        return [("Обновить", self.refresh)]

    def load(self):
        return self.db.get_audit(self.search_var.get().strip())

    def row_values(self, r):
        login = r["db_user"].split("@")[0]
        return (r["id"], r["event_time"].strftime("%d.%m.%Y %H:%M:%S"), login, r["action"],
                r["table_name"] or "", r["record_id"] if r["record_id"] is not None else "",
                r["details"] or "")

    def on_edit(self):
        pass  # записи журнала не изменяются
