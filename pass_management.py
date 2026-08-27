# =========================================
#  pass_management.py
#  Admin GUI for managing bus passes:
#  issue new passes, renew expired ones,
#  revoke active passes, and print PDFs.
# =========================================

import tkinter as tk
import os
import tkinter.messagebox as mb
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from db_connection import run_query, run_transaction
import datetime
import random
import string


# ── Helpers ──────────────────────────────

def gen_pass_code():
    """Generate a unique pass code like BP-A3K9X2."""
    s = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"BP-{s}"

def gen_txn_ref():
    """Generate a unique transaction reference like TXN-20260412-A3K9X2."""
    d = datetime.date.today().strftime("%Y%m%d")
    s = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"TXN-{d}-{s}"

def get_all_passes():
    return run_query("""
        SELECT p.pass_id, p.pass_code, u.full_name, u.mobile,
               COALESCE(r.route_number,'All Routes') AS route,
               p.pass_type, p.issue_date, p.expiry_date,
               p.fare_paid, p.status
        FROM passes p
        JOIN users u ON p.user_id = u.user_id
        LEFT JOIN routes r ON p.route_id = r.route_id
        ORDER BY p.created_at DESC
    """, fetch=True)

def get_commuters():
    return run_query(
        "SELECT user_id, full_name, mobile FROM users WHERE role='commuter' ORDER BY full_name",
        fetch=True
    )

def get_routes():
    return run_query("SELECT route_id, route_number, route_name FROM routes ORDER BY route_number", fetch=True)

def get_fares():
    return run_query("SELECT * FROM fare_rules ORDER BY duration_days", fetch=True)

def get_active_pass(user_id):
    rows = run_query(
        "SELECT * FROM passes WHERE user_id=? AND status='Active' LIMIT 1",
        (user_id,), fetch=True
    )
    return rows[0] if rows else None


