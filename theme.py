"""Оформление программы по прототипу интерфейса (лабораторная работа №5, Figma):
цвета, шрифты и стили элементов ttk."""

import tkinter as tk
from tkinter import font as tkfont
from tkinter import ttk

FONT = "Segoe UI"
FONT_SEMI = "Segoe UI Semibold"

# цвета прототипа
BG = "#F3F5F8"          # фон окна
HEAD = "#1E3A5F"        # тёмно-синяя шапка
HEAD_HOVER = "#2A4A73"
HEAD_TEXT = "#CBD5E1"   # светлый текст в шапке
TEXT = "#1F2937"
MUTED = "#6B7280"       # подписи полей, заголовки столбцов
LINE = "#E5E7EB"        # линии и рамки карточек
BORDER = "#CBD5E1"      # рамки полей и кнопок
CARD = "#FFFFFF"
BLUE = "#2563EB"        # основная кнопка, активная вкладка
BLUE_HOVER = "#1D4ED8"
THEAD = "#F1F5F9"       # шапка таблицы
ZEBRA = "#FAFBFC"       # чётные строки
SELECTED = "#DBEAFE"    # выбранная строка
DISABLED = "#F3F4F6"
ERROR = "#B91C1C"

# цветные метки статусов: (фон, текст)
BADGES = {
    "Новый": ("#E0E7FF", "#3730A3"),
    "Назначен": ("#FEF3C7", "#92400E"),
    "В пути": ("#DBEAFE", "#1E40AF"),
    "Доставлен": ("#DCFCE7", "#166534"),
    "Отменён": ("#FEE2E2", "#991B1B"),
    "Свободен": ("#DCFCE7", "#166534"),
    "Занят": ("#FFEDD5", "#9A3412"),
}


def badge_colors(text):
    """Цвета метки по началу текста («Занят (заказ № 9)» → «Занят»)."""
    for key, colors in BADGES.items():
        if text.startswith(key):
            return colors
    return THEAD, MUTED


