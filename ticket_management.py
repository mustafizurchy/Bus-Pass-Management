# =========================================
#  ticket_management.py
#  Admin GUI for managing bus tickets:
#  issue tickets for commuters or walk-ins,
#  cancel tickets, and print PDF receipts.
# =========================================

import tkinter as tk
import tkinter.messagebox as mb
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from db_connection import run_query, run_transaction
import datetime
import random
import string


def gen_ticket_code():
    """Generate a unique ticket code like TK-A3K9X2."""
    s = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"TK-{s}"

def gen_txn_ref():
    d = datetime.date.today().strftime("%Y%m%d")
    s = ''.join(random.choices(string.ascii_uppercase + string.digits, k=6))
    return f"TXN-{d}-{s}"

def get_all_tickets():
    return run_query("""
        SELECT t.ticket_id, t.ticket_code,
               COALESCE(u.full_name,'Walk-in') AS commuter,
               r.route_number, t.boarding_stop, t.destination_stop,
               t.ticket_type, t.passengers, t.total_fare,
               t.travel_date, t.status
        FROM tickets t
        LEFT JOIN users u  ON t.user_id  = u.user_id
        JOIN  routes r     ON t.route_id = r.route_id
        ORDER BY t.issued_at DESC
    """, fetch=True)

def get_routes():
    return run_query("SELECT * FROM routes ORDER BY route_number", fetch=True)

def get_commuters():
    return run_query(
        "SELECT user_id, full_name, mobile FROM users WHERE role='commuter' ORDER BY full_name",
        fetch=True
    )

def calc_fare(route_id, ticket_type, passengers):
    """Calculate total fare based on route distance, ticket type, and passenger count."""
    rows = run_query("SELECT distance_km FROM routes WHERE route_id=?", (route_id,), fetch=True)
    if not rows:
        return 0
    dist = float(rows[0]["distance_km"])
    rate_rows = run_query("SELECT per_km_rate FROM fare_rules WHERE pass_type='Daily'", fetch=True)
    rate = float(rate_rows[0]["per_km_rate"]) if rate_rows and rate_rows[0]["per_km_rate"] else 2.0
    base = max(round(dist * rate, 2), 8.0)
    multiplier = {"Single": 1.0, "Return": 1.8, "Day Pass": 2.5}.get(ticket_type, 1.0)
    fare_per_person = round(base * multiplier, 2)
    return round(fare_per_person * int(passengers), 2)