class PassManagement(tk.Frame):
    """Admin screen for managing all bus passes (issue, renew, revoke, print)."""

    def __init__(self, parent, current_user=None, **kwargs):
        super().__init__(parent, bg="white", **kwargs)
        self._current_user = current_user
        self._build()

    def _build(self):
        tk.Label(self, text="Pass Management", bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=20, pady=(20, 4))

        # ── Top buttons ────────────────────────
        bf = tk.Frame(self, bg="white")
        bf.pack(fill=X, padx=20, pady=(0, 10))

        ttk.Button(bf, text="+ Issue New Pass",
                   bootstyle=PRIMARY,
                   command=self._open_issue).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="🔄 Renew Selected",
                   bootstyle=SUCCESS,
                   command=self._renew).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="✖ Revoke Selected",
                   bootstyle=DANGER,
                   command=self._revoke).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="🖨  Print PDF",
                   bootstyle=INFO,
                   command=self._print_pdf).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="Refresh",
                   bootstyle=SECONDARY,
                   command=self._load).pack(side=LEFT)

        # ── Filter ─────────────────────────────
        ff = tk.Frame(self, bg="white")
        ff.pack(fill=X, padx=20, pady=(0, 8))

        tk.Label(ff, text="Filter:", bg="white").pack(side=LEFT, padx=(0, 6))
        self._filter = tk.StringVar(value="All")
        for val in ("All", "Active", "Expired", "Revoked"):
            ttk.Radiobutton(ff, text=val, variable=self._filter,
                            value=val, bootstyle=INFO,
                            command=self._load).pack(side=LEFT, padx=4)

        # ── Table ──────────────────────────────
        fr = tk.Frame(self, bg="white")
        fr.pack(fill=BOTH, expand=True, padx=20, pady=(0, 20))

        cols   = ("Pass Code", "Commuter", "Mobile", "Route",
                  "Type", "Issue Date", "Expiry Date", "Fare ₹", "Status")
        widths = (110, 140, 110, 90, 90, 100, 100, 80, 80)

        self._tree = ttk.Treeview(fr, columns=cols, show="headings",
                                  bootstyle=INFO, selectmode="browse")
        for col, w in zip(cols, widths):
            self._tree.heading(col, text=col)
            self._tree.column(col, width=w, anchor=CENTER)

        vsb = ttk.Scrollbar(fr, orient=VERTICAL, command=self._tree.yview)
        hsb = ttk.Scrollbar(fr, orient=HORIZONTAL, command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        fr.rowconfigure(0, weight=1)
        fr.columnconfigure(0, weight=1)

        self._load()

    def _print_pdf(self):
        pid = self._selected_pass_id()
        if pid is None:
            return
        try:
            from db_connection import run_query
            from pdf_generator import generate_pass_pdf
            import subprocess, sys

            rows = run_query("""
                SELECT p.*, u.full_name AS commuter_name, u.mobile AS commuter_mobile,
                       COALESCE(r.route_number, 'All Routes') AS route,
                       pay.payment_method
                FROM passes p
                JOIN users u ON p.user_id = u.user_id
                LEFT JOIN routes r ON p.route_id = r.route_id
                LEFT JOIN payments pay ON pay.reference_id = p.pass_id
                    AND pay.transaction_type IN ('Pass','Renewal')
                WHERE p.pass_id = ?
                ORDER BY pay.payment_date DESC LIMIT 1
            """, (pid,), fetch=True)

            if not rows:
                mb.showerror("Error", "Pass not found."); return

            p = rows[0]
            filepath = generate_pass_pdf({
                "pass_code"       : p["pass_code"],
                "commuter_name"   : p["commuter_name"],
                "commuter_mobile" : p["commuter_mobile"],
                "pass_type"       : p["pass_type"],
                "route"           : p["route"],
                "issue_date"      : str(p["issue_date"]),
                "expiry_date"     : str(p["expiry_date"]),
                "fare_paid"       : p["fare_paid"],
                "payment_method"  : p.get("payment_method","Cash"),
                "status"          : p["status"],
            })

            mb.showinfo("PDF Saved", "Pass PDF saved to:\n" + filepath)
            # Auto open the PDF
            if sys.platform == "win32":
                os.startfile(filepath)
            elif sys.platform == "darwin":
                subprocess.call(["open", filepath])
            else:
                subprocess.call(["xdg-open", filepath])

        except Exception as e:
            mb.showerror("PDF Error", str(e))

    def _load(self):
        for row in self._tree.get_children():
            self._tree.delete(row)

        # Auto-expire passes that have passed their expiry date
        try:
            run_query(
                "UPDATE passes SET status='Expired' WHERE status='Active' AND expiry_date < date('now')"
            )
        except Exception:
            pass

        flt = self._filter.get()
        for p in get_all_passes():
            if flt != "All" and p["status"] != flt:
                continue
            tag = p["status"].lower()
            _idate = datetime.datetime.strptime(str(p["issue_date"]), '%Y-%m-%d').strftime('%d-%m-%Y') if p["issue_date"] else "—"
            _edate = datetime.datetime.strptime(str(p["expiry_date"]), '%Y-%m-%d').strftime('%d-%m-%Y') if p["expiry_date"] else "—"
            self._tree.insert("", END, iid=str(p["pass_id"]), tags=(tag,), values=(
                p["pass_code"], p["full_name"], p["mobile"],
                p["route"], p["pass_type"],
                _idate, _edate,
                f"₹{p['fare_paid']}", p["status"]
            ))
        # Color rows by status
        self._tree.tag_configure("active",  background="#d1e7dd", foreground="#0f5132")
        self._tree.tag_configure("expired", background="#f8d7da", foreground="#842029")
        self._tree.tag_configure("revoked", background="#e2e3e5", foreground="#41464b")

    def _selected_pass_id(self):
        sel = self._tree.selection()
        if not sel:
            mb.showwarning("No Selection", "Please select a pass first.")
            return None
        return int(sel[0])

    def _open_issue(self):
        IssuePassDialog(self, on_save=self._load, current_user=self._current_user)

    def _renew(self):
        pid = self._selected_pass_id()
        if pid is None:
            return
        rows = run_query("SELECT * FROM passes WHERE pass_id=?", (pid,), fetch=True)
        if not rows:
            return
        p = rows[0]
        if p["status"] == "Revoked":
            mb.showerror("Cannot Renew", "Revoked passes cannot be renewed.")
            return

        fare_rows = run_query(
            "SELECT * FROM fare_rules WHERE pass_type=?", (p["pass_type"],), fetch=True
        )
        if not fare_rows:
            mb.showerror("Error", "Fare rule not found.")
            return
        fare = fare_rows[0]

        today      = datetime.date.today()
        new_expiry = today + datetime.timedelta(days=fare["duration_days"])

        # Ask admin for payment method
        pay_win = tk.Toplevel(self)
        pay_win.title("Renewal Payment")
        pay_win.geometry("300x150")
        pay_win.resizable(False, False)
        pay_win.grab_set()

        tk.Label(pay_win, text="Payment Method for Renewal",
                 font=("Segoe UI", 10, "bold")).pack(pady=(16, 8))
        pay_var = tk.StringVar(value="Cash")
        ttk.Combobox(pay_win, textvariable=pay_var,
                     values=["Cash", "UPI", "Card"],
                     state="readonly", width=20).pack(pady=(0, 10))

        def confirm_renew():
            run_query(
                "UPDATE passes SET issue_date=?, expiry_date=?, fare_paid=?, status='Active' WHERE pass_id=?",
                (str(today), str(new_expiry), fare["fare_amount"], pid)
            )
            run_query(
                """INSERT INTO payments (txn_reference,user_id,transaction_type,
                   reference_id,amount,payment_method,payment_status)
                   VALUES (?,?,'Renewal',?,?,?,'Success')""",
                (gen_txn_ref(), p["user_id"], pid, fare["fare_amount"], pay_var.get())
            )
            mb.showinfo("Renewed", f"Pass renewed until {new_expiry.strftime('%d-%m-%Y')}.")
            pay_win.destroy()
            self._load()

        bf = tk.Frame(pay_win)
        bf.pack(pady=6)
        ttk.Button(bf, text="Cancel", bootstyle="secondary",
                   command=pay_win.destroy).pack(side="left", padx=(0, 8))
        ttk.Button(bf, text="Confirm Renewal", bootstyle="success",
                   command=confirm_renew).pack(side="left")

    def _revoke(self):
        pid = self._selected_pass_id()
        if pid is None:
            return
        if not mb.askyesno("Confirm", "Revoke this pass? This cannot be undone."):
            return
        run_query("UPDATE passes SET status='Revoked' WHERE pass_id=?", (pid,))
        mb.showinfo("Revoked", "Pass has been revoked.")
        self._load()


class IssuePassDialog(tk.Toplevel):
    """Modal dialog for issuing a new pass to a commuter."""

    def __init__(self, parent, on_save, current_user=None):
        super().__init__(parent)
        self.title("Issue New Pass")
        self.geometry("460x520")
        self.resizable(True, True)
        self.grab_set()

        self._on_save = on_save
        self._current_user = current_user
        self._commuters = get_commuters()
        self._routes    = get_routes()
        self._fares     = get_fares()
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

        tk.Label(_inner, text="Issue New Pass",
                 font=("Segoe UI", 12, "bold")).pack(pady=(18, 12))

        form = tk.Frame(_inner)
        form.pack(padx=30, fill=X)

        # Commuter
        tk.Label(form, text="Commuter *", anchor=W).pack(fill=X)
        self._commuter_var = tk.StringVar()
        commuter_labels = [f"{c['full_name']}  ({c['mobile']})" for c in self._commuters]
        self._commuter_box = ttk.Combobox(form, textvariable=self._commuter_var,
                                          values=commuter_labels, state="readonly", width=40)
        self._commuter_box.pack(fill=X, pady=(2, 10))

        # Pass type
        tk.Label(form, text="Pass Type *", anchor=W).pack(fill=X)
        self._type_var = tk.StringVar()
        type_labels = [f"{f['pass_type']}  —  ₹{f['fare_amount']}  ({f['duration_days']} days)"
                       for f in self._fares]
        self._type_box = ttk.Combobox(form, textvariable=self._type_var,
                                      values=type_labels, state="readonly", width=40)
        self._type_box.pack(fill=X, pady=(2, 10))
        self._type_box.bind("<<ComboboxSelected>>", self._update_fare_display)

        # Route
        tk.Label(form, text="Route  (leave blank = All Routes)", anchor=W).pack(fill=X)
        self._route_var = tk.StringVar()
        route_labels = ["All Routes"] + [f"{r['route_number']} — {r['route_name']}"
                                         for r in self._routes]
        self._route_box = ttk.Combobox(form, textvariable=self._route_var,
                                       values=route_labels, state="readonly", width=40)
        self._route_box.current(0)
        self._route_box.pack(fill=X, pady=(2, 10))

        # Issue date
        tk.Label(form, text="Issue Date *  (dd-mm-yyyy)", anchor=W).pack(fill=X)
        self._date_var = tk.StringVar(value=datetime.date.today().strftime('%d-%m-%Y'))
        ttk.Entry(form, textvariable=self._date_var, width=42).pack(fill=X, pady=(2, 10))

        # Payment method
        tk.Label(form, text="Payment Method *", anchor=W).pack(fill=X)
        self._pay_var = tk.StringVar(value="Cash")
        ttk.Combobox(form, textvariable=self._pay_var,
                     values=["Cash", "UPI", "Card"],
                     state="readonly", width=40).pack(fill=X, pady=(2, 10))

        # Fare display
        self._fare_label = tk.Label(_inner, text="Fare: —",
                                    fg="#0d6efd", font=("Segoe UI", 11, "bold"))
        self._fare_label.pack(pady=(0, 4))

        bf = tk.Frame(_inner)
        bf.pack(pady=10)
        ttk.Button(bf, text="Cancel", bootstyle=SECONDARY,
                   command=self.destroy).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="Issue Pass", bootstyle=PRIMARY,
                   command=self._issue).pack(side=LEFT)

    def _update_fare_display(self, event=None):
        idx = self._type_box.current()
        if idx >= 0:
            fare = self._fares[idx]
            self._fare_label.config(
                text=f"Fare: ₹{fare['fare_amount']}  |  Valid: {fare['duration_days']} days"
            )

    def _issue(self):
        # ── Validate ──
        ci = self._commuter_box.current()
        ti = self._type_box.current()
        if ci < 0:
            mb.showerror("Error", "Please select a commuter.", parent=self); return
        if ti < 0:
            mb.showerror("Error", "Please select a pass type.", parent=self); return

        commuter  = self._commuters[ci]
        fare_rule = self._fares[ti]

        # Check active pass
        existing = get_active_pass(commuter["user_id"])
        if existing:
            mb.showerror("Error",
                         f"This commuter already has an active pass ({existing['pass_code']}).\n"
                         "Renew or revoke it first.", parent=self)
            return

        # Date
        try:
            issue_date = datetime.datetime.strptime(self._date_var.get().strip(), '%d-%m-%Y').date()
        except ValueError:
            mb.showerror("Error", "Invalid date. Use dd-mm-yyyy format.", parent=self); return

        expiry = issue_date + datetime.timedelta(days=fare_rule["duration_days"])

        # Route
        ri = self._route_box.current()
        route_id = None if ri <= 0 else self._routes[ri - 1]["route_id"]

        # Insert pass
        pass_code = gen_pass_code()
        issued_by = self._current_user["user_id"] if self._current_user else 1
        results = run_transaction([
            ("""INSERT INTO passes (pass_code,user_id,route_id,fare_id,pass_type,
               issue_date,expiry_date,fare_paid,status,issued_by)
               VALUES (?,?,?,?,?,?,?,?,'Active',?)""",
             (pass_code, commuter["user_id"], route_id, fare_rule["fare_id"],
              fare_rule["pass_type"], str(issue_date), str(expiry),
              fare_rule["fare_amount"], issued_by)),
        ])
        pass_id = results[0]

        # Payment
        run_transaction([
            ("""INSERT INTO payments (txn_reference,user_id,transaction_type,
               reference_id,amount,payment_method,payment_status)
               VALUES (?,?,'Pass',?,?,?,'Success')""",
             (gen_txn_ref(), commuter["user_id"], pass_id,
              fare_rule["fare_amount"], self._pay_var.get())),
        ])

        mb.showinfo("Success",
                    f"Pass Issued!\n\n"
                    f"Code     : {pass_code}\n"
                    f"Commuter : {commuter['full_name']}\n"
                    f"Type     : {fare_rule['pass_type']}\n"
                    f"Valid    : {issue_date.strftime('%d-%m-%Y')}  →  {expiry.strftime('%d-%m-%Y')}\n"
                    f"Fare     : ₹{fare_rule['fare_amount']}", parent=self)
        self._on_save()
        self.destroy()
