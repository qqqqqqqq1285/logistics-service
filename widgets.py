"""Общие элементы интерфейса: таблица записей, форма ввода и обработка ошибок."""

import functools
import tkinter as tk
from tkinter import font as tkfont
from tkinter import messagebox, ttk

import mysql.connector

import theme
from database import describe_db_error
from rules import ValidationError


def show_error(widget, error):
    """Показывает ошибку проверки данных или ошибку MySQL в стандартном диалоговом окне."""
    parent = widget.winfo_toplevel()
    if isinstance(error, ValidationError):
        messagebox.showwarning("Проверка данных", str(error), parent=parent)
    else:
        messagebox.showerror("Ошибка базы данных", describe_db_error(error), parent=parent)


def handle_errors(method):
    """Ошибки в обработчике кнопки выводятся сообщением, программа продолжает работу."""
    @functools.wraps(method)
    def wrapper(self, *args, **kwargs):
        try:
            return method(self, *args, **kwargs)
        except (ValidationError, mysql.connector.Error) as error:
            show_error(self, error)
    return wrapper


def center_window(window, parent=None):
    window.update_idletasks()
    width, height = window.winfo_reqwidth(), window.winfo_reqheight()
    if parent is not None:
        x = parent.winfo_rootx() + (parent.winfo_width() - width) // 2
        y = parent.winfo_rooty() + (parent.winfo_height() - height) // 3
    else:
        x = (window.winfo_screenwidth() - width) // 2
        y = (window.winfo_screenheight() - height) // 3
    window.geometry(f"+{max(x, 0)}+{max(y, 0)}")


class Table(ttk.Frame):
    """Таблица записей (ttk.Treeview) с вертикальной прокруткой.

    columns – список (заголовок, ширина, выравнивание); идентификатор строки – id записи.
    badge_column – номер столбца, значения которого показываются цветными метками
    (статус заказа, состояние водителя или ТС), как в прототипе интерфейса.
    """

    def __init__(self, master, columns=(), badge_column=None):
        super().__init__(master)
        self.badge_column = badge_column
        self.badges = []
        self.raw = {}       # id строки -> значения без отступов
        self.anchors = []
        self.tree = ttk.Treeview(self, show="headings", selectmode="browse")
        self.scroll = ttk.Scrollbar(self, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=self.on_scroll)
        self.tree.grid(row=0, column=0, sticky="nsew")
        self.scroll.grid(row=0, column=1, sticky="ns")
        self.rowconfigure(0, weight=1)
        self.columnconfigure(0, weight=1)
        self.tree.tag_configure("odd", background=theme.ZEBRA)
        if badge_column is not None:
            self.tree.bind("<Configure>", lambda _e: self.after_idle(self.place_badges), add=True)
            # при возврате на вкладку таблица заново появляется на экране — метки рисуются снова
            self.tree.bind("<Map>", lambda _e: self.after_idle(self.place_badges), add=True)
            self.tree.bind("<<TreeviewSelect>>", lambda _e: self.place_badges(), add=True)
            self.tree.bind("<ButtonRelease-1>", lambda _e: self.after_idle(self.place_badges), add=True)
        self.set_columns(columns)

    def on_scroll(self, first, last):
        self.scroll.set(first, last)
        if self.badge_column is not None:
            self.place_badges()

    def set_columns(self, columns):
        keys = [f"c{i}" for i in range(len(columns))]
        self.tree.delete(*self.tree.get_children())
        self.raw = {}
        self.anchors = [anchor for _title, _width, anchor in columns]
        self.tree.configure(columns=keys)
        for key, (title, width, anchor) in zip(keys, columns):
            self.tree.heading(key, text=f"  {title}  " if anchor != "center" else title, anchor=anchor)
            self.tree.column(key, width=width, minwidth=40, anchor=anchor, stretch=True)

    def _padded(self, values):
        """Отступ текста от границы ячейки (у Treeview нет внутренних полей)."""
        out = []
        for value, anchor in zip(values, self.anchors):
            text = "" if value is None else str(value)
            out.append(f"  {text}" if anchor == "w" else f"{text}  " if anchor == "e" else text)
        return out

    def fill(self, rows):
        """rows – список (id, значения). Выделение строки сохраняется, если она осталась."""
        selected = self.tree.selection()
        self.tree.delete(*self.tree.get_children())
        self.raw = {}
        for index, (row_id, values) in enumerate(rows):
            self.raw[str(row_id)] = tuple(values)
            self.tree.insert("", "end", iid=str(row_id), values=self._padded(values),
                             tags=("odd",) if index % 2 else ())
        if selected and self.tree.exists(selected[0]):
            self.tree.selection_set(selected[0])
            self.tree.see(selected[0])
        if self.badge_column is not None:
            self.after_idle(self.place_badges)

    def place_badges(self):
        """Рисует цветные метки поверх ячеек столбца badge_column в видимых строках."""
        for badge in self.badges:
            badge.destroy()
        self.badges = []
        if not self.tree.winfo_ismapped():
            return
        column = f"c{self.badge_column}"
        selection = set(self.tree.selection())
        font = (theme.FONT_SEMI, 9)
        measure = tkfont.Font(family=theme.FONT_SEMI, size=9)
        for index, item in enumerate(self.tree.get_children()):
            box = self.tree.bbox(item, column)
            values = self.raw.get(item, ())
            if not box or len(values) <= self.badge_column or not values[self.badge_column]:
                continue
            x, y, width, height = box
            text = str(values[self.badge_column])
            if item in selection:
                row_bg = theme.SELECTED
            else:
                row_bg = theme.ZEBRA if index % 2 else theme.CARD
            bg, fg = theme.badge_colors(text)
            canvas = tk.Canvas(self.tree, width=width, height=height - 1, bg=row_bg,
                               highlightthickness=0, bd=0)
            pill_w = min(measure.measure(text) + 22, width - 8)
            top = (height - 24) // 2
            theme.rounded_rect(canvas, 8, top, 8 + pill_w, top + 24, 11, fill=bg, outline=bg)
            canvas.create_text(8 + pill_w / 2, top + 12, text=text, fill=fg, font=font)
            canvas.place(x=x, y=y, width=width, height=height - 1)
            canvas.bind("<Button-1>", lambda _e, i=item: self._select(i))
            canvas.bind("<Double-1>", lambda _e, i=item: self._select(i, double=True))
            canvas.bind("<MouseWheel>", lambda e: self.tree.yview_scroll(-1 if e.delta > 0 else 1, "units"))
            self.badges.append(canvas)

    def _select(self, item, double=False):
        self.tree.selection_set(item)
        self.tree.focus(item)
        self.tree.focus_set()
        if double:
            box = self.tree.bbox(item)
            if box:
                self.tree.event_generate("<Double-1>", x=box[0] + 5, y=box[1] + 5)

    def selected_id(self):
        selection = self.tree.selection()
        return int(selection[0]) if selection else None

    def all_values(self):
        return [self.raw.get(i, ()) for i in self.tree.get_children()]

    def headings(self):
        return [self.tree.heading(c, "text").strip() for c in self.tree["columns"]]