class TicketManagement(tk.Frame):
    """Admin screen for managing all bus tickets (issue, cancel, print)."""

    def __init__(self, parent, current_user=None, **kwargs):
        super().__init__(parent, bg="white", **kwargs)
        self._current_user = current_user
        self._build()

    def _build(self):
        tk.Label(self, text="Ticket Management", bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=20, pady=(20, 4))

        # ── Summary cards ──────────────────────
        card_row = tk.Frame(self, bg="white")
        card_row.pack(fill=X, padx=20, pady=(0, 12))

        try:
            t_today = run_query(
                "SELECT COUNT(*) AS c FROM tickets WHERE date(issued_at)=date('now')",
                fetch=True)[0]["c"]
            rev_today = run_query(
                "SELECT COALESCE(SUM(total_fare),0) AS r FROM tickets WHERE date(issued_at)=date('now')",
                fetch=True)[0]["r"]
            t_total = run_query("SELECT COUNT(*) AS c FROM tickets", fetch=True)[0]["c"]
        except Exception:
            t_today = rev_today = t_total = 0

        for val, label, color in [
            (t_today,      "Tickets Today",    "#0d6efd"),
            (f"₹{rev_today}", "Revenue Today", "#198754"),
            (t_total,      "Total Tickets",    "#6c757d"),
        ]:
            f = tk.Frame(card_row, bg=color, padx=18, pady=10)
            f.pack(side=LEFT, padx=(0, 10))
            tk.Label(f, text=str(val), bg=color, fg="white",
                     font=("Segoe UI", 20, "bold")).pack()
            tk.Label(f, text=label, bg=color, fg="white",
                     font=("Segoe UI", 9)).pack()

        # ── Buttons ────────────────────────────
        bf = tk.Frame(self, bg="white")
        bf.pack(fill=X, padx=20, pady=(0, 8))

        ttk.Button(bf, text="+ Issue Ticket",
                   bootstyle=PRIMARY,
                   command=self._open_issue).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="✖ Cancel Selected",
                   bootstyle=DANGER,
                   command=self._cancel).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="🖨  Print PDF",
                   bootstyle=INFO,
                   command=self._print_pdf).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="Refresh",
                   bootstyle=SECONDARY,
                   command=self._load).pack(side=LEFT)

        # ── Table ──────────────────────────────
        fr = tk.Frame(self, bg="white")
        fr.pack(fill=BOTH, expand=True, padx=20, pady=(0, 20))

        cols   = ("Ticket Code", "Commuter", "Route", "From", "To",
                  "Type", "Pax", "Total Fare", "Travel Date", "Status")
        widths = (110, 120, 70, 110, 110, 80, 40, 90, 100, 80)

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
        tid = self._selected_ticket_id()
        if tid is None:
            return
        try:
            import os, subprocess, sys
            from db_connection import run_query
            from pdf_generator import generate_ticket_pdf

            rows = run_query("""
                SELECT t.*, r.route_number, r.route_name,
                       COALESCE(u.full_name,'Walk-in') AS commuter_name,
                       pay.payment_method
                FROM tickets t
                JOIN routes r ON t.route_id = r.route_id
                LEFT JOIN users u ON t.user_id = u.user_id
                LEFT JOIN payments pay ON pay.reference_id = t.ticket_id
                    AND pay.transaction_type = 'Ticket'
                WHERE t.ticket_id = ?
                ORDER BY pay.payment_date DESC LIMIT 1
            """, (tid,), fetch=True)

            if not rows:
                mb.showerror("Error", "Ticket not found."); return

            t = rows[0]
            filepath = generate_ticket_pdf({
                "ticket_code"     : t["ticket_code"],
                "commuter_name"   : t["commuter_name"],
                "route_number"    : t["route_number"],
                "route_name"      : t["route_name"],
                "boarding_stop"   : t["boarding_stop"],
                "destination_stop": t["destination_stop"],
                "ticket_type"     : t["ticket_type"],
                "passengers"      : t["passengers"],
                "fare_per_person" : t["fare_per_person"],
                "total_fare"      : t["total_fare"],
                "travel_date"     : str(t["travel_date"]),
                "payment_method"  : t.get("payment_method","Cash"),
                "status"          : t["status"],
            })

            mb.showinfo("PDF Saved", "Ticket PDF saved to:\n" + filepath)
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
        for t in get_all_tickets():
            tag = t["status"].lower()
            _tdate = datetime.datetime.strptime(str(t["travel_date"]), '%Y-%m-%d').strftime('%d-%m-%Y') if t["travel_date"] else "—"
            self._tree.insert("", END, iid=str(t["ticket_id"]), tags=(tag,), values=(
                t["ticket_code"], t["commuter"], t["route_number"],
                t["boarding_stop"], t["destination_stop"],
                t["ticket_type"], t["passengers"],
                f"₹{t['total_fare']}", _tdate, t["status"]
            ))
        # Color rows by status
        self._tree.tag_configure("active",    background="#d1e7dd", foreground="#0f5132")
        self._tree.tag_configure("used",      background="#e2e3e5", foreground="#41464b")
        self._tree.tag_configure("cancelled", background="#f8d7da", foreground="#842029")

    def _selected_ticket_id(self):
        sel = self._tree.selection()
        if not sel:
            mb.showwarning("No Selection", "Please select a ticket first.")
            return None
        return int(sel[0])

    def _open_issue(self):
        IssueTicketDialog(self, on_save=self._load, current_user=self._current_user)

    def _cancel(self):
        tid = self._selected_ticket_id()
        if tid is None:
            return
        rows = run_query("SELECT status FROM tickets WHERE ticket_id=?", (tid,), fetch=True)
        if not rows:
            return
        if rows[0]["status"] != "Active":
            mb.showerror("Error", f"Cannot cancel — ticket is already '{rows[0]['status']}'.")
            return
        if not mb.askyesno("Confirm", "Cancel this ticket?"):
            return
        run_query("UPDATE tickets SET status='Cancelled' WHERE ticket_id=?", (tid,))
        mb.showinfo("Cancelled", "Ticket cancelled.")
        self._load()


