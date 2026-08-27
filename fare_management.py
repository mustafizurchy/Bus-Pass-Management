# =========================================
#  fare_management.py
#  Admin GUI for viewing and editing the
#  fare rules table (pass types, durations,
#  per-km rates) used for pricing.
# =========================================

import tkinter as tk
import tkinter.messagebox as mb
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from db_connection import run_query


def get_all_fares():
    """Return all fare rules sorted by duration."""
    return run_query("SELECT * FROM fare_rules ORDER BY duration_days", fetch=True)


def get_fare_by_type(pass_type):
    """Look up a single fare rule by its pass_type name."""
    rows = run_query("SELECT * FROM fare_rules WHERE pass_type = ?", (pass_type,), fetch=True)
    return rows[0] if rows else None


def update_fare(fare_id, duration_days, fare_amount, per_km_rate):
    """Update an existing fare rule's duration, amount, and per-km rate."""
    run_query(
        "UPDATE fare_rules SET duration_days=?, fare_amount=?, per_km_rate=? WHERE fare_id=?",
        (duration_days, fare_amount, per_km_rate, fare_id)
    )


class FareManagement(tk.Frame):
    """Admin screen showing all fare rules with inline editing."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, bg="white", **kwargs)
        self._build()

    def _build(self):
        tk.Label(self, text="Fare Management", bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=20, pady=(20, 4))
        tk.Label(self, text="Edit fare rules for each pass type and per-km ticket rates.",
                 bg="white", fg="gray").pack(anchor=W, padx=20, pady=(0, 14))

        # ── Table ──────────────────────────────
        fr = tk.Frame(self, bg="white")
        fr.pack(fill=BOTH, expand=True, padx=20)

        cols   = ("Pass Type", "Duration (days)", "Fare Amount (₹)", "Per KM Rate (₹)")
        widths = (140, 140, 160, 160)

        self._tree = ttk.Treeview(fr, columns=cols, show="headings",
                                  bootstyle=INFO, height=7)
        for col, w in zip(cols, widths):
            self._tree.heading(col, text=col)
            self._tree.column(col, width=w, anchor=CENTER)

        vsb = ttk.Scrollbar(fr, orient=VERTICAL, command=self._tree.yview)
        self._tree.configure(yscrollcommand=vsb.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        fr.rowconfigure(0, weight=1)
        fr.columnconfigure(0, weight=1)

        self._tree.bind("<Double-1>", lambda e: self._edit_selected())

        # ── Buttons ────────────────────────────
        bf = tk.Frame(self, bg="white")
        bf.pack(fill=X, padx=20, pady=12)

        ttk.Button(bf, text="✏  Edit Selected Fare",
                   bootstyle=WARNING,
                   command=self._edit_selected).pack(side=LEFT, padx=(0, 8))

        ttk.Button(bf, text="Refresh",
                   bootstyle=SECONDARY,
                   command=self._load).pack(side=LEFT)

        tk.Label(bf,
                 text="Double-click a row to edit",
                 bg="white", fg="gray",
                 font=("Segoe UI", 9)).pack(side=RIGHT)

        self._load()

    def _load(self):
        for row in self._tree.get_children():
            self._tree.delete(row)
        for f in get_all_fares():
            self._tree.insert("", END, iid=str(f["fare_id"]), values=(
                f["pass_type"],
                f["duration_days"],
                f"₹{f['fare_amount']}",
                f"₹{f['per_km_rate']}" if f["per_km_rate"] else "—"
            ))

    def _edit_selected(self):
        sel = self._tree.selection()
        if not sel:
            mb.showwarning("No Selection", "Please select a fare rule to edit.")
            return
        fare_id = int(sel[0])
        rows = run_query("SELECT * FROM fare_rules WHERE fare_id=?", (fare_id,), fetch=True)
        if not rows:
            return
        FareEditDialog(self, rows[0], on_save=self._load)


class FareEditDialog(tk.Toplevel):

    def __init__(self, parent, fare, on_save):
        super().__init__(parent)
        self.title(f"Edit Fare — {fare['pass_type']}")
        self.geometry("360x280")
        self.resizable(False, False)
        self.grab_set()

        self._fare    = fare
        self._on_save = on_save
        self._build()

    def _build(self):
        # Scrollable wrapper
        _canvas = tk.Canvas(self, highlightthickness=0)
        _sb = ttk.Scrollbar(self, orient="vertical", command=_canvas.yview)
        _inner = tk.Frame(_canvas)

        _inner.bind("<Configure>", lambda e: _canvas.configure(scrollregion=_canvas.bbox("all")))
        _canvas.create_window((0, 0), window=_inner, anchor="nw")
        _canvas.configure(yscrollcommand=_sb.set)

        _canvas.pack(side="left", fill="both", expand=True)
        _sb.pack(side="right", fill="y")

        def _mw(event):
            try: _canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except: pass
        _canvas.bind_all("<MouseWheel>", _mw)
        self.bind("<Destroy>", lambda e: _canvas.unbind_all("<MouseWheel>") if e.widget == self else None)

        def _resize(event):
            _canvas.itemconfig(_canvas.find_withtag("all")[0], width=event.width)
        _canvas.bind("<Configure>", _resize)

        tk.Label(_inner, text=f"Pass Type:  {self._fare['pass_type']}",
                 font=("Segoe UI", 11, "bold")).pack(pady=(20, 12))

        form = tk.Frame(_inner)
        form.pack(padx=30, fill=X)

        self._dur   = tk.StringVar(value=str(self._fare["duration_days"]))
        self._fare_ = tk.StringVar(value=str(self._fare["fare_amount"]))
        self._km    = tk.StringVar(value=str(self._fare["per_km_rate"] or ""))

        for label, var in [
            ("Duration (days) *",  self._dur),
            ("Fare Amount (₹) *",  self._fare_),
            ("Per KM Rate (₹)",    self._km),
        ]:
            row = tk.Frame(form)
            row.pack(fill=X, pady=5)
            tk.Label(row, text=label, width=20, anchor=W).pack(side=LEFT)
            ttk.Entry(row, textvariable=var, width=16).pack(side=LEFT)

        tk.Label(_inner, text="* required", fg="gray",
                 font=("Segoe UI", 8)).pack(pady=(4, 0))

        bf = tk.Frame(_inner)
        bf.pack(pady=14)
        ttk.Button(bf, text="Cancel",
                   bootstyle=SECONDARY,
                   command=self.destroy).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="Save",
                   bootstyle=SUCCESS,
                   command=self._save).pack(side=LEFT)

    def _save(self):
        try:
            dur  = int(self._dur.get())
            fare = float(self._fare_.get())
            km   = float(self._km.get()) if self._km.get().strip() else None
            if dur <= 0 or fare <= 0 or (km is not None and km <= 0):
                raise ValueError
        except ValueError:
            mb.showerror("Invalid Input", "Duration and fare must be positive numbers.", parent=self)
            return

        update_fare(self._fare["fare_id"], dur, fare, km)
        mb.showinfo("Saved", "Fare rule updated successfully.", parent=self)
        self._on_save()
        self.destroy()
