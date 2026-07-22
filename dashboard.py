"""
dashboard.py
------------
GUI layer for the Student Performance Dashboard.

Built with Tkinter + ttk, embedding Matplotlib charts. This module is
strictly presentational -- all number-crunching is delegated to
analytics.py, and all I/O (loading / exporting) is delegated to utils.py.
"""

import os
import tkinter as tk
from tkinter import ttk, messagebox, filedialog

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.figure import Figure
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

from analytics import StudentAnalytics
import utils

# ---------------------------------------------------------------------------
# Theme
# ---------------------------------------------------------------------------

class Theme:
    PRIMARY_BLUE = "#2563EB"
    PRIMARY_GREEN = "#10B981"
    BACKGROUND = "#F8FAFC"
    SIDEBAR = "#0F172A"
    SIDEBAR_HOVER = "#1E293B"
    SIDEBAR_ACTIVE = "#2563EB"
    CARD = "#FFFFFF"
    ACCENT = "#3B82F6"
    TEXT = "#1E293B"
    TEXT_MUTED = "#64748B"
    TEXT_LIGHT = "#F1F5F9"
    DANGER = "#EF4444"
    WARNING = "#F59E0B"
    BORDER = "#E2E8F0"

    FONT_FAMILY = "Segoe UI"


NAV_ITEMS = [
    ("Dashboard", "dashboard"),
    ("Students", "students"),
    ("Performance", "performance"),
    ("Attendance", "attendance"),
    ("Charts", "charts"),
    ("Reports", "reports"),
    ("Settings", "settings"),
    ("About", "about"),
]


