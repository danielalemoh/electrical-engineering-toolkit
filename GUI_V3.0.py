"""Electrical Engineering Toolkit v3.0. Run: python gui_v3_0.py"""
import tkinter as tk
from tkinter import ttk, messagebox, filedialog
import math
import csv
import sqlite3
import os
import sys
import ast
import cmath


# ===== Calculations =====
def num(text):
    v = float(text)
    if not math.isfinite(v): raise ValueError("Numbers must be finite.")
    return v

def reduce_network(expr):
    """'+' is series, '||' is parallel. Returns (ohms, steps)."""
    steps = []
    def walk(n):
        if isinstance(n, ast.Constant) and type(n.value) in (int, float) and n.value > 0:
            return float(n.value)
        if isinstance(n, ast.BinOp) and isinstance(n.op, (ast.Add, ast.MatMult)):
            a, b = walk(n.left), walk(n.right)
            series = isinstance(n.op, ast.Add)
            r = a + b if series else a * b / (a + b)
            steps.append(f"{a:g} {'+' if series else '||'} {b:g} = {r:.6g} Ω")
            return r
        raise ValueError("Use positive resistances with +, || and brackets.")
    try: tree = ast.parse(expr.replace("||", "@").strip(), mode="eval")
    except SyntaxError: raise ValueError("Check the expression, e.g. 100 + (220 || 330)")
    return walk(tree.body), steps

def solve(a, b):
    n = len(b); m = [r[:] + [v] for r, v in zip(a, b)]
    for c in range(n):
        p = max(range(c, n), key=lambda r: abs(m[r][c]))
        if abs(m[p][c]) < 1e-12:
            raise ValueError("No unique solution: check for floating nodes, shorted sources or empty meshes.")
        m[c], m[p] = m[p], m[c]
        for r in range(n):
            if r != c:
                f = m[r][c] / m[c][c]
                m[r] = [x - f * y for x, y in zip(m[r], m[c])]
    return [m[i][n] / m[i][i] for i in range(n)]

def parse_netlist(text):
    parts = []
    for i, line in enumerate(text.splitlines(), 1):
        if not line.strip(): continue
        try:
            k, a, b, v = line.split()
            k, a, b, v = k.upper(), int(a), int(b), num(v)
            assert k in "RVI" and len(k) == 1 and a >= 0 and b >= 0 and a != b and (k != "R" or v > 0)
        except (ValueError, AssertionError):
            raise ValueError(f"Line {i} is not valid: {line}")
        parts.append((k, a, b, v))
    if not parts: raise ValueError("Enter at least one component.")
    return parts

def nodal(parts):
    """R a b ohms | V plus minus volts | I from to amps. Node 0 is ground."""
    nodes = sorted({x for p in parts for x in p[1:3]})
    if 0 not in nodes: raise ValueError("Connect something to node 0 (ground).")
    if len(nodes) > 30: raise ValueError("Use at most 30 nodes.")
    ix = {node: i for i, node in enumerate(nodes[1:])}
    sources = [p for p in parts if p[0] == "V"]
    size = len(ix) + len(sources)
    A = [[0.0] * size for _ in range(size)]; z = [0.0] * size; k = len(ix)
    for kind, a, b, v in parts:
        ends = [(ix[x], s) for x, s in ((a, 1), (b, -1)) if x]
        if kind == "R":
            for i, s in ends:
                for j, t in ends: A[i][j] += s * t / v
        elif kind == "I":
            for i, s in ends: z[i] -= s * v
        else:
            for i, s in ends: A[i][k] += s; A[k][i] += s
            z[k] = v; k += 1
    x = solve(A, z)
    return {0: 0.0, **{node: x[i] for node, i in ix.items()}}, x[len(ix):], A, z

def mesh(text):
    """R ohms meshA meshB (0 = outside) | V volts mesh (positive drives clockwise)."""
    rows = [l.split() for l in text.splitlines() if l.strip()]
    try:
        items = [(r[0].upper(), num(r[1]), [int(x) for x in r[2:]]) for r in rows]
        assert items and all((k == "R" and v > 0 and len(m) == 2 and m[0] != m[1]) or
                             (k == "V" and len(m) == 1 and m[0] > 0) for k, v, m in items)
        assert all(0 <= x <= 30 for _, _, m in items for x in m)
    except (ValueError, IndexError, AssertionError):
        raise ValueError("Use 'R ohms meshA meshB' or 'V volts mesh'.")
    n = max(x for _, _, m in items for x in m)
    A = [[0.0] * n for _ in range(n)]; z = [0.0] * n
    for k, v, m in items:
        if k == "V": z[m[0] - 1] += v; continue
        ends = [(x - 1, s) for x, s in zip(m, (1, -1)) if x]
        for i, s in ends:
            for j, t in ends: A[i][j] += s * t * v
    return solve(A, z), A, z

def ac(v, f, r, l, c, parallel=False):
    """RMS volts, Hz, ohms, henries, farads. 0 means the part is absent."""
    if v <= 0 or f <= 0 or min(r, l, c) < 0: raise ValueError("V and f must be positive; R, L, C cannot be negative.")
    if not (r or l or c): raise ValueError("Enter at least one of R, L or C.")
    w = 2 * math.pi * f
    xl, xc = w * l, 1 / (w * c) if c else 0.0
    branches = [z for z, on in ((complex(r), r), (1j * xl, l), (-1j * xc, c)) if on]
    if parallel:
        y = sum(1 / z for z in branches)
        if abs(y) < 1e-12: raise ValueError("Ideal parallel resonance: impedance is infinite.")
        Z = 1 / y
    else:
        Z = sum(branches)
    if abs(Z) < 1e-12: raise ValueError("Ideal series resonance: impedance is zero.")
    I = v / Z
    S = v * I.conjugate()
    phi = cmath.phase(Z)
    return dict(xl=xl, xc=xc, z=abs(Z), i=abs(I), phi=math.degrees(phi), pf=math.cos(phi),
                p=S.real, q=S.imag, s=abs(S), peak=v * math.sqrt(2), period=1 / f,
                nature="resistive" if abs(phi) < 1e-9 else "lagging" if phi > 0 else "leading")


