"""ИС службы логистики: точка входа, окно авторизации и главное окно (п. 5.4 ТЗ)."""

import tkinter as tk
from tkinter import messagebox, ttk

import mysql.connector

import config
import theme
from database import CONNECTION_ERRORS, Database, describe_db_error
from rules import ValidationError, short_name
from tabs import AuditTab, ClientsTab, DriversTab, OrdersTab, ReportsTab, UsersTab, VehiclesTab
from widgets import center_window


class LoginFrame(tk.Frame):
    """Окно авторизации (рисунок 4, экран «Вход» прототипа)."""

    def __init__(self, master, db, on_success):
        super().__init__(master, bg=theme.HEAD, padx=60, pady=36)
        self.db = db
        self.on_success = on_success
        self.login_var = tk.StringVar()
        self.password_var = tk.StringVar()

        tk.Label(self, text="Информационная система службы логистики", bg=theme.HEAD, fg="#FFFFFF",
                 font=(theme.FONT, 17, "bold")).pack(pady=(0, 26))
        card = tk.Frame(self, bg=theme.CARD, padx=36, pady=30)
        card.pack()
        ttk.Label(card, text="Вход в систему", style="Title.TLabel").pack()
        ttk.Label(card, text="Введите логин и пароль учётной записи",
                  style="Subtitle.TLabel").pack(pady=(4, 22))
        ttk.Label(card, text="Логин", style="Caption.TLabel").pack(anchor="w", pady=(0, 4))
        login_entry = ttk.Entry(card, textvariable=self.login_var, width=38)
        login_entry.pack(fill="x")
        ttk.Label(card, text="Пароль", style="Caption.TLabel").pack(anchor="w", pady=(16, 4))
        password_entry = ttk.Entry(card, textvariable=self.password_var, width=38, show="•")
        password_entry.pack(fill="x")
        self.message = ttk.Label(card, text="", style="Error.TLabel", wraplength=330, justify="center")
        self.message.pack(pady=(12, 10))
        ttk.Button(card, text="Войти", style="Primary.TButton", command=self.login).pack(fill="x", ipady=3)
        ttk.Button(card, text="Выход", command=master.on_close).pack(fill="x", ipady=3, pady=(10, 0))

        login_entry.bind("<Return>", lambda _e: password_entry.focus_set())
        password_entry.bind("<Return>", lambda _e: self.login())
        login_entry.focus_set()

    def login(self):
        login, password = self.login_var.get().strip(), self.password_var.get()
        if not login or not password:
            self.message.configure(text="Введите логин и пароль.")
            return
        self.message.configure(text="Подключение к серверу…")
        self.update_idletasks()
        try:
            self.db.connect(login, password)
        except ValidationError as error:
            self.message.configure(text=str(error))
            return
        except mysql.connector.Error as error:
            text = describe_db_error(error)
            self.message.configure(text=text)
            if error.errno in CONNECTION_ERRORS or error.errno is None or error.errno == 1049:
                messagebox.showerror("Ошибка подключения", text, parent=self)
            self.password_var.set("")
            return
        self.on_success()


