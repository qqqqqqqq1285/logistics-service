"""Правила предметной области и проверка вводимых данных.

Модуль не обращается к базе данных: здесь собраны статусы заказа, расчёт
стоимости перевозки (п. 5.5.1 ТЗ) и проверки полей ввода (п. 5.6 ТЗ).
"""

import re
from datetime import date, datetime
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

# Статусы заказа
STATUS_NEW = "Новый"
STATUS_ASSIGNED = "Назначен"
STATUS_ON_WAY = "В пути"
STATUS_DELIVERED = "Доставлен"
STATUS_CANCELLED = "Отменён"
STATUSES = (STATUS_NEW, STATUS_ASSIGNED, STATUS_ON_WAY, STATUS_DELIVERED, STATUS_CANCELLED)

# Незавершённые заказы: водитель и ТС такого заказа считаются занятыми
ACTIVE_STATUSES = (STATUS_NEW, STATUS_ASSIGNED, STATUS_ON_WAY)
# Статусы, для которых обязательно назначены водитель и ТС
STATUSES_WITH_CREW = (STATUS_ASSIGNED, STATUS_ON_WAY, STATUS_DELIVERED)
# Заказ можно отменить только до начала перевозки
CANCELLABLE_STATUSES = (STATUS_NEW, STATUS_ASSIGNED)
FINAL_STATUSES = (STATUS_DELIVERED, STATUS_CANCELLED)

NEXT_STATUS = {
    STATUS_NEW: STATUS_ASSIGNED,
    STATUS_ASSIGNED: STATUS_ON_WAY,
    STATUS_ON_WAY: STATUS_DELIVERED,
}

# Роли пользователей
ROLE_ADMIN = "Администратор"
ROLE_DISPATCHER = "Диспетчер"
ROLES = (ROLE_ADMIN, ROLE_DISPATCHER)

MONTHS_GENITIVE = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля",
                   "августа", "сентября", "октября", "ноября", "декабря")

MAX_NUMBER = Decimal("99999999.99")


class ValidationError(Exception):
    """Ошибка во введённых данных или нарушение правил предметной области."""


def allowed_statuses(current):
    """Статусы, которые можно выбрать для заказа с текущим статусом (включая текущий)."""
    result = [current]
    if current in NEXT_STATUS:
        result.append(NEXT_STATUS[current])
    if current in CANCELLABLE_STATUSES:
        result.append(STATUS_CANCELLED)
    return result


def check_status_change(current, new):
    """Проверяет переход «Новый» → «Назначен» → «В пути» → «Доставлен» и отмену до начала перевозки."""
    if new == current:
        return
    if new not in allowed_statuses(current):
        if current in FINAL_STATUSES:
            raise ValidationError(f"Заказ со статусом «{current}» изменить нельзя.")
        if new == STATUS_CANCELLED:
            raise ValidationError("Отменить можно только заказ, перевозка по которому ещё не началась.")
        raise ValidationError(f"Статус «{current}» нельзя сменить на «{new}». "
                              f"Следующий статус – «{NEXT_STATUS[current]}».")


def calc_cost(distance_km, rate_per_km):
    """Стоимость перевозки С = S × T, округлённая до копеек."""
    cost = Decimal(distance_km) * Decimal(rate_per_km)
    return cost.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


# ---------- Проверка полей ввода ----------

def required(value, field):
    value = value.strip()
    if not value:
        raise ValidationError(f"Заполните поле «{field}».")
    return value


def max_length(value, field, limit):
    if len(value) > limit:
        raise ValidationError(f"Поле «{field}» не должно быть длиннее {limit} символов.")
    return value


def text(value, field, limit, optional=False):
    value = value.strip()
    if not value and optional:
        return ""
    return max_length(required(value, field), field, limit)


def positive_number(value, field):
    """Положительное число с точностью до сотых; допускается десятичная запятая."""
    raw = required(value, field).replace(" ", "").replace(",", ".")
    try:
        number = Decimal(raw)
    except InvalidOperation:
        raise ValidationError(f"Поле «{field}»: введите число.") from None
    if not number.is_finite() or number <= 0:
        raise ValidationError(f"Поле «{field}»: значение должно быть больше нуля.")
    if number > MAX_NUMBER:
        raise ValidationError(f"Поле «{field}»: слишком большое значение.")
    if number != number.quantize(Decimal("0.01")):
        raise ValidationError(f"Поле «{field}»: допускается не более двух знаков после запятой.")
    return number.quantize(Decimal("0.01"))


def parse_date(value, field, optional=False):
    """Дата в формате ДД.ММ.ГГГГ."""
    value = value.strip()
    if not value and optional:
        return None
    required(value, field)
    try:
        return datetime.strptime(value, "%d.%m.%Y").date()
    except ValueError:
        raise ValidationError(f"Поле «{field}»: введите дату в формате ДД.ММ.ГГГГ.") from None


def phone(value, field="Телефон"):
    value = required(value, field)
    if re.fullmatch(r"\+?[0-9()\s-]+", value):
        digits = re.sub(r"[^0-9]", "", value)
        if value.startswith("+") and re.fullmatch(r"7[0-9]{10}", digits):
            return "+" + digits
        if not value.startswith("+") and re.fullmatch(r"[78]?[0-9]{10}", digits):
            return "+7" + digits[-10:]
    raise ValidationError(f"Поле «{field}»: введите российский номер в формате +7 (XXX) XXX-XX-XX.")


def format_phone(value):
    """Показывает российский номер по маске и сохраняет читаемость старых данных."""
    if not value:
        return ""
    try:
        number = phone(value)[2:]
    except ValidationError:
        return value
    return f"+7 ({number[:3]}) {number[3:6]}-{number[6:8]}-{number[8:]}"


def email(value, field="E-mail"):
    value = text(value, field, 100, optional=True)
    if value and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", value):
        raise ValidationError(f"Поле «{field}»: введите адрес электронной почты, например info@mail.ru.")
    return value


def login(value):
    value = required(value, "Логин")
    if not re.fullmatch(r"[A-Za-z0-9_]{3,32}", value):
        raise ValidationError("Логин должен состоять из 3–32 латинских букв, цифр или знаков «_».")
    return value


def password(value, confirm, optional=False):
    if not value and not confirm and optional:
        return None
    if len(value) < 6:
        raise ValidationError("Пароль должен содержать не менее 6 символов.")
    if value != confirm:
        raise ValidationError("Пароль и подтверждение пароля не совпадают.")
    return value


# ---------- Форматирование для вывода ----------

def format_date(value):
    return value.strftime("%d.%m.%Y") if value else ""


def format_date_long(value):
    """«05» ноября 2026 г. – для печатной формы."""
    return f"«{value.day:02d}» {MONTHS_GENITIVE[value.month - 1]} {value.year} г."


def format_money(value):
    if value is None:
        return ""
    return f"{Decimal(value):,.2f}".replace(",", " ").replace(".", ",")


def format_number(value):
    """Число без лишних нулей: 1500.00 → «1500», 12.50 → «12,5»."""
    if value is None:
        return ""
    text_value = f"{Decimal(value):f}"
    if "." in text_value:
        text_value = text_value.rstrip("0").rstrip(".")
    return text_value.replace(".", ",")


def short_name(full_name):
    """«Петров Пётр Петрович» → «Петров П.П.»."""
    parts = full_name.split()
    if len(parts) < 2:
        return full_name
    return parts[0] + " " + "".join(p[0] + "." for p in parts[1:3])


def today():
    return date.today()
