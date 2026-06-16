import tkinter as tk
import tkinter.font as tkfont
from tkinter import ttk, filedialog
import csv
import os
import math
import calendar
from datetime import datetime
from collections import defaultdict

import matplotlib
matplotlib.use("TkAgg")
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg

import json

DEFAULT_CSV = os.path.join(os.path.dirname(__file__), "2026-06-10_transaction_download.csv")

# settings.json sits next to the exe (or script during development)
_APP_DIR       = os.path.dirname(os.path.abspath(__file__))
_SETTINGS_PATH = os.path.join(_APP_DIR, "settings.json")

def _settings_load() -> dict:
    try:
        with open(_SETTINGS_PATH, "r", encoding="utf-8") as f:
            return json.load(f)
    except (OSError, json.JSONDecodeError):
        return {}

def _settings_save(data: dict):
    try:
        with open(_SETTINGS_PATH, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2)
    except OSError:
        pass

def _add_recent(path: str):
    """Prepend path to recent_files list (max 10, no duplicates)."""
    s = _settings_load()
    recent = [p for p in s.get("recent_files", []) if p != path]
    recent.insert(0, path)
    s["recent_files"] = recent[:10]
    s["last_file"] = path
    _settings_save(s)

BASE_W, BASE_H = 1200, 720

BASE_FONTS = {
    "title": 14, "tab": 10, "tab_bold": 10, "btn": 10, "label": 9,
    "entry": 10, "summary": 9, "tree": 10, "heading": 9,
    "chart_title": 11, "legend": 9,
    "cal_nav": 14, "cal_month": 13, "cal_dow": 9,
    "cal_day": 10, "cal_amount": 8, "cal_detail_title": 11,
    "cal_mini_month": 9, "cal_mini_dow": 7, "cal_mini_day": 8, "cal_mini_amt": 6,
}

BG        = "#FFFFFF"
SURFACE   = "#F8F9FA"
SURFACE2  = "#F1F3F5"
BORDER    = "#DEE2E6"
TEXT1     = "#212529"
TEXT2     = "#868E96"
ACCENT    = "#2563EB"
ACCENT_LT = "#DBEAFE"
DEBIT_C   = "#E03131"
CREDIT_C  = "#2F9E44"
SASH_C    = "#CED4DA"

CATEGORY_COLORS = [
    "#3B82F6", "#F59E0B", "#EF4444", "#10B981",
    "#8B5CF6", "#EC4899", "#14B8A6", "#F97316",
    "#6366F1", "#84CC16",
]

_CAT_COLOR_CACHE: dict = {}


def _cat_color(cat: str) -> str:
    if cat not in _CAT_COLOR_CACHE:
        _CAT_COLOR_CACHE[cat] = CATEGORY_COLORS[len(_CAT_COLOR_CACHE) % len(CATEGORY_COLORS)]
    return _CAT_COLOR_CACHE[cat]


def _make_tooltip(widget, text):
    tip = None
    def show(e):
        nonlocal tip
        tip = tk.Toplevel(widget)
        tip.wm_overrideredirect(True)
        tip.wm_geometry(f"+{e.x_root + 14}+{e.y_root - 26}")
        tk.Label(tip, text=text, bg="#1E1E2E", fg="white",
                 font=("Helvetica", 9), padx=8, pady=4,
                 relief="flat").pack()
    def hide(e):
        nonlocal tip
        if tip:
            tip.destroy(); tip = None
    widget.bind("<Enter>", show)
    widget.bind("<Leave>", hide)


def _heat(amount, max_amt):
    if max_amt == 0 or amount == 0:
        return BG
    r = min(1.0, amount / max_amt)
    g = round(255 - r * 29)
    b = round(255 - r * 29)
    return f"#ff{g:02x}{b:02x}"