class MainFrame(tk.Frame):
    """Главное окно (рисунок 5): тёмная шапка, строка вкладок и карточка с содержимым вкладки."""

    def __init__(self, master, db, on_logout):
        super().__init__(master, bg=theme.BG)
        self.db = db
        user = db.user

        header = tk.Frame(self, bg=theme.HEAD, height=56)
        header.pack(fill="x")
        header.pack_propagate(False)
        tk.Label(header, text=config.APP_TITLE, bg=theme.HEAD, fg="#FFFFFF",
                 font=(theme.FONT, 15, "bold")).pack(side="left", padx=24)
        ttk.Button(header, text="Выйти", style="Header.TButton",
                   command=on_logout).pack(side="right", padx=(14, 24))
        tk.Label(header, text=f"{short_name(user['full_name'])} · {user['role']}", bg=theme.HEAD,
                 fg=theme.HEAD_TEXT, font=(theme.FONT, 10)).pack(side="right")

        tabbar = tk.Frame(self, bg=theme.CARD)
        tabbar.pack(fill="x")
        tk.Frame(self, bg=theme.LINE, height=1).pack(fill="x")
        body = tk.Frame(self, bg=theme.BG, padx=24, pady=16)
        body.pack(fill="both", expand=True)
        self.card = theme.card(body, fill="both", expand=True)

        self.tabs = [
            (OrdersTab(self.card, db, user["full_name"]), "Заказы"),
            (ClientsTab(self.card, db), "Клиенты"),
            (DriversTab(self.card, db), "Водители"),
            (VehiclesTab(self.card, db), "Транспорт"),
            (ReportsTab(self.card, db), "Отчёты"),
        ]
        if db.is_admin:
            self.tabs.append((UsersTab(self.card, db), "Пользователи"))
            self.tabs.append((AuditTab(self.card, db), "Журнал аудита"))
        self.tab_labels = []
        for index, (_tab, title) in enumerate(self.tabs):
            item = tk.Frame(tabbar, bg=theme.CARD)
            item.pack(side="left", padx=(16 if index == 0 else 0, 0))
            label = tk.Label(item, text=title, bg=theme.CARD, fg=theme.MUTED, cursor="hand2",
                             font=(theme.FONT_SEMI, 11), padx=16, pady=11)
            label.pack()
            line = tk.Frame(item, bg=theme.CARD, height=3)
            line.pack(fill="x", padx=8)
            label.bind("<Button-1>", lambda _e, i=index: self.select(i))
            label.bind("<Enter>", lambda _e, i=index: self.hover(i, True))
            label.bind("<Leave>", lambda _e, i=index: self.hover(i, False))
            self.tab_labels.append((label, line))
        self.current = None
        self.select(0)

    def select(self, index):
        """Показывает вкладку; данные перечитываются: их могли изменить другие пользователи."""
        if self.current is not None:
            self.tabs[self.current][0].pack_forget()
        self.current = index
        for i, (label, line) in enumerate(self.tab_labels):
            active = i == index
            label.configure(fg=theme.BLUE if active else theme.MUTED,
                            font=(theme.FONT, 11, "bold") if active else (theme.FONT_SEMI, 11))
            line.configure(bg=theme.BLUE if active else theme.CARD)
        tab = self.tabs[index][0]
        tab.pack(fill="both", expand=True)
        tab.refresh()

    def hover(self, index, inside):
        if index != self.current:
            self.tab_labels[index][0].configure(fg=theme.TEXT if inside else theme.MUTED)


class App(tk.Tk):
    def __init__(self):
        super().__init__()
        self.db = Database()
        self.frame = None
        theme.apply(self)
        self.protocol("WM_DELETE_WINDOW", self.on_close)
        self.report_callback_exception = self.on_unexpected_error
        self.show_login()

    def switch(self, frame):
        if self.frame is not None:
            self.frame.destroy()
        self.frame = frame
        frame.pack(fill="both", expand=True)

    def show_login(self):
        self.title("Вход в систему")
        self.minsize(0, 0)
        self.resizable(False, False)
        self.configure(background=theme.HEAD)
        self.switch(LoginFrame(self, self.db, self.show_main))
        self.geometry("")
        center_window(self)

    def show_main(self):
        self.title(config.APP_TITLE)
        self.resizable(True, True)
        self.configure(background=theme.BG)
        self.switch(MainFrame(self, self.db, self.logout))
        self.minsize(1100, 620)
        width = min(1340, self.winfo_screenwidth() - 40)
        height = min(760, self.winfo_screenheight() - 80)
        self.geometry(f"{width}x{height}+{(self.winfo_screenwidth() - width) // 2}+"
                      f"{max((self.winfo_screenheight() - height) // 2 - 20, 0)}")

    def logout(self):
        if messagebox.askyesno("Выход", "Завершить сеанс работы?", parent=self):
            self.db.close()
            self.show_login()

    def on_close(self):
        self.db.close()
        self.destroy()

    def on_unexpected_error(self, exc_type, exc, _tb):
        """Непредвиденная ошибка не завершает программу аварийно."""
        if isinstance(exc, mysql.connector.Error):
            messagebox.showerror("Ошибка базы данных", describe_db_error(exc), parent=self)
        else:
            messagebox.showerror("Ошибка", f"Непредвиденная ошибка: {exc_type.__name__}: {exc}",
                                 parent=self)


if __name__ == "__main__":
    App().mainloop()
