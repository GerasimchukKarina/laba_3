
import json
import logging
import tkinter as tk
from datetime import datetime
from pathlib import Path
from tkinter import filedialog, messagebox, ttk

import converter_logic as cl

APP_TITLE = "Конвертер физических величин"
BASE_DIR = Path(__file__).resolve().parent
SETTINGS_FILE = BASE_DIR / "settings.json"
LOG_FILE = BASE_DIR / "converter.log"

DEFAULT_SIZE = (760, 540)
MIN_SIZE = (600, 460)
SIZE_PRESETS = {
    "Компактный (640×480)": (640, 480),
    "Обычный (760×540)": (760, 540),
    "Большой (980×680)": (980, 680),
}
DEFAULT_PRECISION = 6
MAX_HISTORY = 200

logging.basicConfig(
    filename=LOG_FILE,
    level=logging.INFO,
    encoding="utf-8",
    format="%(asctime)s %(levelname)s %(message)s",
)


def load_settings():
    """Читает настройки из JSON, при ошибке берёт значения по умолчанию."""
    settings = {
        "width": DEFAULT_SIZE[0],
        "height": DEFAULT_SIZE[1],
        "precision": DEFAULT_PRECISION,
    }
    try:
        with open(SETTINGS_FILE, encoding="utf-8") as file:
            data = json.load(file)
        width = int(data["width"])
        height = int(data["height"])
        precision = int(data["precision"])
        if precision in cl.PRECISION_CHOICES:
            settings["precision"] = precision
        if width >= MIN_SIZE[0] and height >= MIN_SIZE[1]:
            settings["width"], settings["height"] = width, height
    except (OSError, ValueError, KeyError, TypeError) as error:
        logging.info("Настройки не загружены: %s", error)
    return settings


class SizeDialog(tk.Toplevel):
    """Модальное диалоговое окно для ввода своего размера окна."""

    def __init__(self, parent, width, height, max_width, max_height):
        super().__init__(parent)
        self.title("Размер окна")
        self.resizable(False, False)
        self.transient(parent)
        self.result = None
        self._limits = (max_width, max_height)

        self.width_var = tk.StringVar(value=str(width))
        self.height_var = tk.StringVar(value=str(height))

        body = ttk.Frame(self, padding=14)
        body.grid(row=0, column=0)
        ttk.Label(body, text="Ширина (px):").grid(
            row=0, column=0, sticky="w", pady=4)
        ttk.Spinbox(
            body, from_=MIN_SIZE[0], to=max_width, width=8,
            textvariable=self.width_var,
        ).grid(row=0, column=1, padx=(10, 0))
        ttk.Label(body, text="Высота (px):").grid(
            row=1, column=0, sticky="w", pady=4)
        ttk.Spinbox(
            body, from_=MIN_SIZE[1], to=max_height, width=8,
            textvariable=self.height_var,
        ).grid(row=1, column=1, padx=(10, 0))
        hint = (f"Допустимо: {MIN_SIZE[0]}–{max_width} × "
                f"{MIN_SIZE[1]}–{max_height}")
        ttk.Label(body, text=hint, foreground="gray").grid(
            row=2, column=0, columnspan=2, pady=(6, 10))

        buttons = ttk.Frame(body)
        buttons.grid(row=3, column=0, columnspan=2)
        ttk.Button(buttons, text="Применить", command=self._on_ok).grid(
            row=0, column=0, padx=4)
        ttk.Button(buttons, text="Отмена", command=self.destroy).grid(
            row=0, column=1, padx=4)

        self.bind("<Return>", lambda _event: self._on_ok())
        self.bind("<Escape>", lambda _event: self.destroy())
        self.grab_set()  
        self.focus_set()
        self.wait_window(self)

    def _on_ok(self):
        """Проверяет введённые размеры и закрывает диалог."""
        try:
            width = int(self.width_var.get())
            height = int(self.height_var.get())
        except ValueError:
            messagebox.showerror(
                "Ошибка", "Введите целые числа.", parent=self)
            return
        max_width, max_height = self._limits
        if not (MIN_SIZE[0] <= width <= max_width
                and MIN_SIZE[1] <= height <= max_height):
            messagebox.showerror(
                "Ошибка", "Размер выходит за допустимые пределы.",
                parent=self)
            return
        self.result = (width, height)
        self.destroy()