class Dashboard:
    """Main dashboard application, built inside a supplied Tk root window."""

    def __init__(self, root: tk.Tk, dataframe, csv_path: str, settings_path: str = None):
        self.root = root
        self.csv_path = csv_path
        self.settings_path = settings_path or os.path.join(
            os.path.dirname(csv_path), "view_state.json")
        self.full_df = dataframe
        self.filtered_df = dataframe.copy()

        # Table state
        self.page_size = 20
        self.current_page = 1
        self.sort_column = None
        self.sort_ascending = True
        self.search_term = ""

        # Chart figure registry (for PNG / PDF export)
        self.chart_figures = {}

        # Populated by _build_topbar; used to validate restored filter values
        self.filter_options = {}

        self.nav_buttons = {}
        self.pages = {}

        self._configure_root()
        self._build_layout()
        self._build_sidebar()
        self._build_topbar()
        self._build_pages()

        self._restore_view_state()
        self.root.protocol("WM_DELETE_WINDOW", self._on_app_close)

        self.show_page("dashboard")
        self.apply_filters()

    # ------------------------------------------------------------------
    # Root window setup
    # ------------------------------------------------------------------

    def _configure_root(self):
        self.root.configure(bg=Theme.BACKGROUND)
        self.root.geometry("1400x850")
        self.root.minsize(1200, 700)

        style = ttk.Style()
        try:
            style.theme_use("clam")
        except tk.TclError:
            pass

        style.configure("Treeview", rowheight=26, font=(Theme.FONT_FAMILY, 10),
                         background=Theme.CARD, fieldbackground=Theme.CARD)
        style.configure("Treeview.Heading", font=(Theme.FONT_FAMILY, 10, "bold"),
                         background=Theme.SIDEBAR, foreground="white")
        style.map("Treeview", background=[("selected", Theme.ACCENT)])

        style.configure("TCombobox", font=(Theme.FONT_FAMILY, 10))
        style.configure("Horizontal.TProgressbar", troughcolor=Theme.BORDER,
                         background=Theme.PRIMARY_GREEN, thickness=8)

    # ------------------------------------------------------------------
    # Layout skeleton: sidebar | (topbar + content)
    # ------------------------------------------------------------------

    def _build_layout(self):
        self.sidebar_frame = tk.Frame(self.root, bg=Theme.SIDEBAR, width=230)
        self.sidebar_frame.pack(side="left", fill="y")
        self.sidebar_frame.pack_propagate(False)

        self.right_frame = tk.Frame(self.root, bg=Theme.BACKGROUND)
        self.right_frame.pack(side="right", fill="both", expand=True)

        self.topbar_frame = tk.Frame(self.right_frame, bg=Theme.CARD, height=64,
                                      highlightbackground=Theme.BORDER, highlightthickness=1)
        self.topbar_frame.pack(side="top", fill="x")
        self.topbar_frame.pack_propagate(False)

        self.content_container = tk.Frame(self.right_frame, bg=Theme.BACKGROUND)
        self.content_container.pack(side="top", fill="both", expand=True)

        # Progress bar (hidden until an export/processing task runs)
        self.progress = ttk.Progressbar(self.right_frame, mode="determinate",
                                         style="Horizontal.TProgressbar")

    # ------------------------------------------------------------------
    # Sidebar
    # ------------------------------------------------------------------

    def _build_sidebar(self):
        logo = tk.Label(self.sidebar_frame, text="\U0001F393  Student BI",
                         bg=Theme.SIDEBAR, fg="white",
                         font=(Theme.FONT_FAMILY, 16, "bold"), pady=24)
        logo.pack(fill="x")

        for label, key in NAV_ITEMS:
            btn = tk.Label(self.sidebar_frame, text=f"   {label}", anchor="w",
                            bg=Theme.SIDEBAR, fg=Theme.TEXT_LIGHT,
                            font=(Theme.FONT_FAMILY, 11), pady=12, padx=10, cursor="hand2")
            btn.pack(fill="x")
            btn.bind("<Enter>", lambda e, b=btn, k=key: self._on_nav_hover(b, k, True))
            btn.bind("<Leave>", lambda e, b=btn, k=key: self._on_nav_hover(b, k, False))
            btn.bind("<Button-1>", lambda e, k=key: self.show_page(k))
            self.nav_buttons[key] = btn

        version = tk.Label(self.sidebar_frame, text="v1.0.0", bg=Theme.SIDEBAR,
                            fg=Theme.TEXT_MUTED, font=(Theme.FONT_FAMILY, 8))
        version.pack(side="bottom", pady=12)

    def _on_nav_hover(self, button, key, entering):
        if key == self.active_page_key:
            return
        button.configure(bg=Theme.SIDEBAR_HOVER if entering else Theme.SIDEBAR)

    def _set_active_nav(self, key):
        self.active_page_key = key
        for k, btn in self.nav_buttons.items():
            btn.configure(bg=Theme.SIDEBAR_ACTIVE if k == key else Theme.SIDEBAR,
                          font=(Theme.FONT_FAMILY, 11, "bold" if k == key else "normal"))

    # ------------------------------------------------------------------
    # Top bar: page title + global filters
    # ------------------------------------------------------------------

    def _build_topbar(self):
        self.page_title_var = tk.StringVar(value="Dashboard Overview")
        title = tk.Label(self.topbar_frame, textvariable=self.page_title_var,
                          bg=Theme.CARD, fg=Theme.TEXT, font=(Theme.FONT_FAMILY, 16, "bold"))
        title.pack(side="left", padx=24)

        filter_bar = tk.Frame(self.topbar_frame, bg=Theme.CARD)
        filter_bar.pack(side="right", padx=16)

        self.filter_vars = {
            "Grade": tk.StringVar(value="All"),
            "Class": tk.StringVar(value="All"),
            "Subject": tk.StringVar(value="All"),
            "Gender": tk.StringVar(value="All"),
            "Term": tk.StringVar(value="All"),
        }

        def make_filter(label, key, values):
            self.filter_options[key] = values
            tk.Label(filter_bar, text=label, bg=Theme.CARD, fg=Theme.TEXT_MUTED,
                      font=(Theme.FONT_FAMILY, 9)).pack(side="left", padx=(10, 2))
            combo = ttk.Combobox(filter_bar, textvariable=self.filter_vars[key],
                                  values=["All"] + values, width=10, state="readonly")
            combo.pack(side="left")
            combo.bind("<<ComboboxSelected>>", lambda e: self.apply_filters())
            return combo

        make_filter("Grade", "Grade", sorted(self.full_df["Grade"].astype(str).unique().tolist()))
        make_filter("Class", "Class", sorted(self.full_df["Class"].astype(str).unique().tolist()))
        make_filter("Subject", "Subject", sorted(self.full_df["Subject"].astype(str).unique().tolist()))
        make_filter("Gender", "Gender", sorted(self.full_df["Gender"].astype(str).unique().tolist()))
        make_filter("Term", "Term", sorted(self.full_df["Term"].astype(str).unique().tolist()))

        tk.Label(filter_bar, text="Min Attendance %", bg=Theme.CARD, fg=Theme.TEXT_MUTED,
                 font=(Theme.FONT_FAMILY, 9)).pack(side="left", padx=(14, 2))
        self.attendance_var = tk.IntVar(value=0)
        attendance_spin = tk.Spinbox(filter_bar, from_=0, to=100, width=4,
                                      textvariable=self.attendance_var,
                                      command=self.apply_filters)
        attendance_spin.pack(side="left")

        reset_btn = self._make_button(filter_bar, "Reset", self.reset_filters,
                                       bg=Theme.TEXT_MUTED)
        reset_btn.pack(side="left", padx=(14, 0))

    # ------------------------------------------------------------------
    # Reusable UI helpers
    # ------------------------------------------------------------------

    def _make_button(self, parent, text, command, bg=None, fg="white"):
        bg = bg or Theme.PRIMARY_BLUE
        btn = tk.Label(parent, text=f"  {text}  ", bg=bg, fg=fg,
                        font=(Theme.FONT_FAMILY, 10, "bold"), cursor="hand2", pady=6)
        hover_bg = self._darken(bg)
        btn.bind("<Enter>", lambda e: btn.configure(bg=hover_bg))
        btn.bind("<Leave>", lambda e: btn.configure(bg=bg))
        btn.bind("<Button-1>", lambda e: command())
        return btn

    @staticmethod
    def _darken(hex_color, factor=0.85):
        hex_color = hex_color.lstrip("#")
        r, g, b = (int(hex_color[i:i + 2], 16) for i in (0, 2, 4))
        r, g, b = int(r * factor), int(g * factor), int(b * factor)
        return f"#{r:02x}{g:02x}{b:02x}"

    def _card(self, parent, **kwargs):
        frame = tk.Frame(parent, bg=Theme.CARD, highlightbackground=Theme.BORDER,
                          highlightthickness=1, **kwargs)
        return frame

    def show_progress(self, steps=5, on_complete=None):
        """Simple animated progress bar used during export / processing."""
        self.progress.pack(side="bottom", fill="x", padx=0, pady=0)
        self.progress["value"] = 0
        self.progress["maximum"] = steps

        def step(i=0):
            if i <= steps:
                self.progress["value"] = i
                self.root.after(80, lambda: step(i + 1))
            else:
                self.progress.pack_forget()
                if on_complete:
                    on_complete()
        step()

    # ------------------------------------------------------------------
    # Page building
    # ------------------------------------------------------------------

    def _build_pages(self):
        for _, key in NAV_ITEMS:
            frame = tk.Frame(self.content_container, bg=Theme.BACKGROUND)
            frame.place(relx=0, rely=0, relwidth=1, relheight=1)
            self.pages[key] = frame

        self._build_dashboard_page()
        self._build_students_page()
        self._build_performance_page()
        self._build_attendance_page()
        self._build_charts_page()
        self._build_reports_page()
        self._build_settings_page()
        self._build_about_page()

    def show_page(self, key):
        self._set_active_nav(key)
        titles = dict(((v, k) for k, v in NAV_ITEMS))
        self.page_title_var.set(f"{titles.get(key, key.title())} Overview"
                                 if key in ("dashboard",) else titles.get(key, key.title()))
        self.pages[key].tkraise()

    # ---- Dashboard page -------------------------------------------------

    def _build_dashboard_page(self):
        page = self.pages["dashboard"]

        self.kpi_container = tk.Frame(page, bg=Theme.BACKGROUND)
        self.kpi_container.pack(fill="x", padx=20, pady=(16, 8))
        self.kpi_labels = {}
        self._render_kpi_cards()

        charts_row = tk.Frame(page, bg=Theme.BACKGROUND)
        charts_row.pack(fill="both", expand=True, padx=20, pady=8)

        left_card = self._card(charts_row)
        left_card.pack(side="left", fill="both", expand=True, padx=(0, 10))
        self.dash_chart_subjects = self._embed_figure(left_card, "dash_subjects")

        right_card = self._card(charts_row)
        right_card.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.dash_chart_passfail = self._embed_figure(right_card, "dash_passfail")

    def _render_kpi_cards(self):
        for child in self.kpi_container.winfo_children():
            child.destroy()

        kpis = [
            ("Total Students", "total_students", Theme.PRIMARY_BLUE),
            ("Average Mark", "average_mark", Theme.ACCENT),
            ("Highest Mark", "highest_mark", Theme.PRIMARY_GREEN),
            ("Lowest Mark", "lowest_mark", Theme.DANGER),
            ("Pass Rate", "pass_rate", Theme.PRIMARY_GREEN),
            ("Distinction Rate", "distinction_rate", Theme.ACCENT),
            ("At Risk Students", "at_risk", Theme.WARNING),
            ("Avg Attendance", "avg_attendance", Theme.PRIMARY_BLUE),
        ]
        for i, (label, tag, color) in enumerate(kpis):
            card = self._card(self.kpi_container)
            card.grid(row=0, column=i, sticky="nsew", padx=6)
            self.kpi_container.grid_columnconfigure(i, weight=1)

            bar = tk.Frame(card, bg=color, height=4)
            bar.pack(fill="x", side="top")

            value_lbl = tk.Label(card, text="--", bg=Theme.CARD, fg=Theme.TEXT,
                                  font=(Theme.FONT_FAMILY, 20, "bold"))
            value_lbl.pack(pady=(12, 0))
            name_text = label + ("  \u2192" if tag == "at_risk" else "")
            name_lbl = tk.Label(card, text=name_text, bg=Theme.CARD, fg=Theme.TEXT_MUTED,
                                 font=(Theme.FONT_FAMILY, 9))
            name_lbl.pack(pady=(0, 12))

            self.kpi_labels[tag] = value_lbl

            # The "At Risk Students" card doubles as a shortcut into the
            # drill-down view on the Students page.
            if tag == "at_risk":
                for widget in (card, value_lbl, name_lbl, bar):
                    widget.configure(cursor="hand2")
                    widget.bind("<Button-1>", lambda e: self.show_at_risk_students())
                    widget.bind("<Enter>", lambda e, c=card: c.configure(
                        highlightbackground=Theme.WARNING))
                    widget.bind("<Leave>", lambda e, c=card: c.configure(
                        highlightbackground=Theme.BORDER))

    def _animate_kpi(self, label_widget, target_text, is_number=True):
        """Smoothly count up numeric KPI values; instant set for text values."""
        if not is_number:
            label_widget.configure(text=target_text)
            return
        try:
            target = float(str(target_text).replace("%", ""))
        except ValueError:
            label_widget.configure(text=target_text)
            return

        suffix = "%" if "%" in str(target_text) else ""
        steps = 12
        step_val = target / steps if steps else target

        def update(i=1):
            if i >= steps:
                label_widget.configure(text=f"{target:.1f}{suffix}" if target % 1 else f"{int(target)}{suffix}")
                return
            label_widget.configure(text=f"{step_val * i:.1f}{suffix}")
            self.root.after(15, lambda: update(i + 1))
        update()

    # ---- Students page ----------------------------------------------

    # Column definitions for the two Students-page table modes
    STUDENT_COLUMNS = ["StudentID", "FirstName", "LastName", "Gender", "Grade",
                        "Subject", "Mark", "Attendance", "Status"]
    AT_RISK_COLUMNS = ["StudentID", "FirstName", "LastName", "Grade", "Class",
                        "AverageMark", "AverageAttendance", "FailingSubjects", "RiskReason"]
    COLUMN_HEADERS = {
        "StudentID": "Student ID", "FirstName": "First Name", "LastName": "Last Name",
        "Gender": "Gender", "Grade": "Grade", "Class": "Class", "Subject": "Subject",
        "Mark": "Mark", "Attendance": "Attendance", "Status": "Status",
        "AverageMark": "Avg Mark", "AverageAttendance": "Avg Attendance",
        "FailingSubjects": "Failing Subjects", "RiskReason": "Risk Reason",
    }
    COLUMN_WIDTHS = {"RiskReason": 220, "FirstName": 100, "LastName": 100}

    def _build_students_page(self):
        page = self.pages["students"]
        self.table_mode = "all"  # or "at_risk"

        toolbar = tk.Frame(page, bg=Theme.BACKGROUND)
        toolbar.pack(fill="x", padx=20, pady=(16, 8))

        tk.Label(toolbar, text="Search:", bg=Theme.BACKGROUND, fg=Theme.TEXT,
                 font=(Theme.FONT_FAMILY, 10)).pack(side="left")
        self.search_var = tk.StringVar()
        search_entry = tk.Entry(toolbar, textvariable=self.search_var, width=30,
                                 font=(Theme.FONT_FAMILY, 10))
        search_entry.pack(side="left", padx=8)
        search_entry.bind("<KeyRelease>", lambda e: self._on_search())

        self.at_risk_only_var = tk.BooleanVar(value=False)
        risk_check = tk.Checkbutton(
            toolbar, text="Show At-Risk Students Only", variable=self.at_risk_only_var,
            bg=Theme.BACKGROUND, fg=Theme.TEXT, activebackground=Theme.BACKGROUND,
            selectcolor=Theme.CARD, font=(Theme.FONT_FAMILY, 10),
            command=self._on_toggle_at_risk)
        risk_check.pack(side="left", padx=(16, 0))

        export_btn = self._make_button(toolbar, "Export Filtered CSV", self.export_csv,
                                        bg=Theme.PRIMARY_GREEN)
        export_btn.pack(side="right")

        table_card = self._card(page)
        table_card.pack(fill="both", expand=True, padx=20, pady=8)

        self.tree = ttk.Treeview(table_card, columns=self.STUDENT_COLUMNS,
                                  show="headings", height=18)
        self.tree.pack(fill="both", expand=True, side="top", padx=8, pady=8)
        self._configure_tree_columns(self.STUDENT_COLUMNS)

        scrollbar = ttk.Scrollbar(table_card, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscroll=scrollbar.set)
        scrollbar.place(relx=1.0, rely=0, relheight=1, anchor="ne")

        pagination = tk.Frame(page, bg=Theme.BACKGROUND)
        pagination.pack(fill="x", padx=20, pady=(0, 16))

        self._make_button(pagination, "\u2190 Prev", self._prev_page).pack(side="left")
        self.page_label_var = tk.StringVar(value="Page 1")
        tk.Label(pagination, textvariable=self.page_label_var, bg=Theme.BACKGROUND,
                 fg=Theme.TEXT_MUTED, font=(Theme.FONT_FAMILY, 10)).pack(side="left", padx=12)
        self._make_button(pagination, "Next \u2192", self._next_page).pack(side="left")

    def _configure_tree_columns(self, columns, weight_wide=("RiskReason",)):
        """(Re)configure the Treeview's column set, headers, and widths."""
        self.tree["columns"] = columns
        for col in columns:
            self.tree.heading(col, text=self.COLUMN_HEADERS.get(col, col),
                               command=lambda c=col: self._on_sort(c))
            width = self.COLUMN_WIDTHS.get(col, 110)
            self.tree.column(col, width=width, anchor="w" if col in weight_wide else "center")

    def show_at_risk_students(self):
        """Jump to the Students page pre-filtered to the At Risk drill-down view."""
        self.show_page("students")
        self.at_risk_only_var.set(True)
        self._on_toggle_at_risk()

    def _on_toggle_at_risk(self):
        at_risk = self.at_risk_only_var.get()
        self.table_mode = "at_risk" if at_risk else "all"
        self._configure_tree_columns(self.AT_RISK_COLUMNS if at_risk else self.STUDENT_COLUMNS)
        self.sort_column = None
        self.sort_ascending = True
        self.current_page = 1
        self._refresh_table()
        self._save_state()

    def _on_search(self):
        self.search_term = self.search_var.get().strip().lower()
        self.current_page = 1
        self._refresh_table()

    def _on_sort(self, column):
        if self.sort_column == column:
            self.sort_ascending = not self.sort_ascending
        else:
            self.sort_column = column
            self.sort_ascending = True
        self._refresh_table()

    def _prev_page(self):
        if self.current_page > 1:
            self.current_page -= 1
            self._refresh_table()

    def _next_page(self):
        max_page = max(1, -(-len(self._searched_df()) // self.page_size))
        if self.current_page < max_page:
            self.current_page += 1
            self._refresh_table()

    def _base_df_for_mode(self):
        """The unsearched dataframe for the current table mode (all vs at-risk)."""
        if self.table_mode == "at_risk":
            return StudentAnalytics(self.filtered_df).at_risk_dataframe()
        return self.filtered_df

    def _searched_df(self):
        df = self._base_df_for_mode()
        if self.search_term:
            mask = (
                df["FirstName"].astype(str).str.lower().str.contains(self.search_term) |
                df["LastName"].astype(str).str.lower().str.contains(self.search_term) |
                df["StudentID"].astype(str).str.lower().str.contains(self.search_term)
            )
            df = df[mask]
        return df

    def _refresh_table(self):
        df = self._searched_df()

        if self.sort_column and self.sort_column in df.columns:
            df = df.sort_values(self.sort_column, ascending=self.sort_ascending)
        elif self.table_mode == "at_risk":
            df = df.sort_values("AverageMark", ascending=True)  # worst-first by default

        total = len(df)
        max_page = max(1, -(-total // self.page_size))
        self.current_page = min(self.current_page, max_page)

        start = (self.current_page - 1) * self.page_size
        end = start + self.page_size
        page_df = df.iloc[start:end]

        self.tree.delete(*self.tree.get_children())

        if self.table_mode == "at_risk":
            for _, row in page_df.iterrows():
                self.tree.insert("", "end", values=[
                    row["StudentID"], row["FirstName"], row["LastName"], row["Grade"],
                    row["Class"], f'{row["AverageMark"]:.1f}', f'{row["AverageAttendance"]:.1f}',
                    row["FailingSubjects"], row["RiskReason"],
                ])
        else:
            for _, row in page_df.iterrows():
                self.tree.insert("", "end", values=[
                    row["StudentID"], row["FirstName"], row["LastName"], row["Gender"],
                    row["Grade"], row["Subject"], f'{row["Mark"]:.1f}',
                    f'{row["Attendance"]:.1f}', row["Status"],
                ])

        label = "at-risk students" if self.table_mode == "at_risk" else "records"
        self.page_label_var.set(f"Page {self.current_page} of {max_page}  ({total} {label})")

    # ---- Performance page ---------------------------------------------

    def _build_performance_page(self):
        page = self.pages["performance"]
        row = tk.Frame(page, bg=Theme.BACKGROUND)
        row.pack(fill="both", expand=True, padx=20, pady=16)

        left = self._card(row)
        left.pack(side="left", fill="both", expand=True, padx=(0, 10))
        self.perf_chart_grade = self._embed_figure(left, "perf_grade")

        right = self._card(row)
        right.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.perf_chart_top10 = self._embed_figure(right, "perf_top10")

        row2 = tk.Frame(page, bg=Theme.BACKGROUND)
        row2.pack(fill="both", expand=True, padx=20, pady=(0, 16))

        left2 = self._card(row2)
        left2.pack(side="left", fill="both", expand=True, padx=(0, 10))
        self.perf_chart_hist = self._embed_figure(left2, "perf_hist")

        right2 = self._card(row2)
        right2.pack(side="left", fill="both", expand=True, padx=(10, 0))
        self.perf_chart_subject_cmp = self._embed_figure(right2, "perf_subject_cmp")

    # ---- Attendance page -----------------------------------------------

    def _build_attendance_page(self):
        page = self.pages["attendance"]

        kpi_row = tk.Frame(page, bg=Theme.BACKGROUND)
        kpi_row.pack(fill="x", padx=20, pady=(16, 8))
        self.attendance_kpi_labels = {}
        for i, label in enumerate(["Mean", "Median", "Min", "Max"]):
            card = self._card(kpi_row)
            card.grid(row=0, column=i, sticky="nsew", padx=6)
            kpi_row.grid_columnconfigure(i, weight=1)
            val = tk.Label(card, text="--", bg=Theme.CARD, fg=Theme.TEXT,
                            font=(Theme.FONT_FAMILY, 18, "bold"))
            val.pack(pady=(10, 0))
            tk.Label(card, text=f"{label} Attendance", bg=Theme.CARD, fg=Theme.TEXT_MUTED,
                      font=(Theme.FONT_FAMILY, 9)).pack(pady=(0, 10))
            self.attendance_kpi_labels[label.lower()] = val

        chart_card = self._card(page)
        chart_card.pack(fill="both", expand=True, padx=20, pady=(8, 16))
        self.attendance_chart = self._embed_figure(chart_card, "attendance_trend")

    # ---- Charts page (all charts, full size, exportable) ---------------

    def _build_charts_page(self):
        page = self.pages["charts"]
        canvas = tk.Canvas(page, bg=Theme.BACKGROUND, highlightthickness=0)
        scrollbar = ttk.Scrollbar(page, orient="vertical", command=canvas.yview)
        scroll_frame = tk.Frame(canvas, bg=Theme.BACKGROUND)

        scroll_frame.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=scroll_frame, anchor="nw")
        canvas.configure(yscrollcommand=scrollbar.set)

        canvas.pack(side="left", fill="both", expand=True, padx=(20, 0), pady=16)
        scrollbar.pack(side="right", fill="y")

        chart_defs = [
            ("Average Marks per Subject", "charts_subject_avg"),
            ("Pass vs Fail", "charts_pass_fail"),
            ("Attendance Trend", "charts_attendance_trend"),
            ("Top 10 Students", "charts_top10"),
            ("Performance by Grade", "charts_grade_perf"),
            ("Marks Distribution", "charts_marks_hist"),
            ("Subject Comparison", "charts_subject_cmp"),
            ("Student Ranking (Top 20)", "charts_ranking"),
        ]

        self.full_chart_tags = [tag for _, tag in chart_defs]

        for i, (title, tag) in enumerate(chart_defs):
            card = self._card(scroll_frame)
            card.grid(row=i // 2, column=i % 2, sticky="nsew", padx=10, pady=10)
            scroll_frame.grid_columnconfigure(i % 2, weight=1)

            header = tk.Frame(card, bg=Theme.CARD)
            header.pack(fill="x", padx=10, pady=(8, 0))
            tk.Label(header, text=title, bg=Theme.CARD, fg=Theme.TEXT,
                      font=(Theme.FONT_FAMILY, 11, "bold")).pack(side="left")
            png_btn = self._make_button(header, "PNG", lambda t=tag: self.export_chart_png(t),
                                         bg=Theme.ACCENT)
            png_btn.pack(side="right")

            setattr(self, tag, self._embed_figure(card, tag, figsize=(5, 3.4)))

    # ---- Reports page ---------------------------------------------------

    def _build_reports_page(self):
        page = self.pages["reports"]

        header = tk.Label(page, text="Generate & Export Reports", bg=Theme.BACKGROUND,
                            fg=Theme.TEXT, font=(Theme.FONT_FAMILY, 14, "bold"))
        header.pack(anchor="w", padx=20, pady=(20, 10))

        card = self._card(page)
        card.pack(fill="x", padx=20, pady=10)

        actions = [
            ("Export Filtered Data (CSV)", self.export_csv, Theme.PRIMARY_BLUE),
            ("Export Report (Excel)", self.export_excel, Theme.PRIMARY_GREEN),
            ("Export All Charts (PNG)", self.export_all_charts_png, Theme.ACCENT),
            ("Generate Full PDF Report", self.export_pdf, Theme.SIDEBAR),
        ]
        for text, cmd, color in actions:
            btn = self._make_button(card, text, cmd, bg=color)
            btn.pack(fill="x", padx=16, pady=10)

        self.report_status_var = tk.StringVar(value="Ready.")
        tk.Label(page, textvariable=self.report_status_var, bg=Theme.BACKGROUND,
                  fg=Theme.TEXT_MUTED, font=(Theme.FONT_FAMILY, 9)).pack(anchor="w", padx=22)

    # ---- Settings page ---------------------------------------------------

    def _build_settings_page(self):
        page = self.pages["settings"]
        card = self._card(page)
        card.pack(fill="x", padx=20, pady=20)

        tk.Label(card, text="Data Source", bg=Theme.CARD, fg=Theme.TEXT,
                  font=(Theme.FONT_FAMILY, 12, "bold")).pack(anchor="w", padx=16, pady=(16, 4))
        tk.Label(card, text=self.csv_path, bg=Theme.CARD, fg=Theme.TEXT_MUTED,
                  font=(Theme.FONT_FAMILY, 10)).pack(anchor="w", padx=16, pady=(0, 12))

        load_btn = self._make_button(card, "Load Different CSV", self.load_new_csv,
                                       bg=Theme.PRIMARY_BLUE)
        load_btn.pack(anchor="w", padx=16, pady=(0, 16))

        tk.Label(card, text="Rows per page", bg=Theme.CARD, fg=Theme.TEXT,
                  font=(Theme.FONT_FAMILY, 12, "bold")).pack(anchor="w", padx=16, pady=(4, 4))
        self.page_size_var = tk.IntVar(value=self.page_size)
        spin = tk.Spinbox(card, from_=10, to=100, increment=10, width=6,
                            textvariable=self.page_size_var,
                            command=lambda: self._set_page_size(self.page_size_var.get()))
        spin.pack(anchor="w", padx=16, pady=(0, 16))

        tk.Label(card, text="View preferences (filters, page size) are remembered "
                              "automatically between sessions.", bg=Theme.CARD,
                  fg=Theme.TEXT_MUTED, font=(Theme.FONT_FAMILY, 9),
                  wraplength=500, justify="left").pack(anchor="w", padx=16, pady=(0, 12))

    def _set_page_size(self, value):
        self.page_size = int(value)
        self.current_page = 1
        self._refresh_table()
        self._save_state()

    # ---- About page --------------------------------------------------

    def _build_about_page(self):
        page = self.pages["about"]
        card = self._card(page)
        card.pack(fill="both", expand=True, padx=20, pady=20)

        tk.Label(card, text="Student Performance Dashboard", bg=Theme.CARD, fg=Theme.TEXT,
                  font=(Theme.FONT_FAMILY, 18, "bold")).pack(anchor="w", padx=20, pady=(20, 6))
        tk.Label(card, text="Version 1.0.0", bg=Theme.CARD, fg=Theme.TEXT_MUTED,
                  font=(Theme.FONT_FAMILY, 10)).pack(anchor="w", padx=20)

        about_text = (
            "A modern Business Intelligence dashboard for schools, colleges, and "
            "universities to analyze student academic performance.\n\n"
            "Built with Python, Tkinter, Pandas, NumPy, and Matplotlib.\n\n"
            "\u00A9 2026 Student BI Dashboard. Licensed under the MIT License."
        )
        tk.Label(card, text=about_text, bg=Theme.CARD, fg=Theme.TEXT, justify="left",
                  font=(Theme.FONT_FAMILY, 10), wraplength=700).pack(anchor="w", padx=20, pady=12)

    # ------------------------------------------------------------------
    # Matplotlib embedding helper
    # ------------------------------------------------------------------

    def _embed_figure(self, parent, tag, figsize=(6, 3.8)):
        fig = Figure(figsize=figsize, dpi=100)
        fig.patch.set_facecolor(Theme.CARD)
        ax = fig.add_subplot(111)
        ax.set_facecolor(Theme.CARD)

        canvas = FigureCanvasTkAgg(fig, master=parent)
        canvas.get_tk_widget().pack(fill="both", expand=True, padx=6, pady=6)

        self.chart_figures[tag] = fig
        return canvas

    # ------------------------------------------------------------------
    # Filtering
    # ------------------------------------------------------------------

    def reset_filters(self):
        for var in self.filter_vars.values():
            var.set("All")
        self.attendance_var.set(0)
        self.apply_filters()

    def apply_filters(self):
        df = self.full_df.copy()
        for key, var in self.filter_vars.items():
            value = var.get()
            if value and value != "All":
                df = df[df[key].astype(str) == value]

        min_att = self.attendance_var.get()
        if min_att:
            df = df[df["Attendance"] >= min_att]

        self.filtered_df = df
        self.current_page = 1
        self.refresh_all()
        self._save_state()

    # ------------------------------------------------------------------
    # View-state persistence (remembers filters / toggles between sessions)
    # ------------------------------------------------------------------

    def _restore_view_state(self):
        """Apply a previously saved view state, if one exists and is valid."""
        state = utils.load_view_state(self.settings_path)
        if not state:
            return

        saved_filters = state.get("filters", {})
        for key, var in self.filter_vars.items():
            value = saved_filters.get(key)
            valid_values = ["All"] + self.filter_options.get(key, [])
            if value in valid_values:
                var.set(value)

        min_att = state.get("min_attendance")
        if isinstance(min_att, (int, float)) and 0 <= min_att <= 100:
            self.attendance_var.set(int(min_att))

        page_size = state.get("page_size")
        if isinstance(page_size, int) and 10 <= page_size <= 100:
            self.page_size = page_size
            if hasattr(self, "page_size_var"):
                self.page_size_var.set(page_size)

        if state.get("at_risk_only"):
            self.at_risk_only_var.set(True)
            self.table_mode = "at_risk"
            self._configure_tree_columns(self.AT_RISK_COLUMNS)

    def _current_state(self) -> dict:
        return {
            "filters": {key: var.get() for key, var in self.filter_vars.items()},
            "min_attendance": self.attendance_var.get(),
            "at_risk_only": self.at_risk_only_var.get(),
            "page_size": self.page_size,
        }

    def _save_state(self):
        utils.save_view_state(self.settings_path, self._current_state())

    def _on_app_close(self):
        self._save_state()
        self.root.destroy()

    # ------------------------------------------------------------------
    # Refresh: KPIs + charts + table
    # ------------------------------------------------------------------

    def refresh_all(self):
        analytics = StudentAnalytics(self.filtered_df)
        self._update_kpis(analytics)
        self._update_charts(analytics)
        self._update_attendance_kpis(analytics)
        self._refresh_table()

    def _update_kpis(self, analytics: StudentAnalytics):
        values = {
            "total_students": (analytics.total_students(), False),
            "average_mark": (f"{analytics.average_mark():.1f}", True),
            "highest_mark": (f"{analytics.highest_mark():.1f}", True),
            "lowest_mark": (f"{analytics.lowest_mark():.1f}", True),
            "pass_rate": (f"{analytics.pass_rate():.1f}%", True),
            "distinction_rate": (f"{analytics.distinction_rate():.1f}%", True),
            "at_risk": (analytics.at_risk_students(), False),
            "avg_attendance": (f"{analytics.average_attendance():.1f}%", True),
        }
        for tag, (value, animate) in values.items():
            label = self.kpi_labels.get(tag)
            if label is None:
                continue
            if animate:
                self._animate_kpi(label, value)
            else:
                label.configure(text=str(value))

    def _update_attendance_kpis(self, analytics: StudentAnalytics):
        stats = analytics.attendance_statistics()
        for key, label in self.attendance_kpi_labels.items():
            label.configure(text=f"{stats.get(key, 0):.1f}%")

    def _update_charts(self, analytics: StudentAnalytics):
        self._draw_subject_avg(analytics)
        self._draw_pass_fail(analytics)
        self._draw_grade_performance(analytics)
        self._draw_top10(analytics)
        self._draw_histogram(analytics)
        self._draw_subject_comparison(analytics)
        self._draw_attendance_trend(analytics)
        self._draw_ranking(analytics)

    # ---- individual chart renderers ------------------------------------

    def _clear_axes(self, fig):
        fig.clear()
        ax = fig.add_subplot(111)
        ax.set_facecolor(Theme.CARD)
        return ax

    def _style_axes(self, ax, title):
        ax.set_title(title, fontsize=10, fontweight="bold", color=Theme.TEXT)
        ax.tick_params(colors=Theme.TEXT_MUTED, labelsize=8)
        for spine in ax.spines.values():
            spine.set_color(Theme.BORDER)

    def _redraw(self, canvas):
        canvas.figure.tight_layout()
        canvas.draw()

    def _draw_subject_avg(self, analytics):
        for tag, canvas in [("dash_subjects", self.dash_chart_subjects),
                             ("charts_subject_avg", getattr(self, "charts_subject_avg", None))]:
            if canvas is None:
                continue
            fig = self.chart_figures[tag]
            ax = self._clear_axes(fig)
            avg = analytics.subject_averages()
            if not avg.empty:
                ax.barh(avg.index[::-1], avg.values[::-1], color=Theme.PRIMARY_BLUE)
            self._style_axes(ax, "Average Marks per Subject")
            self._redraw(canvas)

    def _draw_pass_fail(self, analytics):
        for tag, canvas in [("dash_passfail", self.dash_chart_passfail),
                             ("charts_pass_fail", getattr(self, "charts_pass_fail", None))]:
            if canvas is None:
                continue
            fig = self.chart_figures[tag]
            ax = self._clear_axes(fig)
            counts = analytics.pass_fail_counts()
            if not counts.empty:
                colors = [Theme.PRIMARY_GREEN if s == "Pass" else Theme.DANGER for s in counts.index]
                ax.pie(counts.values, labels=counts.index, autopct="%1.1f%%",
                       colors=colors, textprops={"fontsize": 8, "color": Theme.TEXT})
            self._style_axes(ax, "Pass vs Fail")
            self._redraw(canvas)

    def _draw_grade_performance(self, analytics):
        for tag, canvas in [("perf_grade", self.perf_chart_grade),
                             ("charts_grade_perf", getattr(self, "charts_grade_perf", None))]:
            if canvas is None:
                continue
            fig = self.chart_figures[tag]
            ax = self._clear_axes(fig)
            series = analytics.grade_performance()
            if not series.empty:
                ax.bar(series.index.astype(str), series.values, color=Theme.ACCENT)
            self._style_axes(ax, "Performance by Grade")
            self._redraw(canvas)

    def _draw_top10(self, analytics):
        for tag, canvas in [("perf_top10", self.perf_chart_top10),
                             ("charts_top10", getattr(self, "charts_top10", None))]:
            if canvas is None:
                continue
            fig = self.chart_figures[tag]
            ax = self._clear_axes(fig)
            top = analytics.top_students(10)
            if not top.empty:
                names = (top["FirstName"] + " " + top["LastName"].str[:1] + ".")[::-1]
                ax.barh(names, top["AverageMark"][::-1], color=Theme.PRIMARY_GREEN)
            self._style_axes(ax, "Top 10 Students")
            self._redraw(canvas)

    def _draw_histogram(self, analytics):
        for tag, canvas in [("perf_hist", self.perf_chart_hist),
                             ("charts_marks_hist", getattr(self, "charts_marks_hist", None))]:
            if canvas is None:
                continue
            fig = self.chart_figures[tag]
            ax = self._clear_axes(fig)
            counts, edges = analytics.marks_distribution()
            if len(counts):
                ax.bar(edges[:-1], counts, width=(edges[1] - edges[0]) * 0.9,
                       color=Theme.PRIMARY_BLUE, align="edge")
            self._style_axes(ax, "Marks Distribution")
            self._redraw(canvas)

    def _draw_subject_comparison(self, analytics):
        for tag, canvas in [("perf_subject_cmp", self.perf_chart_subject_cmp),
                             ("charts_subject_cmp", getattr(self, "charts_subject_cmp", None))]:
            if canvas is None:
                continue
            fig = self.chart_figures[tag]
            ax = self._clear_axes(fig)
            avg = analytics.subject_averages()
            if not avg.empty:
                ax.plot(avg.index, avg.values, marker="o", color=Theme.PRIMARY_GREEN)
                ax.tick_params(axis="x", rotation=45)
            self._style_axes(ax, "Subject Comparison")
            self._redraw(canvas)

    def _draw_attendance_trend(self, analytics):
        for tag, canvas in [("attendance_trend", self.attendance_chart),
                             ("charts_attendance_trend", getattr(self, "charts_attendance_trend", None))]:
            if canvas is None:
                continue
            fig = self.chart_figures[tag]
            ax = self._clear_axes(fig)
            series = analytics.attendance_trend()
            if not series.empty:
                ax.plot(series.index.astype(str), series.values, marker="o",
                        color=Theme.ACCENT, linewidth=2)
                ax.fill_between(range(len(series)), series.values, alpha=0.1, color=Theme.ACCENT)
            self._style_axes(ax, "Attendance Trend")
            self._redraw(canvas)

    def _draw_ranking(self, analytics):
        canvas = getattr(self, "charts_ranking", None)
        if canvas is None:
            return
        fig = self.chart_figures["charts_ranking"]
        ax = self._clear_axes(fig)
        ranking = analytics.ranking().head(20)
        if not ranking.empty:
            names = (ranking["FirstName"] + " " + ranking["LastName"].str[:1] + ".")[::-1]
            ax.barh(names, ranking["AverageMark"][::-1], color=Theme.SIDEBAR)
        self._style_axes(ax, "Student Ranking (Top 20)")
        self._redraw(canvas)

    # ------------------------------------------------------------------
    # Export actions
    # ------------------------------------------------------------------

    def export_csv(self):
        path = filedialog.asksaveasfilename(
            initialdir="exports", initialfile="filtered_students.csv",
            defaultextension=".csv", filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        self.show_progress(steps=4, on_complete=lambda: self._finish_export(
            lambda: utils.export_dataframe_to_csv(self.filtered_df, path), path))

    def export_excel(self):
        path = filedialog.asksaveasfilename(
            initialdir="exports", initialfile="performance_report.xlsx",
            defaultextension=".xlsx", filetypes=[("Excel files", "*.xlsx")])
        if not path:
            return
        self.show_progress(steps=6, on_complete=lambda: self._finish_export(
            lambda: utils.export_dataframe_to_excel(self.filtered_df, path), path))

    def export_chart_png(self, tag):
        fig = self.chart_figures.get(tag)
        if fig is None:
            return
        path = filedialog.asksaveasfilename(
            initialdir="charts", initialfile=f"{tag}.png",
            defaultextension=".png", filetypes=[("PNG image", "*.png")])
        if not path:
            return
        self.show_progress(steps=3, on_complete=lambda: self._finish_export(
            lambda: utils.export_figure_to_png(fig, path), path))

    def export_all_charts_png(self):
        folder = filedialog.askdirectory(initialdir="charts")
        if not folder:
            return

        def do_export():
            for tag in self.full_chart_tags:
                fig = self.chart_figures.get(tag)
                if fig is not None:
                    utils.export_figure_to_png(fig, os.path.join(folder, f"{tag}.png"))

        self.show_progress(steps=len(self.full_chart_tags), on_complete=lambda: self._finish_export(
            do_export, folder))

    def export_pdf(self):
        path = filedialog.asksaveasfilename(
            initialdir="exports", initialfile="student_performance_report.pdf",
            defaultextension=".pdf", filetypes=[("PDF files", "*.pdf")])
        if not path:
            return

        analytics = StudentAnalytics(self.filtered_df)
        summary = analytics.full_summary()
        figures = [self.chart_figures[t] for t in self.full_chart_tags if t in self.chart_figures]

        self.show_progress(steps=8, on_complete=lambda: self._finish_export(
            lambda: utils.export_pdf_report(summary, figures, path), path))

    def _finish_export(self, action, path):
        try:
            action()
            self.report_status_var.set(f"Exported successfully: {path}")
            messagebox.showinfo("Export Complete", f"File saved:\n{path}")
        except Exception as exc:
            messagebox.showerror("Export Failed", str(exc))

    # ------------------------------------------------------------------
    # Data source management
    # ------------------------------------------------------------------

    def load_new_csv(self):
        path = filedialog.askopenfilename(filetypes=[("CSV files", "*.csv")])
        if not path:
            return
        try:
            df, warnings = utils.load_and_validate_csv(path)
        except utils.DataValidationError as exc:
            messagebox.showerror("Invalid Dataset", str(exc))
            return

        self.full_df = df
        self.csv_path = path
        self.reset_filters()
        if warnings:
            messagebox.showwarning("Data Cleaned", "\n".join(warnings))
