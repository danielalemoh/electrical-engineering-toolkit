
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import math
import csv
import sqlite3
import os


class EngineeringToolkit:

    # ==========================================
    # INITIALIZATION
    # ==========================================

    def __init__(self, root):
        self.root = root
        self.root.title("Electrical Engineering Toolkit v2.4")
        self.root.geometry("1150x750")
        self.root.minsize(950, 600)

        # DATABASE SETUP
        self.db_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "engineering_toolkit.db"
        )

        self.init_database()
        self.history = self.load_history()

        # THEME
        self.bg = "#F3F5F9"
        self.sidebar_color = "#17243A"
        self.accent = "#2563EB"
        self.text_color = "#1E293B"

        self.root.configure(bg=self.bg)

        self.create_sidebar()
        self.create_workspace()
        self.show_home()

    # ==========================================
    # DATABASE MANAGEMENT
    # ==========================================

    def init_database(self):
        with sqlite3.connect(self.db_path) as connection:
            connection.execute("""
                CREATE TABLE IF NOT EXISTS calculations (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    calculator TEXT NOT NULL,
                    inputs TEXT NOT NULL,
                    result TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            """)

    def load_history(self):
        with sqlite3.connect(self.db_path) as connection:
            connection.row_factory = sqlite3.Row

            rows = connection.execute("""
                SELECT id, calculator, inputs, result, created_at
                FROM calculations
                ORDER BY id DESC
            """).fetchall()

        return [
            {
                "id": row["id"],
                "calculator": row["calculator"],
                "inputs": row["inputs"],
                "result": row["result"],
                "created_at": row["created_at"]
            }
            for row in rows
        ]

    def record_history(self, calculator, inputs, result):
        try:
            with sqlite3.connect(self.db_path) as connection:
                cursor = connection.execute("""
                    INSERT INTO calculations
                    (calculator, inputs, result)
                    VALUES (?, ?, ?)
                """, (calculator, inputs, result))

                calculation_id = cursor.lastrowid

                created_at = connection.execute(
                    "SELECT created_at FROM calculations WHERE id = ?",
                    (calculation_id,)
                ).fetchone()[0]

            self.history.insert(0, {
                "id": calculation_id,
                "calculator": calculator,
                "inputs": inputs,
                "result": result,
                "created_at": created_at
            })

        except sqlite3.Error as error:
            messagebox.showerror(
                "Database Error",
                f"Could not save calculation:\n{error}"
            )

    def delete_history(self):
        try:
            with sqlite3.connect(self.db_path) as connection:
                connection.execute("DELETE FROM calculations")
                connection.execute(
                    "DELETE FROM sqlite_sequence "
                    "WHERE name = 'calculations'"
                )

            self.history.clear()
            return True

        except sqlite3.Error as error:
            messagebox.showerror(
                "Database Error",
                f"Could not clear history:\n{error}"
            )
            return False

    # ==========================================
    # CSV EXPORT
    # ==========================================

    def export_history(self):

        if not self.history:
            messagebox.showinfo(
                "Export History",
                "There are no calculations to export."
            )
            return

        file_path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV Files", "*.csv")],
            title="Export Calculation History",
            initialfile="engineering_calculations.csv"
        )

        if not file_path:
            return

        try:
            with open(
                file_path,
                "w",
                newline="",
                encoding="utf-8-sig"
            ) as file:

                writer = csv.writer(file)

                writer.writerow([
                    "Calculator",
                    "Inputs",
                    "Result",
                    "Date"
                ])

                for item in self.history:
                    writer.writerow([
                        item.get("calculator", ""),
                        item.get("inputs", ""),
                        item.get("result", ""),
                        item.get("created_at", "")
                    ])

            messagebox.showinfo(
                "Export Successful",
                f"Calculation history exported successfully.\n\n"
                f"Location:\n{file_path}"
            )

        except (OSError, csv.Error) as error:
            messagebox.showerror(
                "Export Error",
                str(error)
            )

    # ==========================================
    # MAIN LAYOUT
    # ==========================================

    def create_sidebar(self):
        self.sidebar = tk.Frame(
            self.root,
            bg=self.sidebar_color,
            width=230
        )
        self.sidebar.pack(side="left", fill="y")
        self.sidebar.pack_propagate(False)

        tk.Label(
            self.sidebar,
            text="ELECTRO\nTOOLKIT",
            font=("Arial", 19, "bold"),
            fg="white",
            bg=self.sidebar_color,
            justify="left"
        ).pack(anchor="w", padx=25, pady=(30, 35))

        self.nav_button("Dashboard", self.show_home)
        self.nav_button("Ohm's Law", self.show_ohms)
        self.nav_button("Electrical Power", self.show_power)
        self.nav_button("Resistance", self.show_resistance)
        self.nav_button("Energy Consumption", self.show_energy)
        self.nav_button("Voltage Divider", self.show_voltage_divider)
        self.nav_button("Unit Converter", self.show_converter)
        self.nav_button("Calculation History", self.show_history)

        tk.Button(
            self.sidebar,
            text="Exit Application",
            command=self.exit_app,
            font=("Arial", 10),
            fg="#FCA5A5",
            bg=self.sidebar_color,
            activebackground="#263750",
            activeforeground="white",
            relief="flat",
            anchor="w",
            padx=25,
            pady=12,
            cursor="hand2"
        ).pack(side="bottom", fill="x", pady=15)

    def nav_button(self, text, command):
        tk.Button(
            self.sidebar,
            text=text,
            command=command,
            font=("Arial", 10),
            fg="white",
            bg=self.sidebar_color,
            activebackground="#304766",
            activeforeground="white",
            relief="flat",
            anchor="w",
            padx=25,
            pady=11,
            cursor="hand2"
        ).pack(fill="x")

    def create_workspace(self):
        self.workspace = tk.Frame(self.root, bg=self.bg)
        self.workspace.pack(side="right", fill="both", expand=True)

    def clear_workspace(self):
        for widget in self.workspace.winfo_children():
            widget.destroy()

    def page_header(self, title, subtitle):
        tk.Label(
            self.workspace,
            text=title,
            font=("Arial", 23, "bold"),
            fg=self.text_color,
            bg=self.bg
        ).pack(anchor="w", padx=35, pady=(28, 5))

        tk.Label(
            self.workspace,
            text=subtitle,
            font=("Arial", 10),
            fg="#64748B",
            bg=self.bg
        ).pack(anchor="w", padx=35, pady=(0, 20))

    def calculator_card(self):
        card = tk.Frame(
            self.workspace,
            bg="white",
            highlightbackground="#E2E8F0",
            highlightthickness=1,
            padx=25,
            pady=22
        )
        card.pack(anchor="nw", padx=35, pady=10)
        return card

    def add_label(self, parent, text):
        tk.Label(
            parent,
            text=text,
            font=("Arial", 10, "bold"),
            fg=self.text_color,
            bg="white"
        ).pack(anchor="w", pady=(12, 5))

    def add_input(self, parent):
        entry = tk.Entry(
            parent,
            font=("Arial", 11),
            width=38,
            relief="solid",
            bd=1
        )
        entry.pack(anchor="w", ipady=7)
        return entry

    def add_button(self, parent, text, command):
        tk.Button(
            parent,
            text=text,
            command=command,
            font=("Arial", 10, "bold"),
            fg="white",
            bg=self.accent,
            activebackground="#1D4ED8",
            activeforeground="white",
            relief="flat",
            padx=20,
            pady=9,
            cursor="hand2"
        ).pack(anchor="w", pady=18)

    def add_result(self, parent):
        result = tk.Label(
            parent,
            text="Result will appear here.",
            font=("Arial", 12, "bold"),
            fg="#166534",
            bg="#F0FDF4",
            anchor="w",
            justify="left",
            padx=12,
            pady=12,
            wraplength=550
        )
        result.pack(fill="x", pady=8)
        return result

    def read_number(self, entry, field_name):
        value = entry.get().strip()

        if not value:
            raise ValueError(f"Please enter {field_name}.")

        try:
            number = float(value)
        except ValueError:
            raise ValueError(
                f"{field_name.capitalize()} must be a number."
            )

        if not math.isfinite(number):
            raise ValueError("Enter a valid finite number.")

        return number

    def reset_entries(self, entries, result):
        for entry in entries:
            entry.delete(0, tk.END)

        result.config(text="Result will appear here.")

    # ==========================================
    # DASHBOARD
    # ==========================================

    def show_home(self):
        self.clear_workspace()

        container = tk.Frame(self.workspace, bg=self.bg)
        container.pack(fill="both", expand=True)

        canvas = tk.Canvas(
            container,
            bg=self.bg,
            highlightthickness=0
        )
        canvas.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(
            container,
            orient="vertical",
            command=canvas.yview
        )
        scrollbar.pack(side="right", fill="y")

        canvas.configure(yscrollcommand=scrollbar.set)

        main = tk.Frame(canvas, bg=self.bg)

        window_id = canvas.create_window(
            (0, 0),
            window=main,
            anchor="nw"
        )

        def update_scroll_region(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def update_width(event):
            canvas.itemconfigure(window_id, width=event.width)

        main.bind("<Configure>", update_scroll_region)
        canvas.bind("<Configure>", update_width)

        def on_mousewheel(event):
            canvas.yview_scroll(int(-event.delta / 120), "units")

        def bind_mousewheel(event):
            canvas.bind_all("<MouseWheel>", on_mousewheel)

        def unbind_mousewheel(event):
            canvas.unbind_all("<MouseWheel>")

        canvas.bind("<Enter>", bind_mousewheel)
        canvas.bind("<Leave>", unbind_mousewheel)

        # DASHBOARD HEADER

        header = tk.Frame(main, bg=self.bg)
        header.pack(fill="x", padx=30, pady=(22, 20))

        header_left = tk.Frame(header, bg=self.bg)
        header_left.pack(side="left", fill="x", expand=True)

        tk.Label(
            header_left,
            text="ENGINEERING WORKSPACE",
            font=("Arial", 9, "bold"),
            fg=self.accent,
            bg=self.bg
        ).pack(anchor="w")

        tk.Label(
            header_left,
            text="Electrical Engineering Toolkit",
            font=("Arial", 23, "bold"),
            fg=self.text_color,
            bg=self.bg
        ).pack(anchor="w", pady=(5, 3))

        tk.Label(
            header_left,
            text="Professional tools for electrical engineering calculations.",
            font=("Arial", 10),
            fg="#64748B",
            bg=self.bg
        ).pack(anchor="w")

        tk.Label(
            header,
            text="VERSION 2.4",
            font=("Arial", 9, "bold"),
            fg="white",
            bg="#1E3A5F",
            padx=14,
            pady=9
        ).pack(side="right", anchor="n")

        # WELCOME PANEL

        welcome = tk.Frame(
            main,
            bg="#1D3557",
            padx=24,
            pady=19
        )
        welcome.pack(fill="x", padx=30, pady=(0, 18))

        tk.Label(
            welcome,
            text="Welcome to your engineering workspace",
            font=("Arial", 16, "bold"),
            fg="white",
            bg="#1D3557"
        ).pack(anchor="w")

        tk.Label(
            welcome,
            text=(
                "Perform electrical calculations, review results "
                "and access your engineering tools from one workspace."
            ),
            font=("Arial", 10),
            fg="#DCE7F5",
            bg="#1D3557",
            wraplength=700,
            justify="left"
        ).pack(anchor="w", pady=(7, 0))

        # STATISTICS

        stats = tk.Frame(main, bg=self.bg)
        stats.pack(fill="x", padx=30, pady=(0, 20))

        for index in range(3):
            stats.grid_columnconfigure(index, weight=1)

        stat_data = [
            ("AVAILABLE TOOLS", "6", "Electrical calculators"),
            (
                "TOTAL CALCULATIONS",
                str(len(self.history)),
                "Saved permanently"
            ),
            (
                "RECENT ACTIVITY",
                str(min(len(self.history), 5)),
                "Latest calculations"
            )
        ]

        for index, (heading, value, description) in enumerate(stat_data):
            panel = tk.Frame(
                stats,
                bg="white",
                highlightbackground="#DCE3EC",
                highlightthickness=1,
                padx=16,
                pady=13
            )
            panel.grid(
                row=0,
                column=index,
                sticky="nsew",
                padx=5
            )

            tk.Label(
                panel,
                text=heading,
                font=("Arial", 8, "bold"),
                fg="#64748B",
                bg="white"
            ).pack(anchor="w")

            tk.Label(
                panel,
                text=value,
                font=("Arial", 22, "bold"),
                fg=self.accent,
                bg="white"
            ).pack(anchor="w", pady=3)

            tk.Label(
                panel,
                text=description,
                font=("Arial", 9),
                fg="#64748B",
                bg="white"
            ).pack(anchor="w")

        # ENGINEERING MODULES

        tk.Label(
            main,
            text="ENGINEERING MODULES",
            font=("Arial", 11, "bold"),
            fg=self.text_color,
            bg=self.bg
        ).pack(anchor="w", padx=30, pady=(0, 10))

        modules = tk.Frame(main, bg=self.bg)
        modules.pack(fill="x", padx=25)

        for index in range(3):
            modules.grid_columnconfigure(index, weight=1)

        module_data = [
            (
                "01", "Ohm's Law",
                "Calculate voltage, current and resistance.",
                self.show_ohms
            ),
            (
                "02", "Electrical Power",
                "Determine power using voltage and current.",
                self.show_power
            ),
            (
                "03", "Resistance",
                "Calculate series and parallel resistance.",
                self.show_resistance
            ),
            (
                "04", "Energy Consumption",
                "Determine electrical energy in kWh.",
                self.show_energy
            ),
            (
                "05", "Voltage Divider",
                "Calculate output voltage in resistor circuits.",
                self.show_voltage_divider
            ),
            (
                "06", "Unit Converter",
                "Convert common electrical units.",
                self.show_converter
            )
        ]

        for index, (number, name, description, command) in enumerate(module_data):
            row = index // 3
            column = index % 3

            module = tk.Frame(
                modules,
                bg="white",
                highlightbackground="#DCE3EC",
                highlightthickness=1,
                padx=13,
                pady=13
            )
            module.grid(
                row=row,
                column=column,
                sticky="nsew",
                padx=5,
                pady=5
            )

            tk.Label(
                module,
                text=number,
                font=("Arial", 9, "bold"),
                fg=self.accent,
                bg="#EAF1FC",
                padx=9,
                pady=5
            ).pack(anchor="w")

            tk.Label(
                module,
                text=name,
                font=("Arial", 11, "bold"),
                fg=self.text_color,
                bg="white"
            ).pack(anchor="w", pady=(10, 5))

            tk.Label(
                module,
                text=description,
                font=("Arial", 9),
                fg="#64748B",
                bg="white",
                wraplength=210,
                justify="left",
                height=2
            ).pack(anchor="w")

            tk.Button(
                module,
                text="OPEN MODULE  →",
                command=command,
                font=("Arial", 8, "bold"),
                fg=self.accent,
                bg="white",
                activebackground="#EAF1FC",
                activeforeground=self.accent,
                relief="flat",
                cursor="hand2"
            ).pack(anchor="w", pady=(10, 0))

        # RECENT ACTIVITY

        activity_header = tk.Frame(main, bg=self.bg)
        activity_header.pack(fill="x", padx=30, pady=(20, 8))

        tk.Label(
            activity_header,
            text="RECENT CALCULATIONS",
            font=("Arial", 11, "bold"),
            fg=self.text_color,
            bg=self.bg
        ).pack(side="left")

        tk.Button(
            activity_header,
            text="VIEW HISTORY",
            command=self.show_history,
            font=("Arial", 8, "bold"),
            fg=self.accent,
            bg=self.bg,
            relief="flat",
            cursor="hand2"
        ).pack(side="right")

        activity = tk.Frame(
            main,
            bg="white",
            highlightbackground="#DCE3EC",
            highlightthickness=1,
            padx=15,
            pady=10
        )
        activity.pack(fill="x", padx=30, pady=(0, 25))

        if self.history:
            for item in self.history[:3]:
                row = tk.Frame(activity, bg="white")
                row.pack(fill="x", pady=5)

                tk.Label(
                    row,
                    text=item["calculator"],
                    font=("Arial", 9, "bold"),
                    fg=self.text_color,
                    bg="white"
                ).pack(side="left")

                tk.Label(
                    row,
                    text=item["result"],
                    font=("Arial", 9),
                    fg="#166534",
                    bg="white"
                ).pack(side="right")
        else:
            tk.Label(
                activity,
                text="No calculations yet. Open a module to get started.",
                font=("Arial", 9),
                fg="#64748B",
                bg="white",
                pady=8
            ).pack(anchor="w")

    # ==========================================
    # OHM'S LAW
    # ==========================================

    def show_ohms(self):
        self.clear_workspace()
        self.page_header(
            "Ohm's Law Calculator",
            "Calculate voltage, current or resistance."
        )

        card = self.calculator_card()

        self.add_label(card, "What do you want to calculate?")

        choice = ttk.Combobox(
            card,
            values=["Voltage", "Current", "Resistance"],
            state="readonly",
            width=35
        )
        choice.pack(anchor="w", ipady=5)
        choice.set("Voltage")

        self.add_label(card, "Voltage (V)")
        voltage = self.add_input(card)

        self.add_label(card, "Current (A)")
        current = self.add_input(card)

        self.add_label(card, "Resistance (Ω)")
        resistance = self.add_input(card)

        result = self.add_result(card)

        def calculate():
            try:
                option = choice.get()

                if option == "Voltage":
                    i = self.read_number(current, "current")
                    r = self.read_number(resistance, "resistance")

                    answer = i * r
                    unit = "V"
                    inputs = f"Current = {i} A, Resistance = {r} Ω"

                elif option == "Current":
                    v = self.read_number(voltage, "voltage")
                    r = self.read_number(resistance, "resistance")

                    if r == 0:
                        raise ValueError("Resistance cannot be zero.")

                    answer = v / r
                    unit = "A"
                    inputs = f"Voltage = {v} V, Resistance = {r} Ω"

                else:
                    v = self.read_number(voltage, "voltage")
                    i = self.read_number(current, "current")

                    if i == 0:
                        raise ValueError("Current cannot be zero.")

                    answer = v / i
                    unit = "Ω"
                    inputs = f"Voltage = {v} V, Current = {i} A"

                if not math.isfinite(answer):
                    raise ValueError("Calculation result is outside the valid range.")

                message = f"{option} = {answer:.4f} {unit}"
                result.config(text=message)

                self.record_history("Ohm's Law", inputs, message)

            except (ValueError, OverflowError) as error:
                messagebox.showerror("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)

        self.add_button(
            card,
            "Reset",
            lambda: self.reset_entries(
                [voltage, current, resistance], result
            )
        )

    # ==========================================
    # ELECTRICAL POWER
    # ==========================================

    def show_power(self):
        self.clear_workspace()
        self.page_header(
            "Electrical Power Calculator",
            "Calculate electrical power using P = VI."
        )

        card = self.calculator_card()

        self.add_label(card, "Voltage (V)")
        voltage = self.add_input(card)

        self.add_label(card, "Current (A)")
        current = self.add_input(card)

        result = self.add_result(card)

        def calculate():
            try:
                v = self.read_number(voltage, "voltage")
                i = self.read_number(current, "current")

                power = v * i

                if not math.isfinite(power):
                    raise ValueError("Calculation result is outside the valid range.")

                message = f"Power = {power:.4f} W"

                result.config(text=message)

                self.record_history(
                    "Electrical Power",
                    f"Voltage = {v} V, Current = {i} A",
                    message
                )

            except (ValueError, OverflowError) as error:
                messagebox.showerror("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)

        self.add_button(
            card,
            "Reset",
            lambda: self.reset_entries([voltage, current], result)
        )

    # ==========================================
    # RESISTANCE
    # ==========================================

    def show_resistance(self):
        self.clear_workspace()
        self.page_header(
            "Resistance Calculator",
            "Calculate series or parallel resistance."
        )

        card = self.calculator_card()

        self.add_label(card, "Connection Type")

        choice = ttk.Combobox(
            card,
            values=["Series", "Parallel"],
            state="readonly",
            width=35
        )
        choice.pack(anchor="w", ipady=5)
        choice.set("Series")

        self.add_label(card, "Resistor 1 (Ω)")
        r1 = self.add_input(card)

        self.add_label(card, "Resistor 2 (Ω)")
        r2 = self.add_input(card)

        self.add_label(card, "Resistor 3 (Ω) - Optional")
        r3 = self.add_input(card)

        result = self.add_result(card)

        def calculate():
            try:
                values = [
                    self.read_number(r1, "resistor 1"),
                    self.read_number(r2, "resistor 2")
                ]

                if r3.get().strip():
                    values.append(self.read_number(r3, "resistor 3"))

                if any(value <= 0 for value in values):
                    raise ValueError("All resistances must be positive.")

                if choice.get() == "Series":
                    answer = sum(values)
                else:
                    answer = 1 / sum(1 / value for value in values)

                message = f"Equivalent Resistance = {answer:.4f} Ω"

                result.config(text=message)

                self.record_history(
                    "Resistance",
                    f"Connection = {choice.get()}, Resistors = {values}",
                    message
                )

            except (ValueError, ZeroDivisionError, OverflowError) as error:
                messagebox.showerror("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)

        self.add_button(
            card,
            "Reset",
            lambda: self.reset_entries([r1, r2, r3], result)
        )

    # ==========================================
    # ENERGY CONSUMPTION
    # ==========================================

    def show_energy(self):
        self.clear_workspace()
        self.page_header(
            "Energy Consumption",
            "Calculate electrical energy consumed in kilowatt-hours."
        )

        card = self.calculator_card()

        self.add_label(card, "Power (Watts)")
        power = self.add_input(card)

        self.add_label(card, "Time (Hours)")
        time = self.add_input(card)

        result = self.add_result(card)

        def calculate():
            try:
                p = self.read_number(power, "power")
                t = self.read_number(time, "time")

                if p < 0 or t < 0:
                    raise ValueError("Power and time cannot be negative.")

                energy = (p * t) / 1000

                if not math.isfinite(energy):
                    raise ValueError("Calculation result is outside the valid range.")

                message = f"Energy Consumed = {energy:.4f} kWh"

                result.config(text=message)

                self.record_history(
                    "Energy Consumption",
                    f"Power = {p} W, Time = {t} hours",
                    message
                )

            except (ValueError, OverflowError) as error:
                messagebox.showerror("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)

        self.add_button(
            card,
            "Reset",
            lambda: self.reset_entries([power, time], result)
        )

    # ==========================================
    # VOLTAGE DIVIDER
    # ==========================================

    def show_voltage_divider(self):
        self.clear_workspace()
        self.page_header(
            "Voltage Divider",
            "Calculate output voltage in a series resistor circuit."
        )

        card = self.calculator_card()

        self.add_label(card, "Input Voltage (V)")
        voltage = self.add_input(card)

        self.add_label(card, "Resistor 1 (Ω)")
        r1 = self.add_input(card)

        self.add_label(card, "Resistor 2 (Ω)")
        r2 = self.add_input(card)

        result = self.add_result(card)

        def calculate():
            try:
                v = self.read_number(voltage, "input voltage")
                a = self.read_number(r1, "resistor 1")
                b = self.read_number(r2, "resistor 2")

                if a < 0 or b < 0 or a + b == 0:
                    raise ValueError(
                        "Resistances must be non-negative and their sum "
                        "must be greater than zero."
                    )

                output = v * (b / (a + b))

                if not math.isfinite(output):
                    raise ValueError("Calculation result is outside the valid range.")

                message = f"Output Voltage = {output:.4f} V"

                result.config(text=message)

                self.record_history(
                    "Voltage Divider",
                    f"Vin = {v} V, R1 = {a} Ω, R2 = {b} Ω",
                    message
                )

            except (ValueError, OverflowError) as error:
                messagebox.showerror("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)

        self.add_button(
            card,
            "Reset",
            lambda: self.reset_entries([voltage, r1, r2], result)
        )

    # ==========================================
    # UNIT CONVERTER
    # ==========================================

    def show_converter(self):
        self.clear_workspace()
        self.page_header(
            "Unit Converter",
            "Convert common electrical engineering units."
        )

        card = self.calculator_card()

        self.add_label(card, "Conversion Type")

        choice = ttk.Combobox(
            card,
            values=[
                "kilo to base",
                "base to kilo",
                "milli to base",
                "base to milli",
                "micro to base",
                "base to micro"
            ],
            state="readonly",
            width=35
        )
        choice.pack(anchor="w", ipady=5)
        choice.set("kilo to base")

        self.add_label(card, "Enter Value")
        value = self.add_input(card)

        result = self.add_result(card)

        def calculate():
            try:
                number = self.read_number(value, "value")
                conversion = choice.get()

                factors = {
                    "kilo to base": 1000,
                    "base to kilo": 0.001,
                    "milli to base": 0.001,
                    "base to milli": 1000,
                    "micro to base": 0.000001,
                    "base to micro": 1000000
                }

                answer = number * factors[conversion]

                if not math.isfinite(answer):
                    raise ValueError("Calculation result is outside the valid range.")

                message = f"Converted Value = {answer:.6g}"

                result.config(text=message)

                self.record_history(
                    "Unit Converter",
                    f"{number} ({conversion})",
                    message
                )

            except (ValueError, OverflowError) as error:
                messagebox.showerror("Input Error", str(error))

        self.add_button(card, "Convert", calculate)

        self.add_button(
            card,
            "Reset",
            lambda: self.reset_entries([value], result)
        )

    # ==========================================
    # CALCULATION HISTORY
    # ==========================================

    def show_history(self):
        self.clear_workspace()

        self.page_header(
            "Calculation History",
            "Review calculations saved permanently on this device."
        )

        card = self.calculator_card()

        history_list = tk.Listbox(
            card,
            width=75,
            height=15,
            font=("Arial", 10),
            relief="solid",
            bd=1
        )
        history_list.pack(fill="x", pady=10)

        details = tk.Label(
            card,
            text="Select a calculation to view its details.",
            font=("Arial", 10),
            bg="white",
            fg=self.text_color,
            justify="left",
            anchor="w",
            wraplength=600
        )
        details.pack(fill="x", pady=10)

        # DISPLAY SAVED CALCULATIONS

        for index, item in enumerate(self.history):
            history_list.insert(
                tk.END,
                f"{index + 1}. {item['calculator']} - {item['result']}"
            )

        # VIEW CALCULATION DETAILS

        def show_details(event):
            selection = history_list.curselection()

            if not selection:
                return

            item = self.history[selection[0]]

            details.config(
                text=(
                    f"Calculator: {item.get('calculator', '')}\n"
                    f"Inputs: {item.get('inputs', '')}\n"
                    f"Result: {item.get('result', '')}\n"
                    f"Date saved: {item.get('created_at', 'Just now')}"
                )
            )

        history_list.bind(
            "<<ListboxSelect>>",
            show_details
        )

        # HISTORY BUTTONS

        button_frame = tk.Frame(card, bg="white")
        button_frame.pack(fill="x", pady=15)

        ttk.Button(
            button_frame,
            text="Export CSV",
            command=self.export_history
        ).pack(side="left", padx=5)

        # CLEAR HISTORY WITH CONFIRMATION

        def clear_history():
            if not self.history:
                messagebox.showinfo(
                    "Calculation History",
                    "There is no history to clear."
                )
                return

            confirm = messagebox.askyesno(
                "Clear History",
                "Are you sure you want to permanently delete "
                "all saved calculations?"
            )

            if confirm:
                if self.delete_history():
                    self.show_history()

        ttk.Button(
            button_frame,
            text="Clear History",
            command=clear_history
        ).pack(side="left", padx=5)

        if not self.history:
            details.config(
                text="No calculations recorded yet."
            )

    # ==========================================
    # EXIT
    # ==========================================

    def exit_app(self):
        if messagebox.askyesno(
            "Exit",
            "Are you sure you want to close the application?"
        ):
            self.root.destroy()


# ==========================================
# RUN APPLICATION
# ==========================================

if __name__ == "__main__":
    window = tk.Tk()
    app = EngineeringToolkit(window)
    window.mainloop()