class DropDown(tk.Frame):
    """
    Clean custom dropdown that looks the same on all platforms.
    Replaces ttk.Combobox which ignores styling on Windows.
    """
    def __init__(self, master, variable: tk.StringVar, values: list,
                 font, width=14, on_change=None, **kw):
        super().__init__(master, bg=BORDER, padx=1, pady=1, cursor="hand2")
        self._var      = variable
        self._values   = list(values)
        self._font     = font
        self._width    = width
        self._on_change = on_change
        self._popup    = None

        self._inner = tk.Frame(self, bg=BG)
        self._inner.pack(fill="both", expand=True)

        self._label = tk.Label(self._inner, textvariable=variable,
                               font=font, bg=BG, fg=TEXT1,
                               anchor="w", padx=8, pady=5,
                               width=width, cursor="hand2")
        self._label.pack(side="left", fill="both", expand=True)

        self._arrow = tk.Label(self._inner, text="▾", font=("Helvetica", 9),
                               bg=BG, fg=TEXT2, padx=6, cursor="hand2")
        self._arrow.pack(side="right")

        for w in (self, self._inner, self._label, self._arrow):
            w.bind("<Button-1>", self._toggle)
            w.bind("<Enter>", lambda e: self._inner.configure(bg=SURFACE))
            w.bind("<Leave>", lambda e: self._inner.configure(bg=BG) if self._popup is None else None)

    def set_values(self, values: list):
        self._values = list(values)

    def _toggle(self, event=None):
        if self._popup and self._popup.winfo_exists():
            self._close()
        else:
            self._open()

    def _open(self):
        self._inner.configure(bg=SURFACE)
        self.configure(bg=ACCENT)

        popup = tk.Toplevel(self)
        popup.wm_overrideredirect(True)
        popup.configure(bg=BORDER)
        popup.lift()

        x = self.winfo_rootx()
        y = self.winfo_rooty() + self.winfo_height()
        pw = max(self.winfo_width(), 160)

        frame = tk.Frame(popup, bg=BG)
        frame.pack(fill="both", expand=True, padx=1, pady=1)

        canvas = tk.Canvas(frame, bg=BG, highlightthickness=0, bd=0, width=pw - 4)
        vsb = tk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        inner = tk.Frame(canvas, bg=BG)
        inner.bind("<Configure>",
                   lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.create_window((0, 0), window=inner, anchor="nw")
        canvas.configure(yscrollcommand=vsb.set)

        row_h      = 32
        max_visible = 10
        shown       = min(len(self._values), max_visible)

        for item in self._values:
            is_sel = (item == self._var.get())
            row = tk.Frame(inner, bg=ACCENT_LT if is_sel else BG, cursor="hand2")
            row.pack(fill="x")
            lbl = tk.Label(row, text=item, font=self._font,
                           bg=ACCENT_LT if is_sel else BG,
                           fg=ACCENT if is_sel else TEXT1,
                           anchor="w", padx=12, pady=6)
            lbl.pack(fill="x")

            def _select(val=item):
                self._var.set(val)
                self._close()
                if self._on_change:
                    self._on_change()

            for w in (row, lbl):
                w.bind("<Button-1>", lambda e, fn=_select: fn())
                w.bind("<Enter>", lambda e, r=row, l=lbl, sel=is_sel:
                       [r.configure(bg=SURFACE2), l.configure(bg=SURFACE2)] if not sel else None)
                w.bind("<Leave>", lambda e, r=row, l=lbl, sel=is_sel:
                       [r.configure(bg=ACCENT_LT if sel else BG),
                        l.configure(bg=ACCENT_LT if sel else BG)])

        popup_h = min(shown * row_h + 2, max_visible * row_h + 2)
        canvas.pack(side="left", fill="both", expand=True)
        if len(self._values) > max_visible:
            vsb.pack(side="right", fill="y")
        popup.wm_geometry(f"{pw}x{popup_h}+{x}+{y}")
        self._popup = popup
        popup.bind("<FocusOut>", lambda e: self.after(100, self._close_if_focus_lost))
        self.after(10, lambda: popup.focus_set())

    def _close_if_focus_lost(self):
        if self._popup and self._popup.winfo_exists():
            focused = self.focus_get()
            if focused is None or not str(focused).startswith(str(self._popup)):
                self._close()

    def _close(self):
        if self._popup and self._popup.winfo_exists():
            self._popup.destroy()
        self._popup = None
        self._inner.configure(bg=BG)
        self.configure(bg=BORDER)


class FocusEntry(tk.Frame):
    """Entry with a blue focus ring."""
    def __init__(self, master, textvariable, font, width=22, **kw):
        super().__init__(master, bg=BORDER, padx=1, pady=1)
        self._inner = tk.Frame(self, bg=BG)
        self._inner.pack(fill="both", expand=True)
        self.entry = tk.Entry(self._inner, textvariable=textvariable,
                              font=font, width=width, relief="flat",
                              bg=BG, fg=TEXT1, insertbackground=ACCENT,
                              highlightthickness=0, bd=0)
        self.entry.pack(fill="both", expand=True, padx=8, pady=5)
        self.entry.bind("<FocusIn>",  lambda e: self.configure(bg=ACCENT))
        self.entry.bind("<FocusOut>", lambda e: self.configure(bg=BORDER))


class TransactionViewer(tk.Tk):
    def __init__(self):
        super().__init__()
        self.title("Transaction Viewer")
        self.geometry(f"{BASE_W}x{BASE_H}")
        self.minsize(800, 560)
        self.configure(bg=BG)

        self.all_rows      = []
        self.filtered_rows = []
        self._scale        = 1.0
        self._resize_job   = None
        self._current_tab  = "list"
        self._month_map    = {}
        self._tree_images   = {}
        self._stripe_images = {}
        self._row_colors    = {}

        self._wedges      = []
        self._wedge_data  = []
        self._hovered_idx = -1
        self._tooltip_ann = None

        self._cal_year  = datetime.now().year
        self._cal_month = datetime.now().month

        self._init_styles()
        self._init_fonts()
        self._build_ui()
        last = _settings_load().get("last_file", "")
        if last and os.path.exists(last):
            startup = last
        else:
            # Fall back to first CSV found in the same directory
            csvs = sorted(f for f in os.listdir(_APP_DIR) if f.lower().endswith(".csv"))
            startup = os.path.join(_APP_DIR, csvs[0]) if csvs else ""
        if startup:
            self._load_csv(startup)
        self.bind("<Configure>", self._on_resize)

    # ── Styles & fonts ────────────────────────────────────────────────────────

    def _init_styles(self):
        s = ttk.Style(self)
        s.theme_use("default")

        # Treeview
        s.configure("Treeview",
                    background=BG, fieldbackground=BG, foreground=TEXT1,
                    rowheight=30, borderwidth=0, relief="flat", indent=4)
        s.configure("Treeview.Heading",
                    background=SURFACE, foreground=TEXT2,
                    relief="flat", borderwidth=0)
        s.map("Treeview",
              background=[("selected", ACCENT_LT)],
              foreground=[("selected", ACCENT)])

        # Combobox — flat, modern
        s.configure("Modern.TCombobox",
                    fieldbackground=BG, background=BG,
                    foreground=TEXT1, bordercolor=BORDER,
                    lightcolor=BORDER, darkcolor=BORDER,
                    arrowcolor=TEXT2, relief="flat")
        s.map("Modern.TCombobox",
              fieldbackground=[("readonly", BG)],
              selectbackground=[("readonly", BG)],
              selectforeground=[("readonly", TEXT1)])

        # PanedWindow sash
        s.configure("TPanedwindow", background=BG)
        s.configure("Sash", sashthickness=6,
                    background=SURFACE2, relief="flat")

        # Scrollbar — slim
        s.configure("Vertical.TScrollbar",
                    troughcolor=SURFACE, background=SASH_C,
                    relief="flat", arrowsize=0, borderwidth=0)
        s.map("Vertical.TScrollbar",
              background=[("active", TEXT2)])

    def _init_fonts(self):
        self.fonts = {}
        bold_keys = {"title", "heading", "chart_title", "cal_month", "cal_detail_title", "tab_bold"}
        for k, size in BASE_FONTS.items():
            self.fonts[k] = tkfont.Font(
                family="Inter, Helvetica", size=size,
                weight="bold" if k in bold_keys else "normal",
            )
        # Extra bold variant for the active tab
        self.fonts["tab_bold"] = tkfont.Font(
            family="Inter, Helvetica", size=BASE_FONTS["tab"], weight="bold")
        self.fonts["summary"].configure(slant="italic")

    def _scaled(self, key):
        return max(7, round(BASE_FONTS[key] * self._scale))

    def _apply_fonts(self):
        for key, font in self.fonts.items():
            font.configure(size=self._scaled(key))
        s = ttk.Style(self)
        s.configure("Treeview", rowheight=max(22, round(30 * self._scale)),
                    font=self.fonts["tree"])
        s.configure("Treeview.Heading", font=self.fonts["heading"])

    def _on_resize(self, event):
        if event.widget is not self:
            return
        if self._resize_job:
            self.after_cancel(self._resize_job)
        self._resize_job = self.after(140, self._do_resize)

    def _do_resize(self):
        w, h = self.winfo_width(), self.winfo_height()
        self._scale = max(0.65, min(w / BASE_W, h / BASE_H, 2.5))
        self._apply_fonts()
        self._refresh_chart()

    # ── UI shell ──────────────────────────────────────────────────────────────

    def _build_ui(self):
        # ── Header bar ──
        hdr = tk.Frame(self, bg=BG, pady=12, padx=24)
        hdr.pack(fill="x")
        self.title_label = tk.Label(hdr, text="Transaction Viewer",
                 font=self.fonts["title"], bg=BG, fg=TEXT1)
        self.title_label.pack(side="left")
        self.file_label = tk.Label(hdr, text="", font=self.fonts["summary"],
                                   bg=BG, fg=TEXT2)
        self.file_label.pack(side="left", padx=16, pady=(4, 0))

        # ── Open button group: [Open CSV] [▾] ──
        btn_grp = tk.Frame(hdr, bg=BORDER, padx=1, pady=1)
        btn_grp.pack(side="right")
        inner_grp = tk.Frame(btn_grp, bg=BG)
        inner_grp.pack(fill="both", expand=True)

        tk.Button(inner_grp, text="Open CSV", command=self._open_file,
                  bg=ACCENT, fg="white", relief="flat", bd=0,
                  font=self.fonts["btn"], padx=14, pady=6,
                  activebackground="#1D4ED8", activeforeground="white",
                  cursor="hand2").pack(side="left")

        tk.Frame(inner_grp, bg="#1D4ED8", width=1).pack(side="left", fill="y")

        self._recent_arrow = tk.Button(inner_grp, text="▾",
                  command=self._show_recent_menu,
                  bg=ACCENT, fg="white", relief="flat", bd=0,
                  font=self.fonts["btn"], padx=8, pady=6,
                  activebackground="#1D4ED8", activeforeground="white",
                  cursor="hand2")
        self._recent_arrow.pack(side="left")

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

        # ── Tabs ──
        tab_row = tk.Frame(self, bg=BG, padx=24)
        tab_row.pack(fill="x")
        self._tab_btns = {}
        for name, label in [("list", "Transactions"), ("calendar", "Calendar")]:
            b = tk.Button(tab_row, text=label, font=self.fonts["tab"],
                          bg=BG, fg=TEXT2, relief="flat", bd=0,
                          padx=14, pady=10, cursor="hand2",
                          activebackground=BG, activeforeground=ACCENT,
                          command=lambda n=name: self._switch_tab(n))
            b.pack(side="left")
            self._tab_btns[name] = b

        tk.Frame(self, bg=BORDER, height=1).pack(fill="x")

        # ── Content ──
        self._content = tk.Frame(self, bg=BG)
        self._content.pack(fill="both", expand=True)
        self._list_frame = tk.Frame(self._content, bg=BG)
        self._cal_frame  = tk.Frame(self._content, bg=BG)
        self._build_list_tab()
        self._build_calendar_tab()
        self._switch_tab("list")

    def _make_btn(self, parent, text, cmd, style="primary"):
        bg = ACCENT if style == "primary" else SURFACE2
        fg = "white" if style == "primary" else TEXT1
        abg = "#1D4ED8" if style == "primary" else BORDER
        return tk.Button(parent, text=text, command=cmd,
                         bg=bg, fg=fg, relief="flat", bd=0,
                         font=self.fonts["btn"], padx=16, pady=6,
                         activebackground=abg, activeforeground=fg,
                         cursor="hand2")

    def _switch_tab(self, name):
        self._current_tab = name
        for n, btn in self._tab_btns.items():
            active = n == name
            btn.configure(fg=ACCENT if active else TEXT2,
                          font=self.fonts["tab_bold"] if active else self.fonts["tab"])
        if name == "list":
            self._cal_frame.pack_forget()
            self._list_frame.pack(fill="both", expand=True)
        else:
            self._list_frame.pack_forget()
            self._cal_frame.pack(fill="both", expand=True)
            self._render_calendar()

    # ── List tab ─────────────────────────────────────────────────────────────

    def _build_list_tab(self):
        # ── Filter bar ──
        fbar = tk.Frame(self._list_frame, bg=SURFACE, pady=10, padx=24)
        fbar.pack(fill="x")

        self.month_var  = tk.StringVar(value="All")
        self.cat_var    = tk.StringVar(value="All")
        self.search_var = tk.StringVar()

        groups = tk.Frame(fbar, bg=SURFACE)
        groups.pack(side="left", fill="x", expand=True)

        def _grp(parent, label):
            f = tk.Frame(parent, bg=SURFACE)
            f.pack(side="left", padx=(0, 16))
            tk.Label(f, text=label, bg=SURFACE, fg=TEXT2,
                     font=("Helvetica", 8)).pack(anchor="w", pady=(0, 3))
            return f

        # Month dropdown
        g1 = _grp(groups, "MONTH")
        self.month_menu = DropDown(g1, self.month_var, ["All"],
                                   font=self.fonts["entry"], width=11,
                                   on_change=self._apply_filter)
        self.month_menu.pack()

        # Category dropdown
        g2 = _grp(groups, "CATEGORY")
        self.cat_menu = DropDown(g2, self.cat_var, ["All"],
                                 font=self.fonts["entry"], width=14,
                                 on_change=self._apply_filter)
        self.cat_menu.pack()

        # Search
        g3 = _grp(groups, "SEARCH")
        self.search_var.trace_add("write", lambda *_: self._apply_filter())
        FocusEntry(g3, textvariable=self.search_var,
                   font=self.fonts["entry"], width=20).pack()

        # Summary chip
        self.summary_label = tk.Label(fbar, text="", bg=SURFACE2,
                                      fg=TEXT2, font=self.fonts["summary"],
                                      padx=10, pady=4)
        self.summary_label.pack(side="right", anchor="s", pady=(14, 0))

        # ── Paned split: table ↔ chart ──
        pane = ttk.PanedWindow(self._list_frame, orient="horizontal")
        pane.pack(fill="both", expand=True, padx=16, pady=(0, 12))

        # Left pane — table
        table_host = tk.Frame(pane, bg=BG)
        pane.add(table_host, weight=3)

        cols = ("date", "description", "category", "debit", "credit")
        self.tree = ttk.Treeview(table_host, columns=cols,
                                  show="headings", selectmode="browse")
        self.col_labels = {
            "date": "Date",
            "description": "Description",
            "category": "Category",
            "debit": "Debit",
            "credit": "Credit",
        }
        col_cfg = {
            "date":        ("Date",        145, 100, "w"),
            "description": ("Description", 260, 120, "w"),
            "category":    ("Category",    150, 80,  "w"),
            "debit":       ("Debit",        90, 50,  "e"),
            "credit":      ("Credit",       90, 50,  "e"),
        }
        for col, (lbl, w, minw, anc) in col_cfg.items():
            self.tree.heading(col, text=lbl,
                              command=lambda c=col: self._sort_column(c))
            self.tree.column(col, width=w, minwidth=minw,
                             anchor=anc, stretch=True)
        self.tree.tag_configure("even", background=BG)
        self.tree.tag_configure("odd",  background=SURFACE)

        vsb = ttk.Scrollbar(table_host, orient="vertical",
                             command=self._tree_yscroll,
                             style="Vertical.TScrollbar")
        vsb.pack(side="right", fill="y")
        self.tree.configure(yscrollcommand=vsb.set)

        # 6px color bar — sits to the left of the treeview, never intercepts events
        self._bar = tk.Canvas(table_host, width=6, highlightthickness=0,
                              bd=0, bg=BG)
        self._bar.pack(side="left", fill="y")
        self.tree.pack(side="left", fill="both", expand=True)

        self.tree.bind("<MouseWheel>",
                       lambda e: self.after(0, self._redraw_bar))
        self.tree.bind("<Configure>",
                       lambda e: self.after(50, self._redraw_bar))

        # Right pane — chart
        chart_host = tk.Frame(pane, bg=BG)
        pane.add(chart_host, weight=1)

        # Chart header with title
        chdr = tk.Frame(chart_host, bg=BG, pady=8, padx=4)
        chdr.pack(fill="x")
        tk.Label(chdr, text="By Category", font=self.fonts["chart_title"],
                 bg=BG, fg=TEXT1, anchor="w").pack(side="left")

        self.fig, self.ax = plt.subplots(figsize=(3.2, 3.2), dpi=95)
        self.fig.patch.set_facecolor(BG)
        self.canvas = FigureCanvasTkAgg(self.fig, master=chart_host)
        self.canvas.get_tk_widget().pack(fill="both", expand=True)
        self.canvas.mpl_connect("motion_notify_event", self._on_pie_hover)
        self.canvas.mpl_connect("axes_leave_event",    self._on_pie_leave)
        self.canvas.mpl_connect("button_press_event",  self._on_pie_click)

        legend_scroll = tk.Frame(chart_host, bg=BG)
        legend_scroll.pack(fill="x", padx=4, pady=(4, 8))
        self.legend_frame = legend_scroll

    # ── Calendar tab ─────────────────────────────────────────────────────────

    def _build_calendar_tab(self):
        nav = tk.Frame(self._cal_frame, bg=BG, pady=12, padx=24)
        nav.pack(fill="x")
        tk.Button(nav, text="‹", font=self.fonts["cal_nav"],
                  bg=SURFACE2, fg=TEXT1, relief="flat", bd=0,
                  padx=10, pady=4, cursor="hand2",
                  activebackground=BORDER,
                  command=self._cal_prev).pack(side="left")
        self.cal_title = tk.Label(nav, text="", font=self.fonts["cal_month"],
                                   bg=BG, fg=TEXT1, width=14)
        self.cal_title.pack(side="left", padx=10)
        tk.Button(nav, text="›", font=self.fonts["cal_nav"],
                  bg=SURFACE2, fg=TEXT1, relief="flat", bd=0,
                  padx=10, pady=4, cursor="hand2",
                  activebackground=BORDER,
                  command=self._cal_next).pack(side="left")
        tk.Frame(self._cal_frame, bg=BORDER, height=1).pack(fill="x")

        # ── Paned split: grid ↔ detail ──
        self._cal_pane = ttk.PanedWindow(self._cal_frame, orient="horizontal")
        self._cal_pane.pack(fill="both", expand=True, padx=16, pady=12)

        self.cal_grid = tk.Frame(self._cal_pane, bg=BG)
        self._cal_pane.add(self.cal_grid, weight=3)

        self.cal_detail_host = tk.Frame(self._cal_pane, bg=BG)
        self._cal_pane.add(self.cal_detail_host, weight=1)

        self.cal_detail = tk.Frame(self.cal_detail_host, bg=BG)
        self.cal_detail.pack(fill="both", expand=True, padx=8)
        self._cal_detail_placeholder()

    def _cal_detail_placeholder(self):
        for w in self.cal_detail.winfo_children():
            w.destroy()
        tk.Label(self.cal_detail, text="Select a day to see details",
                 font=self.fonts["label"], bg=BG, fg=TEXT2).pack(expand=True)

    def _render_calendar(self):
        for w in self.cal_grid.winfo_children():
            w.destroy()

        self.cal_title.config(
            text=datetime(self._cal_year, self._cal_month, 1).strftime("%B %Y"))

        daily_amt  = defaultdict(float)
        daily_cats = defaultdict(set)
        for row in self.all_rows:
            debit = row.get("Debit", "").strip()
            cat   = (row.get("Category") or "").strip()
            try:
                d = datetime.strptime(row["Transaction Date"], "%Y-%m-%d")
                if d.year == self._cal_year and d.month == self._cal_month:
                    if debit:
                        daily_amt[d.day] += float(debit)
                    if cat and cat != "Payment/Credit":
                        daily_cats[d.day].add(cat)
            except (ValueError, KeyError):
                pass

        max_spend = max(daily_amt.values(), default=0)

        for c, h in enumerate(["Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat"]):
            tk.Label(self.cal_grid, text=h, font=self.fonts["cal_dow"],
                     bg=BG, fg=TEXT2, pady=4).grid(
                row=0, column=c, sticky="nsew", padx=1)

        weeks = calendar.monthcalendar(self._cal_year, self._cal_month)
        for r, week in enumerate(weeks):
            week_sun = [week[6]] + week[:6]
            self.cal_grid.rowconfigure(r + 1, weight=1)
            for c, day in enumerate(week_sun):
                self.cal_grid.columnconfigure(c, weight=1)
                bg = _heat(daily_amt.get(day, 0), max_spend) if day else SURFACE
                cell = tk.Frame(self.cal_grid, bg=bg,
                                highlightbackground=BORDER, highlightthickness=1)
                cell.grid(row=r + 1, column=c, sticky="nsew", padx=1, pady=1)
                if not day:
                    continue

                is_today = (datetime.now().date() ==
                            datetime(self._cal_year, self._cal_month, day).date())

                top = tk.Frame(cell, bg=bg)
                top.pack(fill="x")

                day_lbl = tk.Label(top, text=str(day), font=self.fonts["cal_day"],
                                   bg=ACCENT if is_today else bg,
                                   fg="white" if is_today else TEXT1,
                                   padx=5, pady=3, anchor="nw")
                day_lbl.pack(side="left")

                if day in daily_amt:
                    tk.Label(top, text=f"${daily_amt[day]:.0f}",
                             font=self.fonts["cal_amount"],
                             bg=bg, fg=DEBIT_C, padx=4).pack(side="right")

                if day in daily_cats:
                    dot_row = tk.Frame(cell, bg=bg)
                    dot_row.pack(fill="x", padx=4, pady=(0, 4))
                    for cat in sorted(daily_cats[day]):
                        dot = tk.Label(dot_row, bg=_cat_color(cat),
                                       width=1, relief="flat", cursor="hand2")
                        dot.pack(side="left", padx=1, ipadx=4, ipady=3)
                        _make_tooltip(dot, cat)

                for widget in self._iter_children(cell):
                    widget.bind("<Button-1>", lambda e, d=day: self._cal_select(d))
                    if str(widget.cget("cursor")) != "hand2":
                        widget.configure(cursor="hand2")

    def _iter_children(self, widget):
        yield widget
        for child in widget.winfo_children():
            yield from self._iter_children(child)

    def _cal_select(self, day):
        for w in self.cal_detail.winfo_children():
            w.destroy()

        target   = datetime(self._cal_year, self._cal_month, day).date()
        date_str = target.strftime("%Y-%m-%d")
        rows     = [r for r in self.all_rows if r.get("Transaction Date") == date_str]

        # Date heading
        tk.Label(self.cal_detail,
                 text=target.strftime("%B %-d, %Y") if os.name != "nt"
                      else target.strftime("%B %d, %Y").replace(" 0", " "),
                 font=self.fonts["cal_detail_title"], bg=BG, fg=TEXT1,
                 anchor="w").pack(fill="x", pady=(0, 10))

        if not rows:
            tk.Label(self.cal_detail, text="No transactions",
                     font=self.fonts["label"], bg=BG, fg=TEXT2).pack()
            return

        # Scrollable area for detail entries
        total = 0.0
        for row in rows:
            debit  = row.get("Debit",  "").strip()
            credit = row.get("Credit", "").strip()

            card = tk.Frame(self.cal_detail, bg=SURFACE,
                            highlightbackground=BORDER, highlightthickness=1)
            card.pack(fill="x", pady=3)

            # Category color bar on left
            cat   = (row.get("Category") or "").strip()
            color = _cat_color(cat) if cat else BORDER
            tk.Frame(card, bg=color, width=3).pack(side="left", fill="y")

            inner = tk.Frame(card, bg=SURFACE, padx=8, pady=6)
            inner.pack(fill="both", expand=True, side="left")

            desc_row = tk.Frame(inner, bg=SURFACE)
            desc_row.pack(fill="x")
            tk.Label(desc_row, text=row.get("Description", ""),
                     font=self.fonts["label"], bg=SURFACE, fg=TEXT1,
                     anchor="w", wraplength=180).pack(side="left")
            amt  = f"−${float(debit):.2f}"  if debit  else f"+${float(credit):.2f}"
            aclr = DEBIT_C if debit else CREDIT_C
            tk.Label(desc_row, text=amt, font=self.fonts["label"],
                     bg=SURFACE, fg=aclr).pack(side="right")

            tk.Label(inner, text=cat, font=self.fonts["summary"],
                     bg=SURFACE, fg=TEXT2, anchor="w").pack(fill="x")

            if debit:
                total += float(debit)

        if total:
            tot_row = tk.Frame(self.cal_detail, bg=BG, pady=8)
            tot_row.pack(fill="x")
            tk.Label(tot_row, text="Day total", font=self.fonts["summary"],
                     bg=BG, fg=TEXT2).pack(side="left")
            tk.Label(tot_row, text=f"${total:.2f}",
                     font=self.fonts["chart_title"], bg=BG, fg=DEBIT_C).pack(side="right")

    def _cal_prev(self):
        step = 4 if self._cal_multi else 1
        for _ in range(step):
            if self._cal_month == 1:
                self._cal_month, self._cal_year = 12, self._cal_year - 1
            else:
                self._cal_month -= 1
        self._render_calendar()
        self._cal_detail_placeholder()

    def _cal_next(self):
        step = 4 if self._cal_multi else 1
        for _ in range(step):
            if self._cal_month == 12:
                self._cal_month, self._cal_year = 1, self._cal_year + 1
            else:
                self._cal_month += 1
        self._render_calendar()
        self._cal_detail_placeholder()

    # ── Data ─────────────────────────────────────────────────────────────────

    def _load_csv(self, path):
        if not os.path.exists(path):
            return
        self.all_rows = []
        with open(path, newline="", encoding="utf-8-sig") as f:
            for row in csv.DictReader(f):
                self.all_rows.append(row)

        _add_recent(path)

        filename = os.path.basename(path)
        stem = os.path.splitext(filename)[0]
        if hasattr(self, 'title_label'):
            self.title_label.config(text=stem)
        if hasattr(self, 'file_label'):
            self.file_label.config(text="")

        categories = sorted({r["Category"] for r in self.all_rows if r["Category"]})
        self.cat_menu.set_values(["All"] + categories)
        self.cat_var.set("All")

        months_seen, dates = set(), []
        for r in self.all_rows:
            try:
                d = datetime.strptime(r["Transaction Date"], "%Y-%m-%d")
                months_seen.add((d.year, d.month))
                dates.append(d)
            except (ValueError, KeyError):
                pass
        self._month_map = {
            datetime(y, m, 1).strftime("%b %Y"): f"{y}-{m:02d}"
            for y, m in sorted(months_seen)
        }
        self.month_menu.set_values(["All"] + list(self._month_map.keys()))
        self.month_var.set("All")

        if dates:
            latest = max(dates)
            self._cal_year, self._cal_month = latest.year, latest.month

        self._apply_filter()

    def _open_file(self):
        path = filedialog.askopenfilename(
            title="Open Transaction CSV",
            filetypes=[("CSV files", "*.csv"), ("All files", "*.*")],
        )
        if path:
            self._load_csv(path)

    def _show_recent_menu(self):
        recent = [p for p in _settings_load().get("recent_files", [])
                  if os.path.exists(p)]
        if not recent:
            return

        popup = tk.Toplevel(self)
        popup.wm_overrideredirect(True)
        popup.configure(bg=BORDER)
        popup.lift()

        frame = tk.Frame(popup, bg=BG)
        frame.pack(fill="both", expand=True, padx=1, pady=1)

        for path in recent:
            label = os.path.basename(path)
            row = tk.Frame(frame, bg=BG, cursor="hand2")
            row.pack(fill="x")

            lbl = tk.Label(row, text=label, font=self.fonts["entry"],
                           bg=BG, fg=TEXT1, anchor="w", padx=12, pady=7)
            lbl.pack(side="left", fill="x", expand=True)

            tip_text = path
            _make_tooltip(lbl, tip_text)

            def _pick(p=path):
                popup.destroy()
                self._load_csv(p)

            for w in (row, lbl):
                w.bind("<Button-1>", lambda e, fn=_pick: fn())
                w.bind("<Enter>", lambda e, r=row, l=lbl:
                       [r.configure(bg=ACCENT_LT), l.configure(bg=ACCENT_LT)])
                w.bind("<Leave>", lambda e, r=row, l=lbl:
                       [r.configure(bg=BG), l.configure(bg=BG)])

        # Position below the arrow button
        btn = self._recent_arrow
        x = btn.winfo_rootx() + btn.winfo_width()
        y = btn.winfo_rooty() + btn.winfo_height()
        pw = max(320, max(len(os.path.basename(p)) for p in recent) * 8)
        ph = len(recent) * 34 + 2
        popup.wm_geometry(f"{pw}x{ph}+{x - pw}+{y}")
        popup.bind("<FocusOut>", lambda e: self.after(100, lambda:
                   popup.destroy() if popup.winfo_exists() else None))
        self.after(10, popup.focus_set)

    def _apply_filter(self):
        cat       = self.cat_var.get()
        query     = self.search_var.get().lower()
        month_lbl = self.month_var.get()

        # 1. Update Month dropdown values dynamically based on selected category & search query
        months_seen = set()
        for r in self.all_rows:
            row_cat = r.get("Category", "")
            row_desc = r.get("Description", "").lower()
            row_date = r.get("Transaction Date", "")
            
            match_cat = (cat == "All" or row_cat == cat)
            match_query = (not query 
                           or query in row_desc 
                           or query in row_cat.lower() 
                           or query in row_date.lower())
            
            if match_cat and match_query:
                try:
                    d = datetime.strptime(row_date, "%Y-%m-%d")
                    months_seen.add((d.year, d.month))
                except (ValueError, KeyError):
                    pass
        
        available_months = [datetime(y, m, 1).strftime("%b %Y") for y, m in sorted(months_seen)]
        self.month_menu.set_values(["All"] + available_months)
        if month_lbl != "All" and month_lbl not in available_months:
            self.month_var.set("All")
            month_lbl = "All"

        # 2. Update Category dropdown values dynamically based on selected month & search query
        month_pfx = self._month_map.get(month_lbl) if month_lbl != "All" else None
        cats_seen = set()
        for r in self.all_rows:
            row_cat = r.get("Category", "")
            row_desc = r.get("Description", "").lower()
            row_date = r.get("Transaction Date", "")
            
            match_month = (not month_pfx or row_date.startswith(month_pfx))
            match_query = (not query 
                           or query in row_desc 
                           or query in row_cat.lower() 
                           or query in row_date.lower())
            
            if match_month and match_query:
                if row_cat:
                    cats_seen.add(row_cat)

        available_cats = sorted(cats_seen)
        self.cat_menu.set_values(["All"] + available_cats)
        if cat != "All" and cat not in available_cats:
            self.cat_var.set("All")
            cat = "All"

        # Recalculate month prefix with final selection
        month_pfx = self._month_map.get(month_lbl) if month_lbl != "All" else None

        self.filtered_rows = [
            r for r in self.all_rows
            if (cat == "All" or r["Category"] == cat)
            and (not month_pfx or r.get("Transaction Date", "").startswith(month_pfx))
            and (not query
                 or query in r["Description"].lower()
                 or query in r["Category"].lower()
                 or query in r["Transaction Date"].lower())
        ]
        self._refresh_list()
        self._refresh_chart()

    def _tree_yscroll(self, *args):
        self.tree.yview(*args)
        self.after(0, self._redraw_bar)

    def _redraw_bar(self):
        self._bar.delete("all")

        # Gray cap matching the treeview heading background
        children = self.tree.get_children()
        heading_h = 0
        if children:
            for iid in children:
                bb = self.tree.bbox(iid)
                if bb:
                    heading_h = bb[1]  # y of first visible row = heading height
                    break
        if heading_h > 0:
            self._bar.create_rectangle(0, 0, 6, heading_h,
                                       fill=SURFACE, outline="")

        # Row color stripes
        for iid, color in self._row_colors.items():
            bbox = self.tree.bbox(iid)
            if bbox:
                x, y, w, h = bbox
                self._bar.create_rectangle(0, y, 6, y + h,
                                           fill=color, outline="")

    def _refresh_list(self):
        self.tree.delete(*self.tree.get_children())
        self._row_colors = {}
        total = 0.0
        for i, row in enumerate(self.filtered_rows):
            debit  = row.get("Debit",  "").strip()
            credit = row.get("Credit", "").strip()
            cat    = (row.get("Category") or "").strip()
            color  = _cat_color(cat) if cat else BORDER

            iid = self.tree.insert("", "end", values=(
                (datetime.strptime(row.get("Transaction Date", ""), "%Y-%m-%d")
                 .strftime("%a  %Y-%m-%d")
                 if row.get("Transaction Date") else ""),
                row.get("Description", ""),
                cat,
                f"{float(debit):.2f}"  if debit  else "",
                f"{float(credit):.2f}" if credit else "",
            ), tags=("even" if i % 2 == 0 else "odd",))
            self._row_colors[iid] = color
            if debit:
                total += float(debit)
        n = len(self.filtered_rows)
        self.summary_label.config(
            text=f"  {n} row{'s' if n != 1 else ''}  ·  ${total:,.2f}  ")
        self.after(50, self._redraw_bar)

    # ── Pie chart ─────────────────────────────────────────────────────────────

    def _refresh_chart(self):
        self.ax.clear()
        self._wedges = []; self._wedge_data = []
        self._hovered_idx = -1; self._tooltip_ann = None

        totals = defaultdict(float)
        for row in self.filtered_rows:
            debit = row.get("Debit", "").strip()
            cat   = (row.get("Category") or "Other").strip()
            if debit:
                totals[cat] += float(debit)
        totals.pop("Payment/Credit", None)

        if not totals:
            self.ax.text(0.5, 0.5, "No data", ha="center", va="center",
                         transform=self.ax.transAxes,
                         fontsize=self._scaled("label"), color=TEXT2)
            self.canvas.draw()
            self._refresh_legend({})
            return

        total_amt = sum(totals.values())
        # Sort largest → smallest so the pie and legend both read naturally
        sorted_items = sorted(totals.items(), key=lambda x: -x[1])
        labels = [x[0] for x in sorted_items]
        values = [x[1] for x in sorted_items]
        colors = [_cat_color(l) for l in labels]
        pct_fs = max(6, round(8 * self._scale))

        wedges, _, autotexts = self.ax.pie(
            values, labels=None, colors=colors,
            autopct=lambda p: f"{p:.0f}%" if p > 5 else "",
            startangle=90, pctdistance=0.72,
            wedgeprops=dict(linewidth=1.5, edgecolor="white"),
        )
        for at in autotexts:
            at.set_fontsize(pct_fs)
            at.set_color("white")
            at.set_fontweight("bold")

        self._wedges = wedges
        self._wedge_data = [(labels[i], values[i], values[i] / total_amt * 100)
                            for i in range(len(labels))]

        self._tooltip_ann = self.ax.annotate(
            "", xy=(0, 0), xytext=(0, 0),
            fontsize=max(7, round(8.5 * self._scale)),
            bbox=dict(boxstyle="round,pad=0.5", fc="white",
                      ec=BORDER, alpha=0.97, linewidth=0.8),
            ha="center", va="center", zorder=10,
        )
        self._tooltip_ann.set_visible(False)
        self.ax.set_facecolor(BG)
        self.fig.tight_layout(pad=0.3)
        self.canvas.draw()
        self._refresh_legend(dict(zip(labels, values)))

    def _on_pie_hover(self, event):
        if event.inaxes != self.ax or not self._wedges or not self._tooltip_ann:
            return
        hit = next((i for i, w in enumerate(self._wedges) if w.contains(event)[0]), -1)
        if hit == self._hovered_idx:
            return
        if 0 <= self._hovered_idx < len(self._wedges):
            self._wedges[self._hovered_idx].set_radius(1.0)
            self._wedges[self._hovered_idx].set_linewidth(1.5)
        self._hovered_idx = hit
        if hit >= 0:
            w = self._wedges[hit]
            w.set_radius(1.07); w.set_linewidth(2.5)
            label, amount, pct = self._wedge_data[hit]
            self._tooltip_ann.set_text(f"{label}\n${amount:,.2f}  ({pct:.1f}%)\nClick to filter")
            theta = math.radians((w.theta1 + w.theta2) / 2)
            self._tooltip_ann.set_position(
                (0.5 * math.cos(theta), 0.5 * math.sin(theta)))
            self._tooltip_ann.set_visible(True)
            self.canvas.get_tk_widget().configure(cursor="hand2")
        else:
            self._tooltip_ann.set_visible(False)
            self.canvas.get_tk_widget().configure(cursor="")
        self.canvas.draw_idle()

    def _on_pie_leave(self, event):
        if 0 <= self._hovered_idx < len(self._wedges):
            self._wedges[self._hovered_idx].set_radius(1.0)
            self._wedges[self._hovered_idx].set_linewidth(1.5)
        self._hovered_idx = -1
        if self._tooltip_ann:
            self._tooltip_ann.set_visible(False)
        self.canvas.draw_idle()

    def _on_pie_click(self, event):
        if not self._wedges:
            return
        hit = next((i for i, w in enumerate(self._wedges) if w.contains(event)[0]), -1)
        if hit >= 0:
            label = self._wedge_data[hit][0]
            self.cat_var.set(label)
        else:
            self.cat_var.set("All")
        self._apply_filter()

    def _refresh_legend(self, data):
        for w in self.legend_frame.winfo_children():
            w.destroy()
        fs = self._scaled("legend")
        for label, amount in sorted(data.items(), key=lambda x: -x[1]):
            row = tk.Frame(self.legend_frame, bg=BG, pady=2)
            row.pack(fill="x")
            tk.Label(row, bg=_cat_color(label), width=2, height=1,
                     relief="flat").pack(side="left", padx=(0, 6))
            tk.Label(row, text=label, font=("Helvetica", fs),
                     bg=BG, fg=TEXT1, anchor="w").pack(side="left")
            tk.Label(row, text=f"${amount:,.2f}",
                     font=("Helvetica", fs, "bold"),
                     bg=BG, fg=TEXT2).pack(side="right")

    # ── Sorting ───────────────────────────────────────────────────────────────

    _sort_state: dict = {}

    def _sort_column(self, col):
        if col == "color":
            return  # color stripe column is not sortable
        rev = self._sort_state.get(col, False)
        self._sort_state[col] = not rev
        key_map = {"date": "Transaction Date", "description": "Description",
                   "category": "Category", "debit": "Debit", "credit": "Credit"}
        def key(row):
            v = row.get(key_map[col], "")
            try:
                return float(v) if v else 0.0
            except ValueError:
                return v.lower()
        self.filtered_rows.sort(key=key, reverse=rev)

        # Update column headings with sort indicators
        for c in self.col_labels:
            base_lbl = self.col_labels[c]
            if c == col:
                indicator = "  ▼" if rev else "  ▲"
                self.tree.heading(c, text=base_lbl + indicator)
            else:
                self.tree.heading(c, text=base_lbl)

        self._refresh_list()


if __name__ == "__main__":
    app = TransactionViewer()
    # Let Python process signals (e.g. Ctrl+C) every 200ms
    def _check_signals():
        app.after(200, _check_signals)
    app.after(200, _check_signals)
    try:
        app.mainloop()
    except KeyboardInterrupt:
        app.destroy()
