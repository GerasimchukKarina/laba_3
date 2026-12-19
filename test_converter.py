# -*- coding: utf-8 -*-
"""Модульные тесты логики конвертера (запуск: python -m unittest -v)."""
import unittest

import converter_logic as cl


class ParseNumberTests(unittest.TestCase):
    def test_comma_and_dot(self):
        self.assertEqual(cl.parse_number("12,5"), 12.5)
        self.assertEqual(cl.parse_number(" 1 000.25 "), 1000.25)

    def test_exponent(self):
        self.assertEqual(cl.parse_number("1e3"), 1000.0)

    def test_errors(self):
        for bad in ("", "   ", "abc", "1,2,3", "nan", "inf", "-inf", "1" * 50):
            with self.assertRaises(cl.ConversionError, msg=bad):
                cl.parse_number(bad)


class ConvertTests(unittest.TestCase):
    def test_length(self):
        res = cl.convert(1, "Длина", "Километр (км)", "Метр (м)")
        self.assertAlmostEqual(res, 1000.0)
        res = cl.convert(1, "Длина", "Миля (mi)", "Километр (км)")
        self.assertAlmostEqual(res, 1.609344)

    def test_mass_and_time(self):
        self.assertAlmostEqual(
            cl.convert(2, "Масса", "Тонна (т)", "Килограмм (кг)"), 2000.0)
        self.assertAlmostEqual(
            cl.convert(1, "Время", "Сутки (сут)", "Час (ч)"), 24.0)

    def test_temperature(self):
        self.assertAlmostEqual(
            cl.convert(100, "Температура", "Цельсий (°C)", "Фаренгейт (°F)"),
            212.0)
        self.assertAlmostEqual(
            cl.convert(0, "Температура", "Цельсий (°C)", "Кельвин (K)"),
            273.15)

    def test_absolute_zero(self):
        with self.assertRaises(cl.ConversionError):
            cl.convert(-300, "Температура", "Цельсий (°C)", "Кельвин (K)")

    def test_overflow(self):
        with self.assertRaises(cl.ConversionError):
            cl.convert(1e308, "Длина", "Километр (км)", "Миллиметр (мм)")

    def test_unknown_unit(self):
        with self.assertRaises(cl.ConversionError):
            cl.convert(1, "Длина", "Парсек", "Метр (м)")

    def test_roundtrip_all_categories(self):
        for category in cl.CATEGORIES:
            units = cl.get_units(category)
            for a in units:
                for b in units:
                    there = cl.convert(37.5, category, a, b)
                    back = cl.convert(there, category, b, a)
                    self.assertAlmostEqual(back, 37.5, places=6)


class FormatTests(unittest.TestCase):
    def test_format(self):
        self.assertEqual(cl.format_result(0), "0")
        self.assertEqual(cl.format_result(1000.0), "1000")
        self.assertEqual(cl.format_result(1.5, 4), "1.5")
        self.assertEqual(cl.format_result(1e15, 3), "1.000e+15")


if __name__ == "__main__":
    unittest.main()
