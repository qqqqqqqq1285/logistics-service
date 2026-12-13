"""Печатная форма «Документ перевозки» (п. 5.4 ТЗ, рисунок 12).

Документ формируется в формате HTML в кодировке UTF-8 и открывается в браузере для печати.
"""

import tempfile
import webbrowser
from html import escape
from pathlib import Path

from rules import format_date, format_date_long, format_money, format_number, format_phone, short_name

DOCUMENTS_DIR = Path(__file__).resolve().parent / "documents"

TEMPLATE = """<!DOCTYPE html>
<html lang="ru">
<head>
<meta charset="utf-8">
<title>Документ перевозки № {number}</title>
<style>
  body {{ font-family: "Times New Roman", serif; font-size: 14pt; margin: 0; background: #eee; }}
  .page {{ width: 180mm; min-height: 250mm; margin: 10mm auto; padding: 15mm; background: #fff;
           box-shadow: 0 0 4px rgba(0, 0, 0, .3); }}
  h1 {{ font-size: 16pt; text-align: center; margin: 0 0 4pt; }}
  .date {{ text-align: center; margin-bottom: 18pt; }}
  table.data {{ width: 100%; border-collapse: collapse; }}
  table.data td {{ border: 1px solid #000; padding: 6pt 8pt; vertical-align: top; }}
  table.data td:first-child {{ width: 42%; }}
  table.sign {{ width: 100%; margin-top: 30pt; border-collapse: collapse; }}
  table.sign td {{ padding: 14pt 4pt 0; vertical-align: bottom; }}
  .line {{ border-bottom: 1px solid #000; text-align: center; height: 18pt; }}
  .caption {{ font-size: 10pt; text-align: center; padding-top: 2pt !important; }}
  .print {{ text-align: center; margin: 10mm 0 0; }}
  .print button {{ font-size: 12pt; padding: 6pt 18pt; }}
  @media print {{
    body {{ background: #fff; }}
    .page {{ margin: 0; box-shadow: none; }}
    .print {{ display: none; }}
  }}
</style>
</head>
<body>
<div class="print"><button onclick="window.print()">Печать</button></div>
<div class="page">
  <h1>ДОКУМЕНТ ПЕРЕВОЗКИ № {number}</h1>
  <div class="date">от {order_date}</div>
  <table class="data">
{rows}
  </table>
  <table class="sign">
{signatures}
  </table>
</div>
</body>
</html>
"""


def build_html(order, dispatcher_name):
    rows = [
        ("Клиент (грузоотправитель)", order["client_name"]),
        ("Телефон клиента", format_phone(order["client_phone"])),
        ("Адрес погрузки", order["load_address"]),
        ("Адрес доставки", order["delivery_address"]),
        ("Описание груза", order["cargo_description"]),
        ("Вес груза, кг", format_number(order["weight_kg"])),
        ("Расстояние, км", format_number(order["distance_km"])),
        ("Дата доставки", format_date(order["delivery_date"])),
        ("Транспортное средство", f"{order['vehicle_model']}, гос. номер {order['plate_number']}"),
        ("Водитель", f"{order['driver_name']}, вод. удостоверение {order['license_number']}"),
        ("Стоимость перевозки, руб.", format_money(order["cost"])),
    ]
    row_html = "\n".join(f"    <tr><td>{escape(label)}</td><td>{escape(str(value))}</td></tr>"
                         for label, value in rows)
    signers = [("Диспетчер", short_name(dispatcher_name)),
               ("Водитель", short_name(order["driver_name"])),
               ("Клиент", order["client_name"])]
    sign_html = "\n".join(
        f"    <tr><td style=\"width:22%\">{title}</td><td class=\"line\" style=\"width:33%\"></td>"
        f"<td style=\"width:5%\"></td><td class=\"line\">{escape(name)}</td></tr>\n"
        f"    <tr><td></td><td class=\"caption\">(подпись)</td><td></td>"
        f"<td class=\"caption\">(Ф.И.О.)</td></tr>"
        for title, name in signers)
    return TEMPLATE.format(number=order["id"], order_date=format_date_long(order["order_date"]),
                           rows=row_html, signatures=sign_html)


def open_waybill(order, dispatcher_name):
    """Сохраняет документ в папку documents (или во временную папку) и открывает его в браузере."""
    html = build_html(order, dispatcher_name)
    name = f"Документ перевозки № {order['id']}.html"
    try:
        DOCUMENTS_DIR.mkdir(exist_ok=True)
        path = DOCUMENTS_DIR / name
        path.write_text(html, encoding="utf-8")
    except OSError:
        path = Path(tempfile.gettempdir()) / name
        path.write_text(html, encoding="utf-8")
    webbrowser.open(path.as_uri())
    return path