def filter_field(bar, column, caption, widget, padx=(0, 16)):
    """Поле панели поиска с подписью над ним (как в прототипе)."""
    ttk.Label(bar, text=caption, style="Caption.TLabel").grid(row=0, column=column, sticky="w",
                                                             padx=padx, pady=(0, 4))
    widget.grid(row=1, column=column, sticky="w", padx=padx)
    return widget


class Field:
    """Описание поля формы.

    kind: "entry" – поле ввода, "password" – пароль, "combo" – выпадающий список
    (options – список строк), "display" – поле только для чтения.
    """

    def __init__(self, key, label, kind="entry", options=(), hint=""):
        self.key, self.label, self.kind, self.options, self.hint = key, label, kind, options, hint


class FormDialog(tk.Toplevel):
    """Модальная форма добавления или изменения записи с кнопками «Сохранить» и «Отмена».

    on_save(values) получает словарь {ключ: строка}. Если данные неверны, on_save выбрасывает
    ValidationError: выводится сообщение, форма остаётся открытой, запись не сохраняется.
    """

    def __init__(self, master, title, fields, values=None, on_save=None, width=46, ok_text="Сохранить"):
        super().__init__(master)
        self.withdraw()
        self.title(title)
        self.configure(background=theme.CARD)
        self.resizable(False, False)
        self.transient(master.winfo_toplevel())
        self.on_save = on_save
        self.saved = False
        self.vars, self.widgets = {}, {}
        values = values or {}

        ttk.Label(self, text=title, style="Title.TLabel", padding=(28, 22, 28, 6)).pack(anchor="w")
        body = ttk.Frame(self, padding=(28, 8, 28, 8))
        body.pack(fill="both", expand=True)
        for row, field in enumerate(fields):
            ttk.Label(body, text=field.label, foreground=theme.MUTED).grid(
                row=row, column=0, sticky="w", padx=(0, 20), pady=6)
            var = tk.StringVar(value=values.get(field.key, ""))
            if field.kind == "combo":
                widget = ttk.Combobox(body, textvariable=var, values=list(field.options),
                                      state="readonly", width=width - 3)
            elif field.kind == "display":
                widget = ttk.Entry(body, textvariable=var, state="readonly", width=width)
            else:
                widget = ttk.Entry(body, textvariable=var, width=width,
                                   show="•" if field.kind == "password" else "")
            widget.grid(row=row, column=1, sticky="we", pady=6)
            if field.hint:
                ttk.Label(body, text=field.hint, style="Hint.TLabel").grid(
                    row=row, column=2, sticky="w", padx=(10, 0))
            self.vars[field.key], self.widgets[field.key] = var, widget

        buttons = ttk.Frame(self, padding=(28, 14, 28, 24))
        buttons.pack(fill="x")
        ttk.Button(buttons, text="Отмена", width=14, command=self.destroy).pack(side="right")
        ttk.Button(buttons, text=ok_text, width=14, style="Primary.TButton",
                   command=self.save).pack(side="right", padx=(0, 12))
        self.bind("<Return>", lambda _e: self.save())
        self.bind("<Escape>", lambda _e: self.destroy())

    def show(self):
        """Открывает форму и ждёт её закрытия. Возвращает True, если запись сохранена."""
        center_window(self, self.master.winfo_toplevel())
        self.deiconify()
        self.grab_set()
        for widget in self.widgets.values():
            if str(widget.cget("state")) != "readonly" or isinstance(widget, ttk.Combobox):
                widget.focus_set()
                break
        self.wait_window()
        return self.saved

    def values(self):
        return {key: var.get() for key, var in self.vars.items()}

    def save(self):
        try:
            if self.on_save is not None:
                self.on_save(self.values())
        except (ValidationError, mysql.connector.Error) as error:
            show_error(self, error)
            return
        self.saved = True
        self.destroy()


def unique_labels(records, make_label):
    """Подписи для выпадающего списка: {подпись: id}; одинаковые подписи дополняются номером."""
    labels = {}
    for record in records:
        label = make_label(record)
        if label in labels:
            label = f"{label} (№ {record['id']})"
        labels[label] = record["id"]
    return labels
