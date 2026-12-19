# -*- coding: utf-8 -*-
"""Логика конвертера физических величин (без графического интерфейса).

Модуль не зависит от Tkinter, поэтому его можно тестировать отдельно.
"""
import math

# Допустимые значения точности (число знаков после запятой)
PRECISION_CHOICES = (2, 4, 6, 8, 10)

# Для каждой категории: {единица: коэффициент перевода в базовую единицу}.
# Первая единица в словаре считается базовой (коэффициент 1.0).
LINEAR_UNITS = {
    "Длина": {
        "Метр (м)": 1.0,
        "Километр (км)": 1000.0,
        "Сантиметр (см)": 0.01,
        "Миллиметр (мм)": 0.001,
        "Миля (mi)": 1609.344,
        "Ярд (yd)": 0.9144,
        "Фут (ft)": 0.3048,
        "Дюйм (in)": 0.0254,
    },
    "Масса": {
        "Килограмм (кг)": 1.0,
        "Грамм (г)": 0.001,
        "Миллиграмм (мг)": 1e-6,
        "Тонна (т)": 1000.0,
        "Фунт (lb)": 0.45359237,
        "Унция (oz)": 0.028349523125,
    },
    "Время": {
        "Секунда (с)": 1.0,
        "Минута (мин)": 60.0,
        "Час (ч)": 3600.0,
        "Сутки (сут)": 86400.0,
        "Неделя": 604800.0,
        "Миллисекунда (мс)": 0.001,
    },
    "Площадь": {
        "Квадратный метр (м²)": 1.0,
        "Квадратный километр (км²)": 1e6,
        "Квадратный сантиметр (см²)": 1e-4,
        "Гектар (га)": 1e4,
        "Акр (ac)": 4046.8564224,
        "Квадратный фут (ft²)": 0.09290304,
    },
    "Объём": {
        "Кубический метр (м³)": 1.0,
        "Литр (л)": 0.001,
        "Миллилитр (мл)": 1e-6,
        "Галлон США (gal)": 0.003785411784,
        "Кубический фут (ft³)": 0.028316846592,
    },
    "Скорость": {
        "Метр в секунду (м/с)": 1.0,
        "Километр в час (км/ч)": 1 / 3.6,
        "Миля в час (mph)": 0.44704,
        "Узел (kn)": 1852 / 3600,
    },
    "Давление": {
        "Паскаль (Па)": 1.0,
        "Килопаскаль (кПа)": 1000.0,
        "Бар (бар)": 1e5,
        "Атмосфера (атм)": 101325.0,
        "Мм рт. ст.": 133.322387415,
        "PSI (фунт/дюйм²)": 6894.757293168,
    },
    "Энергия": {
        "Джоуль (Дж)": 1.0,
        "Килоджоуль (кДж)": 1000.0,
        "Калория (кал)": 4.184,
        "Килокалория (ккал)": 4184.0,
        "Ватт-час (Вт·ч)": 3600.0,
        "Киловатт-час (кВт·ч)": 3.6e6,
    },
}

# Температура: функции перевода в кельвины и обратно
TEMPERATURE_UNITS = {
    "Цельсий (°C)": (lambda c: c + 273.15, lambda k: k - 273.15),
    "Кельвин (K)": (lambda k: k, lambda k: k),
    "Фаренгейт (°F)": (lambda f: (f - 32) * 5 / 9 + 273.15,
                       lambda k: (k - 273.15) * 9 / 5 + 32),
    "Реомюр (°Ré)": (lambda r: r * 5 / 4 + 273.15,
                     lambda k: (k - 273.15) * 4 / 5),
}

TEMPERATURE = "Температура"
CATEGORIES = (TEMPERATURE,) + tuple(LINEAR_UNITS)

# Максимальная длина вводимого текста (защита от «вставки гигабайта»)
MAX_INPUT_LENGTH = 40


class ConversionError(ValueError):
    """Ошибка ввода или преобразования с понятным пользователю текстом."""


def get_units(category):
    """Возвращает список единиц измерения для категории."""
    if category == TEMPERATURE:
        return list(TEMPERATURE_UNITS)
    if category in LINEAR_UNITS:
        return list(LINEAR_UNITS[category])
    raise ConversionError(f"Неизвестная категория: {category!r}")


def parse_number(text):
    """Преобразует строку в число, допуская запятую как разделитель."""
    cleaned = text.strip().replace("\u00a0", "").replace(" ", "")
    cleaned = cleaned.replace(",", ".")
    if not cleaned:
        raise ConversionError("Введите число.")
    if len(cleaned) > MAX_INPUT_LENGTH:
        raise ConversionError("Слишком длинное число.")
    try:
        value = float(cleaned)
    except ValueError:
        raise ConversionError(
            f"«{text.strip()}» — это не число. Пример: 12,5 или 1e3."
        ) from None
    if not math.isfinite(value):
        raise ConversionError("Допускаются только конечные числа.")
    return value


def convert(value, category, from_unit, to_unit):
    """Переводит value из from_unit в to_unit внутри категории."""
    try:
        if category == TEMPERATURE:
            to_kelvin = TEMPERATURE_UNITS[from_unit][0]
            from_kelvin = TEMPERATURE_UNITS[to_unit][1]
            kelvin = to_kelvin(value)
            if kelvin < 0:
                raise ConversionError(
                    "Температура ниже абсолютного нуля невозможна."
                )
            result = from_kelvin(kelvin)
        else:
            units = LINEAR_UNITS[category]
            result = value * units[from_unit] / units[to_unit]
    except KeyError:
        raise ConversionError("Выбраны неверные единицы измерения.") from None
    except OverflowError:
        raise ConversionError("Результат слишком велик.") from None
    if not math.isfinite(result):
        raise ConversionError("Результат слишком велик.")
    return result


def format_result(value, digits=6):
    """Форматирует число: фиксированная точка или экспоненциальная запись."""
    if value == 0:
        return "0"
    if abs(value) >= 1e12 or abs(value) < 10 ** -digits:
        return f"{value:.{digits}e}"
    text = f"{value:.{digits}f}".rstrip("0").rstrip(".")
    return "0" if text in ("", "-0") else text