def apply(root):
    """Настраивает шрифты и стили ttk для всего приложения."""
    for name in ("TkDefaultFont", "TkTextFont", "TkMenuFont", "TkHeadingFont"):
        tkfont.nametofont(name).configure(family=FONT, size=10)
    root.configure(background=BG)
    root.option_add("*TCombobox*Listbox.font", (FONT, 10))
    root.option_add("*TCombobox*Listbox.background", CARD)
    root.option_add("*TCombobox*Listbox.foreground", TEXT)
    root.option_add("*TCombobox*Listbox.selectBackground", SELECTED)
    root.option_add("*TCombobox*Listbox.selectForeground", TEXT)

    style = ttk.Style(root)
    style.theme_use("clam")
    style.configure(".", background=CARD, foreground=TEXT, font=(FONT, 10), bordercolor=BORDER,
                    lightcolor=CARD, darkcolor=CARD, troughcolor=BG, focuscolor=BLUE,
                    selectbackground=SELECTED, selectforeground=TEXT)

    style.configure("TFrame", background=CARD)
    style.configure("TLabel", background=CARD, foreground=TEXT)
    style.configure("Caption.TLabel", foreground=MUTED, font=(FONT_SEMI, 9))
    style.configure("Hint.TLabel", foreground=MUTED, font=(FONT, 9))
    style.configure("Error.TLabel", foreground=ERROR)
    style.configure("Count.TLabel", foreground=MUTED, font=(FONT_SEMI, 10))
    style.configure("Total.TLabel", font=(FONT, 10, "bold"))
    style.configure("Title.TLabel", font=(FONT, 15, "bold"))
    style.configure("Subtitle.TLabel", foreground=MUTED)

    # кнопки: обычная (белая с рамкой), основная (синяя), кнопка в тёмной шапке
    style.configure("TButton", background=CARD, foreground=TEXT, bordercolor=BORDER,
                    lightcolor=CARD, darkcolor=CARD, padding=(14, 6), font=(FONT_SEMI, 10),
                    focusthickness=0, borderwidth=1, relief="raised")
    style.map("TButton", background=[("pressed", "#E2E8F0"), ("active", "#F1F5F9")],
              lightcolor=[("pressed", "#E2E8F0"), ("active", "#F1F5F9")],
              darkcolor=[("pressed", "#E2E8F0"), ("active", "#F1F5F9")],
              bordercolor=[("focus", "#93C5FD")])
    style.configure("Primary.TButton", background=BLUE, foreground="#FFFFFF", bordercolor=BLUE,
                    lightcolor=BLUE, darkcolor=BLUE)
    style.map("Primary.TButton", background=[("pressed", "#1E40AF"), ("active", BLUE_HOVER)],
              lightcolor=[("pressed", "#1E40AF"), ("active", BLUE_HOVER)],
              darkcolor=[("pressed", "#1E40AF"), ("active", BLUE_HOVER)],
              bordercolor=[("focus", "#1E40AF")], foreground=[("disabled", "#E5E7EB")])
    style.configure("Header.TButton", background=HEAD, foreground="#FFFFFF", bordercolor="#FFFFFF",
                    lightcolor=HEAD, darkcolor=HEAD, padding=(16, 4))
    style.map("Header.TButton", background=[("pressed", HEAD), ("active", HEAD_HOVER)],
              lightcolor=[("active", HEAD_HOVER)], darkcolor=[("active", HEAD_HOVER)],
              bordercolor=[("focus", "#FFFFFF")])

    # поля ввода и выпадающие списки
    style.configure("TEntry", fieldbackground=CARD, foreground=TEXT, bordercolor=BORDER,
                    lightcolor=CARD, darkcolor=CARD, padding=(8, 5), insertcolor=TEXT)
    style.map("TEntry", bordercolor=[("focus", BLUE)], lightcolor=[("focus", BLUE)],
              fieldbackground=[("readonly", DISABLED), ("disabled", DISABLED)],
              foreground=[("readonly", MUTED), ("disabled", MUTED)])
    style.configure("TCombobox", fieldbackground=CARD, background=CARD, foreground=TEXT,
                    bordercolor=BORDER, lightcolor=CARD, darkcolor=CARD, arrowcolor=MUTED,
                    padding=(8, 5), arrowsize=14)
    style.map("TCombobox", bordercolor=[("focus", BLUE)], lightcolor=[("focus", BLUE)],
              fieldbackground=[("disabled", DISABLED), ("readonly", CARD)],
              background=[("active", CARD), ("pressed", CARD)],
              foreground=[("disabled", MUTED)],
              selectbackground=[("readonly", CARD)], selectforeground=[("readonly", TEXT)])

    # таблица
    style.layout("Treeview", [("Treeview.treearea", {"sticky": "nswe"})])
    style.configure("Treeview", background=CARD, fieldbackground=CARD, foreground=TEXT,
                    rowheight=34, borderwidth=0, font=(FONT, 10))
    style.map("Treeview", background=[("selected", SELECTED)], foreground=[("selected", TEXT)])
    style.configure("Treeview.Heading", background=THEAD, foreground=MUTED, font=(FONT_SEMI, 10),
                    relief="flat", borderwidth=0, padding=(6, 8), bordercolor=THEAD,
                    lightcolor=THEAD, darkcolor=THEAD)
    style.map("Treeview.Heading", background=[("active", "#E8EEF5")])
    style.configure("Vertical.TScrollbar", background="#E2E8F0", troughcolor=CARD,
                    bordercolor=CARD, lightcolor="#E2E8F0", darkcolor="#E2E8F0",
                    arrowcolor=MUTED, gripcount=0)
    style.map("Vertical.TScrollbar", background=[("active", BORDER)])


def rounded_rect(canvas, x0, y0, x1, y1, r, **kw):
    """Прямоугольник со скруглёнными углами на холсте (метки статусов)."""
    points = [x0 + r, y0, x1 - r, y0, x1, y0, x1, y0 + r, x1, y1 - r, x1, y1,
              x1 - r, y1, x0 + r, y1, x0, y1, x0, y1 - r, x0, y0 + r, x0, y0]
    return canvas.create_polygon(points, smooth=True, **kw)


def card(master, **pack):
    """Белая карточка с тонкой рамкой, как в прототипе."""
    frame = tk.Frame(master, bg=CARD, highlightbackground=LINE, highlightcolor=LINE,
                     highlightthickness=1, bd=0)
    if pack:
        frame.pack(**pack)
    return frame