class IssueTicketDialog(tk.Toplevel):
    """Modal dialog for issuing a new bus ticket."""

    def __init__(self, parent, on_save, current_user=None):
        super().__init__(parent)
        self.title("Issue Ticket")
        self.geometry("460x580")
        self.resizable(True, True)
        self.grab_set()

        self._on_save   = on_save
        self._current_user = current_user
        self._routes    = get_routes()
        self._commuters = get_commuters()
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

        tk.Label(_inner, text="Issue Ticket",
                 font=("Segoe UI", 12, "bold")).pack(pady=(18, 12))

        form = tk.Frame(_inner)
        form.pack(padx=30, fill=X)

        # Commuter (optional)
        tk.Label(form, text="Commuter  (optional — leave for walk-in)", anchor=W).pack(fill=X)
        self._commuter_var = tk.StringVar()
        commuter_labels = ["Walk-in (no account)"] + [
            f"{c['full_name']}  ({c['mobile']})" for c in self._commuters
        ]
        self._commuter_box = ttk.Combobox(form, textvariable=self._commuter_var,
                                          values=commuter_labels, state="readonly", width=40)
        self._commuter_box.current(0)
        self._commuter_box.pack(fill=X, pady=(2, 10))

        # Route
        tk.Label(form, text="Route *", anchor=W).pack(fill=X)
        self._route_var = tk.StringVar()
        route_labels = [f"{r['route_number']} — {r['route_name']}" for r in self._routes]
        self._route_box = ttk.Combobox(form, textvariable=self._route_var,
                                       values=route_labels, state="readonly", width=40)
        self._route_box.pack(fill=X, pady=(2, 10))
        self._route_box.bind("<<ComboboxSelected>>", self._update_fare)

        # Boarding and destination
        for label, attr in [("Boarding Stop *", "_from_var"), ("Destination Stop *", "_to_var")]:
            tk.Label(form, text=label, anchor=W).pack(fill=X)
            var = tk.StringVar()
            setattr(self, attr, var)
            ttk.Entry(form, textvariable=var, width=42).pack(fill=X, pady=(2, 10))

        # Ticket type and passengers
        row3 = tk.Frame(form)
        row3.pack(fill=X, pady=(0, 10))

        tk.Label(row3, text="Type *", width=10, anchor=W).pack(side=LEFT)
        self._type_var = tk.StringVar(value="Single")
        ttk.Combobox(row3, textvariable=self._type_var,
                     values=["Single", "Return", "Day Pass"],
                     state="readonly", width=14).pack(side=LEFT, padx=(0, 12))
        self._type_var.trace_add("write", lambda *_: self._update_fare())

        tk.Label(row3, text="Passengers *", width=13, anchor=W).pack(side=LEFT)
        self._pax_var = tk.StringVar(value="1")
        ttk.Entry(row3, textvariable=self._pax_var, width=6).pack(side=LEFT)
        self._pax_var.trace_add("write", lambda *_: self._update_fare())

        # Travel date
        tk.Label(form, text="Travel Date *  (dd-mm-yyyy)", anchor=W).pack(fill=X)
        self._date_var = tk.StringVar(value=datetime.date.today().strftime('%d-%m-%Y'))
        ttk.Entry(form, textvariable=self._date_var, width=42).pack(fill=X, pady=(2, 10))

        # Payment
        tk.Label(form, text="Payment Method *", anchor=W).pack(fill=X)
        self._pay_var = tk.StringVar(value="Cash")
        ttk.Combobox(form, textvariable=self._pay_var,
                     values=["Cash", "UPI", "Card"],
                     state="readonly", width=40).pack(fill=X, pady=(2, 0))

        # Fare display
        self._fare_label = tk.Label(_inner, text="Total Fare: —",
                                    fg="#0d6efd", font=("Segoe UI", 11, "bold"))
        self._fare_label.pack(pady=8)

        bf = tk.Frame(_inner)
        bf.pack(pady=6)
        ttk.Button(bf, text="Cancel", bootstyle=SECONDARY,
                   command=self.destroy).pack(side=LEFT, padx=(0, 8))
        ttk.Button(bf, text="Issue Ticket", bootstyle=PRIMARY,
                   command=self._issue).pack(side=LEFT)

    def _update_fare(self, *args):
        ri = self._route_box.current()
        if ri < 0:
            return
        try:
            pax  = int(self._pax_var.get())
            ttype = self._type_var.get()
            fare = calc_fare(self._routes[ri]["route_id"], ttype, pax)
            self._fare_label.config(text=f"Total Fare: ₹{fare}")
        except Exception:
            self._fare_label.config(text="Total Fare: —")

    def _issue(self):
        ri = self._route_box.current()
        if ri < 0:
            mb.showerror("Error", "Please select a route.", parent=self); return

        from_stop = self._from_var.get().strip()
        to_stop   = self._to_var.get().strip()
        if not from_stop:
            mb.showerror("Error", "Boarding stop is required.", parent=self); return
        if not to_stop:
            mb.showerror("Error", "Destination stop is required.", parent=self); return
        if from_stop.lower() == to_stop.lower():
            mb.showerror("Error", "Boarding and destination cannot be the same.", parent=self); return

        try:
            pax = int(self._pax_var.get())
            if pax < 1 or pax > 50:
                raise ValueError
        except ValueError:
            mb.showerror("Error", "Passengers must be between 1 and 50.", parent=self); return

        try:
            travel_date = datetime.datetime.strptime(self._date_var.get().strip(), '%d-%m-%Y').date()
        except ValueError:
            mb.showerror("Error", "Invalid date. Use dd-mm-yyyy format.", parent=self); return
        if travel_date < datetime.date.today():
            mb.showerror("Error", "Travel date cannot be in the past.", parent=self); return

        route     = self._routes[ri]
        ttype     = self._type_var.get()
        total     = calc_fare(route["route_id"], ttype, pax)
        fare_pp   = round(total / pax, 2)

        # Commuter
        ci = self._commuter_box.current()
        user_id = None if ci <= 0 else self._commuters[ci - 1]["user_id"]

        issued_by = self._current_user["user_id"] if self._current_user else 1
        ticket_code = gen_ticket_code()
        results = run_transaction([
            ("""INSERT INTO tickets
               (ticket_code,user_id,route_id,boarding_stop,destination_stop,
                ticket_type,passengers,fare_per_person,total_fare,
                travel_date,status,issued_by)
               VALUES (?,?,?,?,?,?,?,?,?,?,'Active',?)""",
             (ticket_code, user_id, route["route_id"],
              from_stop, to_stop, ttype, pax,
              fare_pp, total, str(travel_date), issued_by)),
        ])
        ticket_id = results[0]

        run_transaction([
            ("""INSERT INTO payments
               (txn_reference,user_id,transaction_type,reference_id,
                amount,payment_method,payment_status)
               VALUES (?,?,?,?,?,?,'Success')""",
             (gen_txn_ref(), user_id, 'Ticket', ticket_id, total, self._pay_var.get())),
        ])

        mb.showinfo("Ticket Issued",
                    f"Ticket Code  : {ticket_code}\n"
                    f"Route        : {route['route_number']} {route['route_name']}\n"
                    f"From         : {from_stop}\n"
                    f"To           : {to_stop}\n"
                    f"Type         : {ttype}\n"
                    f"Passengers   : {pax}\n"
                    f"Total Fare   : ₹{total}\n"
                    f"Travel Date  : {travel_date.strftime('%d-%m-%Y')}", parent=self)
        self._on_save()
        self.destroy()