# ===== Original v2.6 =====
class EngineeringToolkit:

    def __init__(self, root):
        self.root = root
        self.root.title("Electrical Engineering Toolkit v2.6")
        self.root.geometry("1150x750")
        self.root.minsize(950, 600)

        self.db_path = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "engineering_toolkit.db"
        )
        self.init_database()
        self.history = self.load_history()

        self.bg = "#F3F5F9"
        self.sidebar_color = "#17243A"
        self.accent = "#2563EB"
        self.text_color = "#1E293B"

        self.root.configure(bg=self.bg)
        self.create_sidebar()
        self.create_workspace()
        self.show_home()

    # ==================================================
    # DATABASE
    # ==================================================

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

        return [dict(row) for row in rows]

    def record_history(self, calculator, inputs, result):
        try:
            with sqlite3.connect(self.db_path) as connection:
                cursor = connection.execute("""
                    INSERT INTO calculations (calculator, inputs, result)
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
                    "DELETE FROM sqlite_sequence WHERE name = 'calculations'"
                )
            self.history.clear()
            return True
        except sqlite3.Error as error:
            messagebox.showerror(
                "Database Error",
                f"Could not clear history:\n{error}"
            )
            return False

    # ==================================================
    # CSV EXPORT
    # ==================================================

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
                file_path, "w", newline="", encoding="utf-8-sig"
            ) as file:
                writer = csv.writer(file)
                writer.writerow(["Calculator", "Inputs", "Result", "Date"])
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
            messagebox.showerror("Export Error", str(error))

    # ==================================================
    # LAYOUT / REUSABLE WIDGETS
    # ==================================================

    def create_sidebar(self):
        self.sidebar = tk.Frame(
            self.root, bg=self.sidebar_color, width=230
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

        navigation = [
            ("Dashboard", self.show_home),
            ("Ohm's Law", self.show_ohms),
            ("Electrical Power", self.show_power),
            ("Resistance", self.show_resistance),
            ("Energy Consumption", self.show_energy),
            ("Voltage Divider", self.show_voltage_divider),
            ("Kirchhoff's Laws", self.show_kirchhoff),
            ("Unit Converter", self.show_converter),
            ("Calculation History", self.show_history)
        ]
        for label, command in navigation:
            self.nav_button(label, command)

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
        self.page_content = self.workspace

    def start_scrollable_page(self):
        """Create a vertically scrollable area for calculator and history pages."""
        self.page_canvas = tk.Canvas(
            self.workspace,
            bg=self.bg,
            highlightthickness=0
        )
        self.page_canvas.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(
            self.workspace,
            orient="vertical",
            command=self.page_canvas.yview
        )
        scrollbar.pack(side="right", fill="y")
        self.page_canvas.configure(yscrollcommand=scrollbar.set)

        self.page_content = tk.Frame(self.page_canvas, bg=self.bg)
        self.page_window = self.page_canvas.create_window(
            (0, 0),
            window=self.page_content,
            anchor="nw"
        )

        def update_scroll_region(event=None):
            self.page_canvas.configure(
                scrollregion=self.page_canvas.bbox("all")
            )

        def update_content_width(event):
            self.page_canvas.itemconfigure(
                self.page_window,
                width=event.width
            )

        def scroll_with_mousewheel(event):
            self.page_canvas.yview_scroll(
                int(-event.delta / 120),
                "units"
            )

        self.page_content.bind("<Configure>", update_scroll_region)
        self.page_canvas.bind("<Configure>", update_content_width)
        self.page_canvas.bind(
            "<Enter>",
            lambda event: self.page_canvas.bind_all(
                "<MouseWheel>", scroll_with_mousewheel
            )
        )
        self.page_canvas.bind(
            "<Leave>",
            lambda event: self.page_canvas.unbind_all("<MouseWheel>")
        )

    def page_header(self, title, subtitle):
        tk.Label(
            self.page_content,
            text=title,
            font=("Arial", 23, "bold"),
            fg=self.text_color,
            bg=self.bg
        ).pack(anchor="w", padx=35, pady=(28, 5))

        tk.Label(
            self.page_content,
            text=subtitle,
            font=("Arial", 10),
            fg="#64748B",
            bg=self.bg
        ).pack(anchor="w", padx=35, pady=(0, 20))

    def calculator_card(self):
        card = tk.Frame(
            self.page_content,
            bg="white",
            highlightbackground="#E2E8F0",
            highlightthickness=1,
            padx=25,
            pady=22
        )
        card.pack(anchor="nw", padx=35, pady=10, fill="x")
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
        ).pack(anchor="w", pady=12)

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
            wraplength=650
        )
        result.pack(fill="x", pady=(8, 12))
        return result

    def add_explanation(self, parent):
        frame = tk.Frame(
            parent,
            bg="#F8FAFC",
            highlightbackground="#CBD5E1",
            highlightthickness=1,
            padx=14,
            pady=12
        )
        frame.pack(fill="x", pady=(5, 10))

        tk.Label(
            frame,
            text="HOW THE ANSWER WAS OBTAINED",
            font=("Arial", 9, "bold"),
            fg=self.accent,
            bg="#F8FAFC"
        ).pack(anchor="w", pady=(0, 7))

        explanation = tk.Label(
            frame,
            text="Your formula and step-by-step working will appear here "
                 "after you calculate.",
            font=("Arial", 10),
            fg=self.text_color,
            bg="#F8FAFC",
            justify="left",
            anchor="w",
            wraplength=650
        )
        explanation.pack(fill="x")
        return explanation

    def explain(self, widget, formula, substitution, working, meaning):
        widget.config(
            text=(
                f"Formula:\n{formula}\n\n"
                f"Substitution:\n{substitution}\n\n"
                f"Working:\n{working}\n\n"
                f"Meaning:\n{meaning}"
            )
        )

    def read_number(self, entry, field_name):
        value = entry.get().strip()
        if not value:
            raise ValueError(f"Please enter {field_name}.")
        try:
            number = float(value)
        except ValueError:
            raise ValueError(f"{field_name.capitalize()} must be a number.")
        if not math.isfinite(number):
            raise ValueError("Enter a valid finite number.")
        return number

    def reset_entries(self, entries, result, explanation):
        for entry in entries:
            entry.delete(0, tk.END)
        result.config(text="Result will appear here.")
        explanation.config(
            text="Your formula and step-by-step working will appear here "
                 "after you calculate."
        )

    def validate_result(self, value):
        if not math.isfinite(value):
            raise ValueError(
                "Calculation result is outside the valid numerical range."
            )

    # ==================================================
    # DASHBOARD
    # ==================================================

    def show_home(self):
        self.clear_workspace()

        container = tk.Frame(self.workspace, bg=self.bg)
        container.pack(fill="both", expand=True)

        canvas = tk.Canvas(container, bg=self.bg, highlightthickness=0)
        canvas.pack(side="left", fill="both", expand=True)

        scrollbar = ttk.Scrollbar(
            container, orient="vertical", command=canvas.yview
        )
        scrollbar.pack(side="right", fill="y")
        canvas.configure(yscrollcommand=scrollbar.set)

        main = tk.Frame(canvas, bg=self.bg)
        window_id = canvas.create_window((0, 0), window=main, anchor="nw")

        def update_scroll_region(event=None):
            canvas.configure(scrollregion=canvas.bbox("all"))

        def update_width(event):
            canvas.itemconfigure(window_id, width=event.width)

        def on_mousewheel(event):
            canvas.yview_scroll(int(-event.delta / 120), "units")

        main.bind("<Configure>", update_scroll_region)
        canvas.bind("<Configure>", update_width)
        canvas.bind("<Enter>", lambda event: canvas.bind_all(
            "<MouseWheel>", on_mousewheel
        ))
        canvas.bind("<Leave>", lambda event: canvas.unbind_all(
            "<MouseWheel>"
        ))

        header = tk.Frame(main, bg=self.bg)
        header.pack(fill="x", padx=30, pady=(22, 20))

        header_left = tk.Frame(header, bg=self.bg)
        header_left.pack(side="left", fill="x", expand=True)

        tk.Label(
            header_left, text="ENGINEERING WORKSPACE",
            font=("Arial", 9, "bold"), fg=self.accent, bg=self.bg
        ).pack(anchor="w")

        tk.Label(
            header_left, text="Electrical Engineering Toolkit",
            font=("Arial", 23, "bold"), fg=self.text_color, bg=self.bg
        ).pack(anchor="w", pady=(5, 3))

        tk.Label(
            header_left,
            text="Professional tools for electrical engineering calculations.",
            font=("Arial", 10), fg="#64748B", bg=self.bg
        ).pack(anchor="w")

        tk.Label(
            header, text="VERSION 2.5",
            font=("Arial", 9, "bold"), fg="white", bg="#1E3A5F",
            padx=14, pady=9
        ).pack(side="right", anchor="n")

        welcome = tk.Frame(main, bg="#1D3557", padx=24, pady=19)
        welcome.pack(fill="x", padx=30, pady=(0, 18))

        tk.Label(
            welcome, text="Welcome to your engineering workspace",
            font=("Arial", 16, "bold"), fg="white", bg="#1D3557"
        ).pack(anchor="w")

        tk.Label(
            welcome,
            text="Perform electrical calculations, review results and "
                 "learn how each answer is obtained.",
            font=("Arial", 10), fg="#DCE7F5", bg="#1D3557",
            wraplength=700, justify="left"
        ).pack(anchor="w", pady=(7, 0))

        stats = tk.Frame(main, bg=self.bg)
        stats.pack(fill="x", padx=30, pady=(0, 20))
        for index in range(3):
            stats.grid_columnconfigure(index, weight=1)

        stat_data = [
            ("AVAILABLE TOOLS", "6", "Electrical calculators"),
            ("TOTAL CALCULATIONS", str(len(self.history)), "Saved permanently"),
            ("RECENT ACTIVITY", str(min(len(self.history), 5)),
             "Latest calculations")
        ]

        for index, (heading, value, description) in enumerate(stat_data):
            panel = tk.Frame(
                stats, bg="white", highlightbackground="#DCE3EC",
                highlightthickness=1, padx=16, pady=13
            )
            panel.grid(row=0, column=index, sticky="nsew", padx=5)

            tk.Label(
                panel, text=heading, font=("Arial", 8, "bold"),
                fg="#64748B", bg="white"
            ).pack(anchor="w")
            tk.Label(
                panel, text=value, font=("Arial", 22, "bold"),
                fg=self.accent, bg="white"
            ).pack(anchor="w", pady=3)
            tk.Label(
                panel, text=description, font=("Arial", 9),
                fg="#64748B", bg="white"
            ).pack(anchor="w")

        tk.Label(
            main, text="ENGINEERING MODULES",
            font=("Arial", 11, "bold"), fg=self.text_color, bg=self.bg
        ).pack(anchor="w", padx=30, pady=(0, 10))

        modules = tk.Frame(main, bg=self.bg)
        modules.pack(fill="x", padx=25)
        for index in range(3):
            modules.grid_columnconfigure(index, weight=1)

        module_data = [
            ("01", "Ohm's Law",
             "Calculate voltage, current and resistance.", self.show_ohms),
            ("02", "Electrical Power",
             "Determine power using voltage and current.", self.show_power),
            ("03", "Resistance",
             "Calculate series and parallel resistance.", self.show_resistance),
            ("04", "Energy Consumption",
             "Determine electrical energy in kWh.", self.show_energy),
            ("05", "Voltage Divider",
             "Calculate output voltage in resistor circuits.",
             self.show_voltage_divider),
            ("06", "Unit Converter",
             "Convert common electrical units.", self.show_converter)
        ]

        for index, (number, name, description, command) in enumerate(module_data):
            module = tk.Frame(
                modules, bg="white", highlightbackground="#DCE3EC",
                highlightthickness=1, padx=13, pady=13
            )
            module.grid(
                row=index // 3, column=index % 3,
                sticky="nsew", padx=5, pady=5
            )

            tk.Label(
                module, text=number, font=("Arial", 9, "bold"),
                fg=self.accent, bg="#EAF1FC", padx=9, pady=5
            ).pack(anchor="w")
            tk.Label(
                module, text=name, font=("Arial", 11, "bold"),
                fg=self.text_color, bg="white"
            ).pack(anchor="w", pady=(10, 5))
            tk.Label(
                module, text=description, font=("Arial", 9),
                fg="#64748B", bg="white", wraplength=210,
                justify="left", height=2
            ).pack(anchor="w")
            tk.Button(
                module, text="OPEN MODULE  →", command=command,
                font=("Arial", 8, "bold"), fg=self.accent, bg="white",
                activebackground="#EAF1FC", activeforeground=self.accent,
                relief="flat", cursor="hand2"
            ).pack(anchor="w", pady=(10, 0))

        activity_header = tk.Frame(main, bg=self.bg)
        activity_header.pack(fill="x", padx=30, pady=(20, 8))

        tk.Label(
            activity_header, text="RECENT CALCULATIONS",
            font=("Arial", 11, "bold"), fg=self.text_color, bg=self.bg
        ).pack(side="left")
        tk.Button(
            activity_header, text="VIEW HISTORY",
            command=self.show_history, font=("Arial", 8, "bold"),
            fg=self.accent, bg=self.bg, relief="flat", cursor="hand2"
        ).pack(side="right")

        activity = tk.Frame(
            main, bg="white", highlightbackground="#DCE3EC",
            highlightthickness=1, padx=15, pady=10
        )
        activity.pack(fill="x", padx=30, pady=(0, 25))

        if self.history:
            for item in self.history[:3]:
                row = tk.Frame(activity, bg="white")
                row.pack(fill="x", pady=5)
                tk.Label(
                    row, text=item["calculator"], font=("Arial", 9, "bold"),
                    fg=self.text_color, bg="white"
                ).pack(side="left")
                tk.Label(
                    row, text=item["result"], font=("Arial", 9),
                    fg="#166534", bg="white"
                ).pack(side="right")
        else:
            tk.Label(
                activity,
                text="No calculations yet. Open a module to get started.",
                font=("Arial", 9), fg="#64748B", bg="white", pady=8
            ).pack(anchor="w")

    # ==================================================
    # OHM'S LAW
    # ==================================================

    def show_ohms(self):
        self.clear_workspace()
        self.start_scrollable_page()
        self.page_header(
            "Ohm's Law Calculator",
            "Calculate voltage, current or resistance using V = IR."
        )
        card = self.calculator_card()

        self.add_label(card, "What do you want to calculate?")
        choice = ttk.Combobox(
            card, values=["Voltage", "Current", "Resistance"],
            state="readonly", width=35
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
        explanation = self.add_explanation(card)

        def calculate():
            try:
                option = choice.get()

                if option == "Voltage":
                    i = self.read_number(current, "current")
                    r = self.read_number(resistance, "resistance")
                    answer, unit = i * r, "V"
                    inputs = f"Current = {i} A, Resistance = {r} Ω"
                    formula = "V = I × R"
                    substitution = f"V = {i} × {r}"
                    working = f"V = {answer:.4f} V"
                    meaning = "Voltage is the electrical potential difference."

                elif option == "Current":
                    v = self.read_number(voltage, "voltage")
                    r = self.read_number(resistance, "resistance")
                    if r == 0:
                        raise ValueError("Resistance cannot be zero.")
                    answer, unit = v / r, "A"
                    inputs = f"Voltage = {v} V, Resistance = {r} Ω"
                    formula = "I = V / R"
                    substitution = f"I = {v} / {r}"
                    working = f"I = {answer:.4f} A"
                    meaning = "Current is the rate of flow of electric charge."

                else:
                    v = self.read_number(voltage, "voltage")
                    i = self.read_number(current, "current")
                    if i == 0:
                        raise ValueError("Current cannot be zero.")
                    answer, unit = v / i, "Ω"
                    inputs = f"Voltage = {v} V, Current = {i} A"
                    formula = "R = V / I"
                    substitution = f"R = {v} / {i}"
                    working = f"R = {answer:.4f} Ω"
                    meaning = "Resistance is the opposition to current flow."

                self.validate_result(answer)
                message = f"{option} = {answer:.4f} {unit}"
                result.config(text=message)
                self.explain(
                    explanation, formula, substitution, working, meaning
                )
                self.record_history("Ohm's Law", inputs, message)

            except (ValueError, ZeroDivisionError, OverflowError) as error:
                self.error("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)
        self.add_button(
            card, "Reset",
            lambda: self.reset_entries(
                [voltage, current, resistance], result, explanation
            )
        )

    # ==================================================
    # ELECTRICAL POWER
    # ==================================================

    def show_power(self):
        self.clear_workspace()
        self.start_scrollable_page()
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
        explanation = self.add_explanation(card)

        def calculate():
            try:
                v = self.read_number(voltage, "voltage")
                i = self.read_number(current, "current")
                power = v * i
                self.validate_result(power)

                message = f"Power = {power:.4f} W"
                result.config(text=message)
                self.explain(
                    explanation,
                    "P = V × I",
                    f"P = {v} × {i}",
                    f"P = {power:.4f} W",
                    "Electrical power is the rate at which electrical energy "
                    "is transferred or converted."
                )
                self.record_history(
                    "Electrical Power",
                    f"Voltage = {v} V, Current = {i} A",
                    message
                )
            except (ValueError, OverflowError) as error:
                self.error("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)
        self.add_button(
            card, "Reset",
            lambda: self.reset_entries([voltage, current], result, explanation)
        )

    # ==================================================
    # RESISTANCE
    # ==================================================

    def show_resistance(self):
        self.clear_workspace()
        self.start_scrollable_page()
        self.page_header(
            "Resistance Calculator",
            "Calculate equivalent resistance in series or parallel."
        )
        card = self.calculator_card()

        self.add_label(card, "Connection Type")
        choice = ttk.Combobox(
            card, values=["Series", "Parallel"],
            state="readonly", width=35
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
        explanation = self.add_explanation(card)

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
                    formula = "RT = R1 + R2 + ... + Rn"
                    substitution = "RT = " + " + ".join(
                        f"{value:g}" for value in values
                    )
                    working = f"RT = {answer:.4f} Ω"
                    meaning = (
                        "In a series circuit, resistances add directly. "
                        "The same current flows through every resistor."
                    )
                else:
                    answer = 1 / sum(1 / value for value in values)
                    formula = "1/RT = 1/R1 + 1/R2 + ... + 1/Rn"
                    substitution = "1/RT = " + " + ".join(
                        f"(1/{value:g})" for value in values
                    )
                    working = (
                        f"1/RT = {sum(1 / value for value in values):.6g}\n"
                        f"RT = {answer:.4f} Ω"
                    )
                    meaning = (
                        "In a parallel circuit, the reciprocals of the "
                        "resistances add. Equivalent resistance is less "
                        "than the smallest branch resistance."
                    )

                self.validate_result(answer)
                message = f"Equivalent Resistance = {answer:.4f} Ω"
                result.config(text=message)
                self.explain(
                    explanation, formula, substitution, working, meaning
                )
                self.record_history(
                    "Resistance",
                    f"Connection = {choice.get()}, Resistors = {values}",
                    message
                )
            except (ValueError, ZeroDivisionError, OverflowError) as error:
                self.error("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)
        self.add_button(
            card, "Reset",
            lambda: self.reset_entries([r1, r2, r3], result, explanation)
        )

    # ==================================================
    # ENERGY CONSUMPTION
    # ==================================================

    def show_energy(self):
        self.clear_workspace()
        self.start_scrollable_page()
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
        explanation = self.add_explanation(card)

        def calculate():
            try:
                p = self.read_number(power, "power")
                t = self.read_number(time, "time")
                if p < 0 or t < 0:
                    raise ValueError("Power and time cannot be negative.")

                energy = (p * t) / 1000
                self.validate_result(energy)
                message = f"Energy Consumed = {energy:.4f} kWh"
                result.config(text=message)
                self.explain(
                    explanation,
                    "E (kWh) = P (W) × t (h) / 1000",
                    f"E = ({p} × {t}) / 1000",
                    f"E = {p * t:g} / 1000 = {energy:.4f} kWh",
                    "Electrical energy consumption is power multiplied "
                    "by the time for which the device operates. Dividing "
                    "watt-hours by 1000 converts Wh to kWh."
                )
                self.record_history(
                    "Energy Consumption",
                    f"Power = {p} W, Time = {t} hours",
                    message
                )
            except (ValueError, OverflowError) as error:
                self.error("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)
        self.add_button(
            card, "Reset",
            lambda: self.reset_entries([power, time], result, explanation)
        )

    # ==================================================
    # VOLTAGE DIVIDER
    # ==================================================

    def show_voltage_divider(self):
        self.clear_workspace()
        self.start_scrollable_page()
        self.page_header(
            "Voltage Divider",
            "Calculate output voltage across R2 in a series resistor circuit."
        )
        card = self.calculator_card()

        self.add_label(card, "Input Voltage (V)")
        voltage = self.add_input(card)
        self.add_label(card, "Resistor 1 (Ω)")
        r1 = self.add_input(card)
        self.add_label(card, "Resistor 2 (Ω)")
        r2 = self.add_input(card)

        result = self.add_result(card)
        explanation = self.add_explanation(card)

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
                self.validate_result(output)
                message = f"Output Voltage = {output:.4f} V"
                result.config(text=message)
                self.explain(
                    explanation,
                    "Vout = Vin × R2 / (R1 + R2)",
                    f"Vout = {v} × {b} / ({a} + {b})",
                    f"Vout = {v} × {b / (a + b):.6g}\n"
                    f"Vout = {output:.4f} V",
                    "The output voltage is taken across R2. In a series "
                    "voltage divider, the supply voltage is shared in "
                    "proportion to the resistor values."
                )
                self.record_history(
                    "Voltage Divider",
                    f"Vin = {v} V, R1 = {a} Ω, R2 = {b} Ω",
                    message
                )
            except (ValueError, OverflowError) as error:
                self.error("Input Error", str(error))

        self.add_button(card, "Calculate", calculate)
        self.add_button(
            card, "Reset",
            lambda: self.reset_entries(
                [voltage, r1, r2], result, explanation
            )
        )

    # ==================================================
    # UNIT CONVERTER
    # ==================================================

    def show_converter(self):
        self.clear_workspace()
        self.start_scrollable_page()
        self.page_header(
            "Unit Converter",
            "Convert common SI prefixes used in electrical engineering."
        )
        card = self.calculator_card()

        self.add_label(card, "Conversion Type")
        choice = ttk.Combobox(
            card,
            values=[
                "kilo to base", "base to kilo",
                "milli to base", "base to milli",
                "micro to base", "base to micro"
            ],
            state="readonly",
            width=35
        )
        choice.pack(anchor="w", ipady=5)
        choice.set("kilo to base")

        self.add_label(card, "Enter Value")
        value = self.add_input(card)

        result = self.add_result(card)
        explanation = self.add_explanation(card)

        conversion_data = {
            "kilo to base": (1000, "Multiply by 1000", "kilo = 10³"),
            "base to kilo": (0.001, "Divide by 1000", "kilo = 10³"),
            "milli to base": (0.001, "Divide by 1000", "milli = 10⁻³"),
            "base to milli": (1000, "Multiply by 1000", "milli = 10⁻³"),
            "micro to base": (0.000001, "Divide by 1,000,000",
                              "micro = 10⁻⁶"),
            "base to micro": (1000000, "Multiply by 1,000,000",
                              "micro = 10⁻⁶")
        }

        def calculate():
            try:
                number = self.read_number(value, "value")
                conversion = choice.get()
                factor, operation, prefix = conversion_data[conversion]
                answer = number * factor
                self.validate_result(answer)

                message = f"Converted Value = {answer:.6g}"
                result.config(text=message)
                self.explain(
                    explanation,
                    f"Converted value = Original value × {factor:g}",
                    f"Converted value = {number:g} × {factor:g}",
                    f"Converted value = {answer:.6g}\n"
                    f"Operation: {operation}.",
                    f"The SI prefix relationship is {prefix}. "
                    "The conversion factor changes the scale of the "
                    "quantity; the physical quantity itself is unchanged."
                )
                self.record_history(
                    "Unit Converter",
                    f"{number} ({conversion})",
                    message
                )
            except (ValueError, OverflowError) as error:
                self.error("Input Error", str(error))

        self.add_button(card, "Convert", calculate)
        self.add_button(
            card, "Reset",
            lambda: self.reset_entries([value], result, explanation)
        )

    # ==================================================
    # ==================================================
    # KIRCHHOFF'S LAWS
    # ==================================================

    def show_kirchhoff(self):
        self.clear_workspace()
        self.start_scrollable_page()
        self.page_header(
            "Kirchhoff's Laws Calculator",
            "Apply Kirchhoff's Current Law (KCL) and Voltage Law (KVL) "
            "to simple electrical circuits."
        )

        # ---------------- KCL CARD ----------------
        kcl_card = self.calculator_card()
        tk.Label(
            kcl_card, text="1. Kirchhoff's Current Law (KCL)",
            font=("Arial", 15, "bold"), fg=self.text_color, bg="white"
        ).pack(anchor="w")
        tk.Label(
            kcl_card,
            text="At a junction, total current entering equals total current leaving.",
            font=("Arial", 10), fg="#64748B", bg="white",
            wraplength=680, justify="left"
        ).pack(anchor="w", pady=(5, 10))

        tk.Label(
            kcl_card, text="Known currents entering the junction (A)",
            font=("Arial", 10, "bold"), fg=self.text_color, bg="white"
        ).pack(anchor="w", pady=(8, 4))
        in_frame = tk.Frame(kcl_card, bg="white")
        in_frame.pack(anchor="w", fill="x")
        incoming_1 = tk.Entry(in_frame, font=("Arial", 11), width=15)
        incoming_2 = tk.Entry(in_frame, font=("Arial", 11), width=15)
        for entry, label in (
            (incoming_1, "I₁ entering"),
            (incoming_2, "I₂ entering")
        ):
            cell = tk.Frame(in_frame, bg="white")
            cell.pack(side="left", padx=(0, 12))
            tk.Label(
                cell, text=label, font=("Arial", 9),
                fg="#64748B", bg="white"
            ).pack(anchor="w")
            entry.pack(in_=cell, anchor="w", ipady=6)
            entry.lift()  # keep the box above its cell, or it is hidden

        tk.Label(
            kcl_card, text="Known currents leaving the junction (A)",
            font=("Arial", 10, "bold"), fg=self.text_color, bg="white"
        ).pack(anchor="w", pady=(12, 4))
        out_frame = tk.Frame(kcl_card, bg="white")
        out_frame.pack(anchor="w", fill="x")
        outgoing_1 = tk.Entry(out_frame, font=("Arial", 11), width=15)
        outgoing_2 = tk.Entry(out_frame, font=("Arial", 11), width=15)
        for entry, label in (
            (outgoing_1, "I₃ leaving"),
            (outgoing_2, "I₄ leaving")
        ):
            cell = tk.Frame(out_frame, bg="white")
            cell.pack(side="left", padx=(0, 12))
            tk.Label(
                cell, text=label, font=("Arial", 9),
                fg="#64748B", bg="white"
            ).pack(anchor="w")
            entry.pack(in_=cell, anchor="w", ipady=6)
            entry.lift()  # keep the box above its cell, or it is hidden

        self.add_label(kcl_card, "Direction of the unknown current")
        unknown_direction = ttk.Combobox(
            kcl_card,
            values=["Leaving the junction", "Entering the junction"],
            state="readonly", width=32
        )
        unknown_direction.pack(anchor="w", ipady=5)
        unknown_direction.set("Leaving the junction")

        kcl_result = self.add_result(kcl_card)
        kcl_explanation = self.add_explanation(kcl_card)

        def calculate_kcl():
            try:
                i1 = self.read_number(incoming_1, "first entering current")
                i2 = self.read_number(incoming_2, "second entering current")
                i3 = self.read_number(outgoing_1, "first leaving current")
                i4 = self.read_number(outgoing_2, "second leaving current")

                total_in = i1 + i2
                total_out = i3 + i4
                direction = unknown_direction.get()

                if direction == "Leaving the junction":
                    unknown = total_in - total_out
                    formula = "ΣI_entering = ΣI_leaving"
                    substitution = (
                        f"{i1} + {i2} = {i3} + {i4} + I_unknown"
                    )
                    working = (
                        f"I_unknown = ({i1} + {i2}) - ({i3} + {i4})\n"
                        f"I_unknown = {unknown:.4f} A"
                    )
                else:
                    unknown = total_out - total_in
                    formula = "ΣI_entering = ΣI_leaving"
                    substitution = (
                        f"{i1} + {i2} + I_unknown = {i3} + {i4}"
                    )
                    working = (
                        f"I_unknown = ({i3} + {i4}) - ({i1} + {i2})\n"
                        f"I_unknown = {unknown:.4f} A"
                    )

                self.validate_result(unknown)
                if unknown < 0:
                    magnitude = abs(unknown)
                    message = (
                        f"Calculated current = {unknown:.4f} A. "
                        f"The negative sign means the actual direction is "
                        f"opposite to the selected direction "
                        f"(magnitude {magnitude:.4f} A)."
                    )
                    meaning = (
                        "A negative result does not mean the current is "
                        "physically negative; it means the assumed direction "
                        "was opposite to the actual direction."
                    )
                else:
                    message = f"Unknown current = {unknown:.4f} A"
                    meaning = (
                        "The unknown branch current is the amount required "
                        "to make total current entering equal total current leaving."
                    )

                kcl_result.config(text=message)
                self.explain(
                    kcl_explanation, formula, substitution, working, meaning
                )
                inputs = (
                    f"Entering: {i1} A, {i2} A; Leaving: {i3} A, {i4} A; "
                    f"Unknown direction: {direction}"
                )
                self.record_history("Kirchhoff's Current Law", inputs, message)

            except (ValueError, OverflowError) as error:
                self.error("KCL Input Error", str(error))

        self.add_button(kcl_card, "Calculate KCL", calculate_kcl)
        self.add_button(
            kcl_card, "Reset KCL",
            lambda: self.reset_entries(
                [incoming_1, incoming_2, outgoing_1, outgoing_2],
                kcl_result, kcl_explanation
            )
        )

        # ---------------- KVL CARD ----------------
        kvl_card = self.calculator_card()
        tk.Label(
            kvl_card, text="2. Kirchhoff's Voltage Law (KVL)",
            font=("Arial", 15, "bold"), fg=self.text_color, bg="white"
        ).pack(anchor="w")
        tk.Label(
            kvl_card,
            text="Around a closed loop, the algebraic sum of voltage rises "
                 "and drops is zero. This calculator finds one unknown voltage drop.",
            font=("Arial", 10), fg="#64748B", bg="white",
            wraplength=680, justify="left"
        ).pack(anchor="w", pady=(5, 10))

        self.add_label(kvl_card, "Supply voltage (V)")
        supply_voltage = self.add_input(kvl_card)
        self.add_label(kvl_card, "Known voltage drop V₁ (V)")
        drop_1 = self.add_input(kvl_card)
        self.add_label(kvl_card, "Known voltage drop V₂ (V)")
        drop_2 = self.add_input(kvl_card)

        kvl_result = self.add_result(kvl_card)
        kvl_explanation = self.add_explanation(kvl_card)

        def calculate_kvl():
            try:
                vs = self.read_number(supply_voltage, "supply voltage")
                v1 = self.read_number(drop_1, "first voltage drop")
                v2 = self.read_number(drop_2, "second voltage drop")
                unknown_drop = vs - v1 - v2
                self.validate_result(unknown_drop)

                formula = "V_s - V₁ - V₂ - V₃ = 0"
                substitution = f"{vs} - {v1} - {v2} - V₃ = 0"
                working = (
                    f"V₃ = V_s - V₁ - V₂\n"
                    f"V₃ = {vs} - {v1} - {v2}\n"
                    f"V₃ = {unknown_drop:.4f} V"
                )

                if unknown_drop < 0:
                    message = (
                        f"V₃ = {unknown_drop:.4f} V. "
                        "The negative result indicates the assumed voltage-drop "
                        "polarity or supplied values should be checked."
                    )
                    meaning = (
                        "With the assumed direction of voltage drops, the "
                        "calculated value is negative. Recheck the polarity "
                        "and circuit values."
                    )
                else:
                    message = f"Unknown voltage drop V₃ = {unknown_drop:.4f} V"
                    meaning = (
                        "The unknown voltage drop is the remaining supply "
                        "voltage after subtracting the known drops."
                    )

                kvl_result.config(text=message)
                self.explain(
                    kvl_explanation, formula, substitution, working, meaning
                )
                inputs = (
                    f"Supply = {vs} V, V1 = {v1} V, V2 = {v2} V"
                )
                self.record_history("Kirchhoff's Voltage Law", inputs, message)

            except (ValueError, OverflowError) as error:
                self.error("KVL Input Error", str(error))

        self.add_button(kvl_card, "Calculate KVL", calculate_kvl)
        self.add_button(
            kvl_card, "Reset KVL",
            lambda: self.reset_entries(
                [supply_voltage, drop_1, drop_2],
                kvl_result, kvl_explanation
            )
        )

    # CALCULATION HISTORY
    # ==================================================

    def show_history(self):
        self.clear_workspace()
        self.start_scrollable_page()
        self.page_header(
            "Calculation History",
            "Review calculations saved permanently on this device."
        )
        card = self.calculator_card()

        history_list = tk.Listbox(
            card, width=75, height=15, font=("Arial", 10),
            relief="solid", bd=1
        )
        history_list.pack(fill="x", pady=10)

        details = tk.Label(
            card,
            text="Select a calculation to view its details.",
            font=("Arial", 10), bg="white", fg=self.text_color,
            justify="left", anchor="w", wraplength=650
        )
        details.pack(fill="x", pady=10)

        for index, item in enumerate(self.history):
            history_list.insert(
                tk.END,
                f"{index + 1}. {item['calculator']} - {item['result']}"
            )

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

        history_list.bind("<<ListboxSelect>>", show_details)

        button_frame = tk.Frame(card, bg="white")
        button_frame.pack(fill="x", pady=15)

        ttk.Button(
            button_frame, text="Export CSV",
            command=self.export_history
        ).pack(side="left", padx=5)

        def clear_history():
            if not self.history:
                messagebox.showinfo(
                    "Calculation History", "There is no history to clear."
                )
                return

            confirm = messagebox.askyesno(
                "Clear History",
                "Are you sure you want to permanently delete "
                "all saved calculations?"
            )
            if confirm and self.delete_history():
                self.show_history()

        ttk.Button(
            button_frame, text="Clear History",
            command=clear_history
        ).pack(side="left", padx=5)

        if not self.history:
            details.config(text="No calculations recorded yet.")

    # ==================================================
    # EXIT
    # ==================================================

    def exit_app(self):
        if messagebox.askyesno(
            "Exit", "Are you sure you want to close the application?"
        ):
            self.root.destroy()


# ===== v2.7 to v3.0 =====
NAVY, HOVER, ACCENT = "#0F1E33", "#1D3352", "#0F766E"
FONT = "Segoe UI"
REFERENCE = """Component|Resistor|Opposes current; V = IR. Check resistance, tolerance, power rating.
Component|Capacitor|Stores charge; blocks steady DC. Check capacitance, voltage rating, polarity.
Component|Inductor|Stores energy in a magnetic field. Check inductance, saturation current.
Component|Diode|Conducts mainly one way; silicon forward drop about 0.6-0.7 V.
Component|LED|Needs a series resistor: R = (Vs - Vf) / I.
Component|BJT transistor|Current-controlled switch or amplifier: Ic ≈ β Ib (active region).
Component|MOSFET|Voltage-controlled switch; check Vds, Rds(on), gate threshold.
Component|Fuse|Opens on sustained overcurrent; check current and voltage rating.
Constant|Elementary charge|1.602176634e-19 C
Constant|Vacuum permittivity|8.8541878188e-12 F/m
Constant|Vacuum permeability|1.25663706127e-6 H/m
Constant|Boltzmann constant|1.380649e-23 J/K
Constant|Speed of light|299792458 m/s
Constant|Copper resistivity (20 °C)|about 1.68e-8 Ω·m
Formula|Ohm's law|V = I R
Formula|DC power|P = V I = I² R = V² / R
Formula|Resistance of a wire|R = ρ L / A
Formula|Reactance|XL = 2πfL, XC = 1 / (2πfC)
Formula|Resonant frequency|f = 1 / (2π √(LC))
Formula|RC time constant|τ = R C
Formula|AC power|P = VI cos φ, Q = VI sin φ, S = VI"""
UNITS = {"hp (mechanical) → W": lambda x: x * 745.699872, "W → hp": lambda x: x / 745.699872,
         "kWh → MJ": lambda x: x * 3.6, "Hz → rad/s": lambda x: x * 6.283185307179586,
         "°C → K": lambda x: x + 273.15, "Ah → C": lambda x: x * 3600,
         "RMS → peak (sine)": lambda x: x * 2**0.5, "inch → mm": lambda x: x * 25.4,
         **{f"{p} → base unit": (lambda e: lambda x: x * 10.0**e)(e) for p, e in
            (("pico", -12), ("nano", -9), ("micro", -6), ("milli", -3), ("kilo", 3), ("mega", 6))}}

# light colour -> dark colour, for each widget option
DARK = {
    "bg": {"#f3f5f9": "#0A1220", "white": "#111C2E", "#f8fafc": "#0D1727", "#f0fdf4": "#0E2E24",
           "#f1f5f9": "#1A2942", "#e6f4f1": "#123B39"},
    "fg": {"#1e293b": "#E6EDF7", "#64748b": "#94A8C4", "#166534": "#86EFAC", "#0f766e": "#5EEAD4",
           "black": "#E6EDF7", "#000000": "#E6EDF7", "systembuttontext": "#E6EDF7", "systemwindowtext": "#E6EDF7"},
    "highlightbackground": {"#e2e8f0": "#24344F", "#cbd5e1": "#334766"},
    "activebackground": {"white": "#111C2E", "#e6f4f1": "#123B39"},
}

class Toolkit(EngineeringToolkit):
    dark = False
    current_name = "Dashboard"
    err_label = None
    marked = None

    def clear_workspace(self):
        super().clear_workspace()
        self.err_label = self.marked = None
        self.calc_buttons = set()
        self.root.after_idle(self.polish)

    def add_button(self, parent, text, command):
        first = not text.startswith("Reset")
        error = tk.Label(parent, bg="white", fg="#DC2626", font=(FONT, 10), wraplength=650, justify="left")
        def run():
            self.clear_marks()
            self.err_label = error
            error.pack_forget()
            command()
        button = tk.Button(parent, text=text, command=run, font=(FONT, 10, "bold"), relief="flat", bd=0,
                           fg="white", bg=ACCENT if first else "#64748B", activeforeground="white",
                           activebackground="#115E59" if first else "#475569", padx=22, pady=8, cursor="hand2")
        button.pack(anchor="w", pady=(10, 2))
        button.error_label = error
        if first: self.calc_buttons.add(button)

    def clear_marks(self):
        if self.marked:
            entry, note = self.marked
            if entry.winfo_exists():
                self.paint(entry, highlightbackground="#CBD5E1")
                note.destroy()
            self.marked = None

    def read_number(self, entry, field_name):
        try:
            return super().read_number(entry, field_name)
        except ValueError as problem:
            note = tk.Label(entry.master, text=str(problem), font=(FONT, 9))
            self.paint(note, bg="white", fg="#DC2626")
            note.pack(after=entry, anchor="w")
            self.paint(entry, highlightbackground="#DC2626")
            entry.focus_set()
            self.marked = (entry, note)
            raise

    def error(self, title, message):
        if self.marked: return  # already shown under the input
        if self.err_label and self.err_label.winfo_exists():
            self.err_label.config(text=message)
            self.err_label.pack(anchor="w")
        else:
            messagebox.showerror(title, message)

    def add_result(self, parent):
        result = super().add_result(parent)
        def copy():
            text = result.cget("text")
            if text in ("Result will appear here.", "Select an entry."): return
            self.root.clipboard_clear()
            self.root.clipboard_append(text)
            button.config(text="Copied")
            button.after(1200, lambda: button.winfo_exists() and button.config(text="Copy result"))
        button = tk.Button(parent, text="Copy result", command=copy, relief="flat", bd=0, cursor="hand2",
                           font=(FONT, 9, "underline"), fg=ACCENT, bg="white", activebackground="white")
        button.pack(anchor="e")
        return result

    def paint(self, widget, **light):
        """Remember a widget's light-mode colours and show the ones for the active theme."""
        widget.light = {**getattr(widget, "light", {}), **light}
        widget.config(**{o: DARK[o].get(v.lower(), v) if self.dark else v for o, v in widget.light.items()})

    def theme(self):
        style = ttk.Style()
        style.theme_use("clam")
        card, ink, back, line = ("#111C2E", "#E6EDF7", "#0A1220", "#24344F") if self.dark else ("white", "#1E293B", "#F3F5F9", "#CBD5E1")
        style.configure("TNotebook", background=back, borderwidth=0)
        style.configure("TNotebook.Tab", padding=(18, 8), font=(FONT, 10), background=card, foreground=ink)
        style.map("TNotebook.Tab", background=[("selected", ACCENT)], foreground=[("selected", "white")])
        style.configure("Treeview", background=card, fieldbackground=card, foreground=ink, rowheight=26)
        style.configure("Treeview.Heading", background=back, foreground=ink)
        style.configure("TCombobox", fieldbackground=card, background=card, foreground=ink, arrowcolor=ink, padding=5)
        style.map("TCombobox", fieldbackground=[("readonly", card)], foreground=[("readonly", ink)])
        style.configure("TButton", padding=(14, 6), background=card, foreground=ink)
        style.configure("Vertical.TScrollbar", background=line, troughcolor=back, arrowcolor=ink, borderwidth=0)
        stack = [self.root]
        while stack:
            w = stack.pop()
            stack.extend(reversed(w.winfo_children()))
            if isinstance(w, ttk.Widget) or w is self.root: continue
            keys = w.keys()
            if not hasattr(w, "light"):
                if isinstance(w, (tk.Entry, tk.Text, tk.Listbox)):
                    w.config(bg="white", fg="#1E293B", relief="flat", highlightthickness=1,
                             highlightcolor=ACCENT, highlightbackground="#CBD5E1")
                w.light = {o: str(w.cget(o)) for o in DARK if o in keys}
            self.paint(w)
            if "insertbackground" in keys: w.config(insertbackground=ink)
            if "font" in keys and "Arial" in str(w.cget("font")):
                w.config(font=str(w.cget("font")).replace("Arial", "{Segoe UI}"))
        self.root.config(bg=back)

    def polish(self):
        """Apply the theme to a freshly built page and wire up the Enter key."""
        self.theme()
        pending, first, stack = [], None, [self.workspace]
        while stack:
            w = stack.pop()
            stack.extend(reversed(w.winfo_children()))
            if isinstance(w, (tk.Entry, ttk.Combobox)):
                pending.append(w)
                if first is None and type(w) is tk.Entry: first = w
            if w in self.calc_buttons:
                for entry in pending:
                    entry.bind("<Return>", lambda e, b=w: b.invoke())
                pending = []
        if first: first.focus_set()

    def toggle_dark(self):
        """Recolour in place, so typed values and results stay on screen."""
        self.dark = not self.dark
        self.theme_button.config(text="☀  Light mode" if self.dark else "☾  Dark mode")
        self.theme()

    def __init__(self, root):
        root.report_callback_exception = lambda t, e, tb: messagebox.showerror("Unexpected error", str(e))
        super().__init__(root)
        root.title("Electrical Engineering Toolkit v3.0")
        root.geometry("1180x780")

    def init_database(self):
        if getattr(sys, "frozen", False):  # keep history beside the .exe
            self.db_path = os.path.join(os.path.dirname(sys.executable), "engineering_toolkit.db")
        super().init_database()

    def create_sidebar(self):
        self.accent = ACCENT
        bar = tk.Frame(self.root, bg="white", highlightthickness=1, highlightbackground="#E2E8F0", padx=20, pady=10)
        bar.pack(side="top", fill="x")
        tk.Label(bar, text="⚡ ElectroToolkit", font=(FONT, 15, "bold"), bg="white", fg="#1E293B").pack(side="left")
        tk.Label(bar, text="v3.0", font=(FONT, 9), bg="white", fg="#64748B").pack(side="left", padx=8)
        self.theme_button = tk.Button(bar, text="☾  Dark mode", command=self.toggle_dark, font=(FONT, 10, "bold"), relief="flat",
                                      bd=0, padx=16, pady=5, cursor="hand2", bg="#F1F5F9", fg="#1E293B", activebackground="#E6F4F1")
        self.theme_button.pack(side="right")
        side = self.sidebar = tk.Frame(self.root, bg="white", width=220, highlightthickness=1, highlightbackground="#E2E8F0")
        side.pack(side="left", fill="y"); side.pack_propagate(False)
        self.pages = [
            ("Dashboard", self.show_home, ""),
            ("Ohm's Law", self.show_ohms, "Voltage, current, resistance"),
            ("Electrical Power", self.show_power, "Power in a DC load"),
            ("Resistance", self.show_resistance, "Resistor calculations"),
            ("Energy Consumption", self.show_energy, "Energy use"),
            ("Voltage Divider", self.show_voltage_divider, "Divider output"),
            ("Kirchhoff's Laws", self.show_kirchhoff, "KCL and KVL"),
            ("DC Circuit Analysis", self.show_dc, "Reduction, nodal, mesh, diagrams"),
            ("AC Circuit Analysis", self.show_ac, "Impedance, phase, power factor"),
            ("Unit Converter", self.show_converter, "Basic conversions"),
            ("Engineering Units", self.show_units, "Prefixes and more units"),
            ("Reference", self.show_reference, "Components, constants, formulas"),
            ("Calculation History", self.show_history, "Saved results and CSV export")]
        groups = {1: "Calculators", 7: "Circuit analysis", 9: "Tools"}
        self.nav = {}
        for i, (name, command, _) in enumerate(self.pages):
            if i in groups:
                tk.Label(side, text=groups[i], font=(FONT, 9), bg="white", fg="#64748B").pack(anchor="w", padx=18, pady=(8, 1))
            b = tk.Button(side, text=name, anchor="w", padx=12, pady=2, relief="flat", bd=0, font=(FONT, 10), bg="white",
                          fg="#1E293B", activebackground="#E6F4F1", cursor="hand2", command=lambda n=name, c=command: self.go(n, c))
            b.pack(fill="x", padx=8, pady=(6 if i == 0 else 0, 0)); self.nav[name] = b
            b.bind("<Enter>", lambda e, n=name: n != self.current_name and self.paint(e.widget, bg="#F1F5F9"))
            b.bind("<Leave>", lambda e, n=name: n != self.current_name and self.paint(e.widget, bg="white"))
        self.nav["Dashboard"].config(bg="#E6F4F1", fg="#0F766E")
        tk.Button(side, text="Exit", command=self.exit_app, font=(FONT, 10), bg="white", fg="#DC2626",
                  relief="flat", bd=0, cursor="hand2").pack(side="bottom", pady=6)

    def go(self, name, command):
        self.current_name = name
        for n, b in self.nav.items():
            self.paint(b, bg="#E6F4F1" if n == name else "white", fg="#0F766E" if n == name else "#1E293B")
        command()

    def page(self, title, subtitle):
        self.clear_workspace(); self.start_scrollable_page(); self.page_header(title, subtitle)

    def show_home(self):
        self.page("Dashboard", f"{len(self.history)} calculations saved on this computer.")
        grid = tk.Frame(self.page_content, bg=self.bg); grid.pack(fill="x", padx=29)
        for i, (name, command, about) in enumerate(self.pages[1:]):
            tile = tk.Frame(grid, bg="white", highlightthickness=1, highlightbackground="#E2E8F0")
            tile.grid(row=i // 3, column=i % 3, sticky="nsew", padx=6, pady=6)
            for text, font, color in ((name, (FONT, 11, "bold"), "#1E293B"), (about, (FONT, 9), "#64748B")):
                label = tk.Label(tile, text=text, font=font, bg="white", fg=color, anchor="w", cursor="hand2")
                label.pack(fill="x", padx=14, pady=(10 if color == "#1E293B" else 0, 0 if color == "#1E293B" else 12))
                label.bind("<Button-1>", lambda e, n=name, c=command: self.go(n, c))
            tile.bind("<Button-1>", lambda e, n=name, c=command: self.go(n, c))
        for i in range(3): grid.columnconfigure(i, weight=1, uniform="c")
        card = self.section("Recent calculations", "Your five latest results.")
        for item in self.history[:5]:
            summary = " ".join(item["result"].split())
            tk.Label(card, text=f"{item['calculator']}:  {summary[:80]}", bg="white", fg="#1E293B",
                     font=(FONT, 10), anchor="w").pack(fill="x", pady=3)
        if not self.history:
            tk.Label(card, text="Nothing yet. Pick a tool to start.", bg="white", fg="#1E293B").pack(anchor="w")

    def section(self, title, help_text):
        card = self.calculator_card()
        tk.Label(card, text=title, font=(FONT, 14, "bold"), bg="white", fg=self.text_color).pack(anchor="w")
        tk.Label(card, text=help_text, bg="white", fg="#64748B", justify="left", wraplength=680).pack(anchor="w", pady=4)
        return card

    def textbox(self, card, sample):
        box = tk.Text(card, height=6, width=45, font=("Consolas", 11), relief="solid", bd=1)
        box.insert("1.0", sample); box.pack(anchor="w", pady=6)
        return box

    def runner(self, card, label, name, work):
        out = self.add_result(card)
        def run():
            try: inputs, result = work()
            except (ValueError, OverflowError, ZeroDivisionError, RecursionError) as e:
                return self.error("Check your input", str(e))
            out.config(text=result); self.record_history(name, inputs, result)
        self.add_button(card, label, run)

    def show_dc(self):
        self.page("DC Circuit Analysis", "Network reduction, nodal and mesh analysis.")
        book = ttk.Notebook(self.page_content); book.pack(fill="x", padx=35)
        def tab(name):
            frame = tk.Frame(book, bg=self.bg); book.add(frame, text=name); self.page_content = frame
        tab("Reduction")
        c = self.section("Network reduction", "+ means series, || means parallel. Use brackets to group. Values in ohms.")
        expr = self.add_input(c); expr.insert(0, "100 + (220 || 330) + 47")
        def reduce():
            total, steps = reduce_network(expr.get())
            return expr.get(), "\n".join(steps + [f"Equivalent resistance = {total:.6g} Ω"])
        self.runner(c, "Reduce network", "Network Reduction", reduce)

        tab("Nodal and diagram")
        c = self.section("Nodal analysis and circuit diagram", "One part per line. Node 0 is ground.\nR node node ohms  |  V plus minus volts  |  I from to amps")
        net = self.textbox(c, "V 1 0 12\nR 1 2 1000\nR 2 0 2000\nR 2 0 2000")
        canvas = tk.Canvas(c, bg="#FBFCFE", height=60, highlightthickness=1, highlightbackground="#CBD5E1")
        def analyse():
            parts = parse_netlist(net.get("1.0", "end"))
            volts, currents, A, z = nodal(parts)
            self.draw(canvas, parts)
            lines = ["Equations (matrix row = value):"] + [f"[{'  '.join(f'{x:.4g}' for x in r)}] = {v:.4g}" for r, v in zip(A, z)]
            lines += [f"Node {n}: {v:.4f} V" for n, v in volts.items()]
            lines += [f"R {a}-{b}: {(volts[a] - volts[b]) / v:.6f} A ({a}→{b})" for k, a, b, v in parts if k == "R"]
            sources = [p for p in parts if p[0] == "V"]
            lines += [f"Source {p[3]:g} V: delivers {-i:.6f} A" for p, i in zip(sources, currents)]
            return net.get("1.0", "end").strip().replace("\n", "; "), "\n".join(lines)
        self.runner(c, "Solve and draw", "Nodal Analysis", analyse)
        canvas.pack(fill="x")

        tab("Mesh")
        c = self.section("Mesh analysis", "Clockwise mesh currents, planar circuits.\nR ohms meshA meshB (0 = outer edge)  |  V volts mesh (positive if it drives clockwise)")
        box = self.textbox(c, "V 10 1\nR 2 1 0\nR 4 1 2\nR 6 2 0")
        def meshes():
            x, A, z = mesh(box.get("1.0", "end"))
            lines = [" + ".join(f"({a:g})I{j+1}" for j, a in enumerate(r)) + f" = {v:g}" for r, v in zip(A, z)]
            lines += [f"I{i+1} = {v:.6f} A" for i, v in enumerate(x)]
            return box.get("1.0", "end").strip().replace("\n", "; "), "\n".join(lines)
        self.runner(c, "Solve meshes", "Mesh Analysis", meshes)

    def draw(self, cv, parts):
        """Nodes are vertical rails; each component bridges two rails on its own row."""
        cv.delete("all")
        nodes = sorted({x for p in parts for x in p[1:3]})
        pos = {n: 50 + i * min(120, 600 // max(1, len(nodes) - 1)) for i, n in enumerate(nodes)}
        bottom = 40 + 48 * len(parts)
        cv.config(height=bottom + 10)
        for n, x in pos.items():
            cv.create_line(x, 30, x, bottom, fill=NAVY, width=2)
            cv.create_text(x, 16, text="GND" if n == 0 else f"Node {n}", font=(FONT, 9, "bold"))
        for i, (k, a, b, v) in enumerate(parts):
            y, x1, x2 = 58 + 48 * i, pos[a], pos[b]
            mid, d = (x1 + x2) / 2, 1 if x2 > x1 else -1
            cv.create_line(x1, y, x2, y, fill=NAVY, width=2)
            for x in (x1, x2): cv.create_oval(x - 3, y - 3, x + 3, y + 3, fill=NAVY)
            if k == "R": cv.create_rectangle(mid - 20, y - 8, mid + 20, y + 8, fill="white", outline=ACCENT, width=2)
            else: cv.create_oval(mid - 13, y - 13, mid + 13, y + 13, fill="white", outline=ACCENT, width=2)
            if k == "V":
                cv.create_text(mid - 6 * d, y, text="+"); cv.create_text(mid + 6 * d, y, text="−")
            if k == "I": cv.create_line(mid - 9 * d, y, mid + 9 * d, y, arrow="last")
            cv.create_text(mid, y - 20, text=f"{v:g} {dict(R='Ω', V='V', I='A')[k]}", font=(FONT, 9))

    def show_ac(self):
        self.page("AC Circuit Analysis", "RLC circuit on a sine-wave source.")
        c = self.section("Impedance and power", "Use 0 for any of R, L or C that is not in the circuit.")
        fields = []
        for label, default in (("Voltage (V RMS)", "230"), ("Frequency (Hz)", "50"), ("Resistance (Ω)", "100"),
                               ("Inductance (H)", "0.5"), ("Capacitance (µF)", "20")):
            self.add_label(c, label); e = self.add_input(c); e.insert(0, default); fields.append(e)
        kind = ttk.Combobox(c, values=("Series", "Parallel"), state="readonly"); kind.set("Series"); kind.pack(anchor="w", pady=8)
        def work():
            v, f, r, l, uf = [self.read_number(e, "every value") for e in fields]
            a = ac(v, f, r, l, uf * 1e-6, kind.get() == "Parallel")
            text = (f"XL = {a['xl']:.3f} Ω    XC = {a['xc']:.3f} Ω\n|Z| = {a['z']:.3f} Ω    I = {a['i']:.4f} A RMS\n"
                    f"Phase of Z = {a['phi']:.2f}°    Power factor = {a['pf']:.4f} ({a['nature']})\n"
                    f"P = {a['p']:.3f} W    Q = {a['q']:.3f} var    S = {a['s']:.3f} VA\n"
                    f"Peak voltage = {a['peak']:.2f} V    Period = {a['period']:.6g} s")
            return f"{kind.get()}: {v:g} V, {f:g} Hz, R={r:g}, L={l:g} H, C={uf:g} µF", text
        self.runner(c, "Analyse circuit", "AC Analysis", work)

    def show_units(self):
        self.page("Engineering Units", "Extra conversions and SI prefixes.")
        c = self.section("Convert", "Choose a conversion and enter a value.")
        kind = ttk.Combobox(c, values=list(UNITS), state="readonly", width=35); kind.set(next(iter(UNITS))); kind.pack(anchor="w", pady=8)
        value = self.add_input(c)
        def work():
            x = self.read_number(value, "a value"); y = UNITS[kind.get()](x); self.validate_result(y)
            return f"{x:g} ({kind.get()})", f"{y:.10g}"
        self.runner(c, "Convert", "Engineering Units", work)

    def show_reference(self):
        self.page("Engineering Reference", "Type to search components, constants and formulas.")
        c = self.calculator_card()
        query = self.add_input(c)
        tree = ttk.Treeview(c, columns=("t", "n"), show="headings", height=14)
        for col, title, width in (("t", "Type", 100), ("n", "Name", 250)):
            tree.heading(col, text=title); tree.column(col, width=width)
        tree.pack(fill="x", pady=10)
        detail = self.add_result(c); detail.config(text="Select an entry.")
        rows = [r.split("|") for r in REFERENCE.splitlines()]
        def fill(_=None):
            tree.delete(*tree.get_children())
            for i, r in enumerate(rows):
                if query.get().lower() in " ".join(r).lower(): tree.insert("", "end", iid=str(i), values=r[:2])
        tree.bind("<<TreeviewSelect>>", lambda e: tree.selection() and detail.config(text=rows[int(tree.selection()[0])][2]))
        query.bind("<KeyRelease>", fill); fill()

if __name__ == "__main__":
    window = tk.Tk()
    Toolkit(window)
    window.mainloop()