class ConverterApp:
    """Главное окно приложения."""

    def __init__(self, root):
        self.root = root
        self.settings = load_settings()
        root.title(APP_TITLE)
        root.minsize(*MIN_SIZE)
        root.report_callback_exception = self.handle_exception
        root.protocol("WM_DELETE_WINDOW", self.on_exit)

        self.category_var = tk.StringVar(value=cl.CATEGORIES[0])
        self.value_var = tk.StringVar(value="1")
        self.from_var = tk.StringVar()
        self.to_var = tk.StringVar()
        self.result_var = tk.StringVar()
        self.error_var = tk.StringVar()
        self.size_var = tk.StringVar()
        self.precision_var = tk.IntVar(value=self.settings["precision"])

        self._build_menu()
        self._build_widgets()
        self._bind_keys()

        self.apply_size(self.settings["width"], self.settings["height"],
                        save=False)
        self.on_category_change()
        self.value_var.trace_add("write", lambda *_: self.update_result())

    def _build_menu(self):
        menubar = tk.Menu(self.root)

        file_menu = tk.Menu(menubar, tearoff=False)
        file_menu.add_command(label="Сохранить историю…",
                              accelerator="Ctrl+S",
                              command=self.save_history)
        file_menu.add_command(label="Очистить историю",
                              command=self.clear_history)
        file_menu.add_separator()
        file_menu.add_command(label="Выход", accelerator="Ctrl+Q",
                              command=self.on_exit)
        menubar.add_cascade(label="Файл", menu=file_menu)

        edit_menu = tk.Menu(menubar, tearoff=False)
        edit_menu.add_command(label="Поменять единицы местами",
                              accelerator="Ctrl+R", command=self.swap_units)
        edit_menu.add_command(label="Копировать результат",
                              accelerator="Ctrl+Shift+C",
                              command=self.copy_result)
        menubar.add_cascade(label="Правка", menu=edit_menu)

        settings_menu = tk.Menu(menubar, tearoff=False)
        size_menu = tk.Menu(settings_menu, tearoff=False)
        for title, (width, height) in SIZE_PRESETS.items():
            size_menu.add_command(
                label=title,
                command=lambda w=width, h=height: self.apply_size(w, h))
        size_menu.add_separator()
        size_menu.add_command(label="Свой размер…",
                              command=self.ask_custom_size)
        settings_menu.add_cascade(label="Размер окна", menu=size_menu)

        precision_menu = tk.Menu(settings_menu, tearoff=False)
        for digits in cl.PRECISION_CHOICES:
            precision_menu.add_radiobutton(
                label=f"{digits}", value=digits,
                variable=self.precision_var,
                command=self.on_precision_change)
        settings_menu.add_cascade(label="Знаков после запятой",
                                  menu=precision_menu)
        settings_menu.add_separator()
        settings_menu.add_command(label="Сбросить настройки",
                                  command=self.reset_settings)
        menubar.add_cascade(label="Настройки", menu=settings_menu)

        help_menu = tk.Menu(menubar, tearoff=False)
        help_menu.add_command(label="О программе", command=self.show_about)
        menubar.add_cascade(label="Справка", menu=help_menu)

        self.root.config(menu=menubar)

    def _build_widgets(self):
        main = ttk.Frame(self.root, padding=12)
        main.pack(fill="both", expand=True)
        main.columnconfigure(0, weight=1)
        main.rowconfigure(3, weight=1)


        top = ttk.Frame(main)
        top.grid(row=0, column=0, sticky="ew")
        top.columnconfigure(1, weight=1)
        ttk.Label(top, text="Категория:").grid(row=0, column=0, padx=(0, 8))
        self.category_box = ttk.Combobox(
            top, textvariable=self.category_var, values=cl.CATEGORIES,
            state="readonly")
        self.category_box.grid(row=0, column=1, sticky="ew")
        self.category_box.bind("<<ComboboxSelected>>",
                               lambda _e: self.on_category_change())


        box = ttk.LabelFrame(main, text="Преобразование", padding=10)
        box.grid(row=1, column=0, sticky="ew", pady=10)
        box.columnconfigure(1, weight=1)
        box.columnconfigure(2, weight=1)

        ttk.Label(box, text="Из:").grid(row=0, column=0, sticky="w")
        vcmd = (self.root.register(self._validate_length), "%P")
        self.value_entry = ttk.Entry(
            box, textvariable=self.value_var, validate="key",
            validatecommand=vcmd)
        self.value_entry.grid(row=0, column=1, sticky="ew", padx=6, pady=4)
        self.from_box = ttk.Combobox(
            box, textvariable=self.from_var, state="readonly")
        self.from_box.grid(row=0, column=2, sticky="ew", pady=4)

        ttk.Button(box, text="⇅ Поменять местами",
                   command=self.swap_units).grid(
            row=1, column=1, columnspan=2, pady=4)

        ttk.Label(box, text="В:").grid(row=2, column=0, sticky="w")
        ttk.Entry(box, textvariable=self.result_var,
                  state="readonly").grid(
            row=2, column=1, sticky="ew", padx=6, pady=4)
        self.to_box = ttk.Combobox(
            box, textvariable=self.to_var, state="readonly")
        self.to_box.grid(row=2, column=2, sticky="ew", pady=4)

        for combo in (self.from_box, self.to_box):
            combo.bind("<<ComboboxSelected>>",
                       lambda _e: self.update_result())

        buttons = ttk.Frame(main)
        buttons.grid(row=2, column=0, sticky="ew")
        ttk.Button(buttons, text="Преобразовать (Enter)",
                   command=self.add_to_history).pack(side="left")
        ttk.Button(buttons, text="Копировать результат",
                   command=self.copy_result).pack(side="left", padx=8)
        ttk.Label(buttons, textvariable=self.error_var,
                  foreground="#c62828").pack(side="left", padx=8)


        history_box = ttk.LabelFrame(main, text="История", padding=6)
        history_box.grid(row=3, column=0, sticky="nsew", pady=(10, 0))
        history_box.columnconfigure(0, weight=1)
        history_box.rowconfigure(0, weight=1)
        self.history = tk.Listbox(history_box, activestyle="none")
        scroll = ttk.Scrollbar(history_box, orient="vertical",
                               command=self.history.yview)
        self.history.configure(yscrollcommand=scroll.set)
        self.history.grid(row=0, column=0, sticky="nsew")
        scroll.grid(row=0, column=1, sticky="ns")


        ttk.Label(main, textvariable=self.size_var, anchor="e",
                  foreground="gray").grid(row=4, column=0, sticky="ew")
        self.root.bind("<Configure>", self._on_configure)

    def _bind_keys(self):
        """Горячие клавиши (дублируем для русской раскладки)."""
        bindings = {
            "<Return>": self.add_to_history,
            "<Control-s>": self.save_history,
            "<Control-S>": self.save_history,
            "<Control-q>": self.on_exit,
            "<Control-r>": self.swap_units,
            "<Control-Shift-C>": self.copy_result,
        }
        for sequence, handler in bindings.items():
            self.root.bind(sequence, lambda _event, h=handler: h())

    @staticmethod
    def _validate_length(proposed):
        return len(proposed) <= cl.MAX_INPUT_LENGTH

    def _on_configure(self, event):
        if event.widget is self.root:
            self.size_var.set(f"Размер окна: {event.width}×{event.height}")

    def on_category_change(self):
        """Заполняет списки единиц при смене категории."""
        try:
            units = cl.get_units(self.category_var.get())
        except cl.ConversionError as error:
            self.error_var.set(str(error))
            return
        for combo in (self.from_box, self.to_box):
            combo["values"] = units
        self.from_var.set(units[0])
        self.to_var.set(units[1] if len(units) > 1 else units[0])
        self.update_result()

    def on_precision_change(self):
        self.update_result()
        self.save_settings()

    def update_result(self):
        """Пересчитывает результат; возвращает True при успехе."""
        text = self.value_var.get()
        if not text.strip():
            self.result_var.set("")
            self.error_var.set("")
            return False
        try:
            value = cl.parse_number(text)
            result = cl.convert(value, self.category_var.get(),
                                self.from_var.get(), self.to_var.get())
            self.result_var.set(
                cl.format_result(result, self.precision_var.get()))
            self.error_var.set("")
            return True
        except cl.ConversionError as error:
            self.result_var.set("")
            self.error_var.set(str(error))
        except Exception:  # любая непредвиденная ошибка не должна ронять окно
            logging.exception("Ошибка при преобразовании")
            self.result_var.set("")
            self.error_var.set("Не удалось выполнить преобразование.")
        return False

    def add_to_history(self):
        """Добавляет текущее преобразование в историю."""
        if not self.update_result():
            self.value_entry.focus_set()
            return
        stamp = datetime.now().strftime("%H:%M:%S")
        line = (f"[{stamp}] {self.value_var.get().strip()} "
                f"{self.from_var.get()} = {self.result_var.get()} "
                f"{self.to_var.get()}")
        self.history.insert(0, line)
        if self.history.size() > MAX_HISTORY:
            self.history.delete(MAX_HISTORY, "end")

    def swap_units(self):
        from_unit, to_unit = self.from_var.get(), self.to_var.get()
        self.from_var.set(to_unit)
        self.to_var.set(from_unit)
        self.update_result()

    def copy_result(self):
        result = self.result_var.get()
        if not result:
            self.error_var.set("Нечего копировать: результата нет.")
            return
        try:
            self.root.clipboard_clear()
            self.root.clipboard_append(result)
        except tk.TclError as error:
            logging.warning("Буфер обмена недоступен: %s", error)
            messagebox.showwarning("Буфер обмена",
                                   "Не удалось скопировать результат.")

    
    def clear_history(self):
        self.history.delete(0, "end")

    def save_history(self):
        lines = self.history.get(0, "end")
        if not lines:
            messagebox.showinfo("История", "История пока пуста.")
            return
        path = filedialog.asksaveasfilename(
            title="Сохранить историю",
            defaultextension=".txt",
            initialfile="history.txt",
            filetypes=[("Текстовые файлы", "*.txt"), ("Все файлы", "*.*")],
        )
        if not path:
            return
        try:
            with open(path, "w", encoding="utf-8") as file:
                file.write("\n".join(reversed(lines)) + "\n")
        except OSError as error:
            logging.error("Не удалось сохранить историю: %s", error)
            messagebox.showerror(
                "Ошибка сохранения", f"Не удалось записать файл:\n{error}")

    
    def apply_size(self, width, height, save=True):
        """Устанавливает размер окна с учётом размеров экрана."""
        width = max(MIN_SIZE[0], min(width, self.root.winfo_screenwidth()))
        height = max(MIN_SIZE[1], min(height, self.root.winfo_screenheight()))
        self.root.geometry(f"{width}x{height}")
        if save:
            self.settings["width"], self.settings["height"] = width, height
            self.save_settings()

    def ask_custom_size(self):
        self.root.update_idletasks()
        dialog = SizeDialog(
            self.root, self.root.winfo_width(), self.root.winfo_height(),
            self.root.winfo_screenwidth(), self.root.winfo_screenheight())
        if dialog.result:
            self.apply_size(*dialog.result)

    def reset_settings(self):
        self.precision_var.set(DEFAULT_PRECISION)
        self.apply_size(*DEFAULT_SIZE)
        self.update_result()

    def save_settings(self):
        """Сохраняет настройки в JSON (кириллица пишется как есть, UTF-8)."""
        self.settings["precision"] = self.precision_var.get()
        try:
            with open(SETTINGS_FILE, "w", encoding="utf-8") as file:
                json.dump(self.settings, file, ensure_ascii=False, indent=2)
        except OSError as error:
            logging.warning("Настройки не сохранены: %s", error)

    
    def show_about(self):
        messagebox.showinfo(
            "О программе",
            f"{APP_TITLE}\n\nЛабораторная работа № 3, вариант 7.\n"
            "Python + Tkinter.\n\nКатегории: "
            + ", ".join(cl.CATEGORIES) + ".")

    def handle_exception(self, exc_type, exc_value, exc_traceback):
        """Показывает ошибку из обработчика событий, не закрывая программу."""
        logging.error("Необработанное исключение",
                      exc_info=(exc_type, exc_value, exc_traceback))
        try:
            messagebox.showerror(
                "Непредвиденная ошибка",
                f"{exc_type.__name__}: {exc_value}\n\n"
                "Программа продолжит работу.")
        except tk.TclError:
            pass

    def on_exit(self):
        if self.root.winfo_width() > 1:
            self.settings["width"] = self.root.winfo_width()
            self.settings["height"] = self.root.winfo_height()
        self.save_settings()
        self.root.destroy()


def enable_high_dpi():
    """На Windows включает чёткий (не размытый) текст на HiDPI-экранах."""
    try:
        import ctypes
        ctypes.windll.shcore.SetProcessDpiAwareness(1)
    except (ImportError, AttributeError, OSError):
        pass


def main():
    enable_high_dpi()
    root = tk.Tk()
    ConverterApp(root)
    root.mainloop()


if __name__ == "__main__":
    main()

