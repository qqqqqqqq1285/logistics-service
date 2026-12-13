#!python3.14
"""Запуск ИС службы логистики двойным щелчком (без окна консоли).

Первая строка выбирает обычный Python 3.14 (не 3.14t), в котором установлен драйвер MySQL.
Если программа не запустилась, причина показывается в окне сообщения.
"""

import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
os.chdir(HERE)
sys.path.insert(0, HERE)

try:
    import main
except Exception as error:  # без консоли ошибку иначе не видно
    import tkinter
    from tkinter import messagebox

    root = tkinter.Tk()
    root.withdraw()
    hint = ""
    if isinstance(error, ModuleNotFoundError) and error.name and error.name.startswith("mysql"):
        hint = ("\n\nНе установлен драйвер MySQL. Откройте папку программы, наберите cmd в адресной "
                "строке проводника и выполните:\npip install mysql-connector-python")
    messagebox.showerror("ИС службы логистики",
                         f"Программа не запустилась.\n{type(error).__name__}: {error}{hint}\n\n"
                         f"Python: {sys.executable}")
    sys.exit(1)

main.App().mainloop()
