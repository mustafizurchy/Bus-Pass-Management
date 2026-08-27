# =========================================
#  main.py  —  Run this to start the app
#
#  Bus System Bus Pass & Ticket System
#  A desktop application for managing bus
#  routes, fare rules, passes, and tickets
#  with role-based access (admin / commuter).
#
#  Dependencies:
#    pip install ttkbootstrap reportlab
# =========================================

import logging
import tkinter as tk
import tkinter.messagebox as mb
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from db_connection import test_connection, run_schema, run_transaction
import datetime

# Configure logging for all modules
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s  %(name)-20s  %(levelname)-7s  %(message)s",
    datefmt="%H:%M:%S",
)

root         = None
current_user = None
status_bar   = None   # bottom bar showing user info


def clear():
    root.unbind_all("<MouseWheel>")
    for w in root.winfo_children():
        w.destroy()


def add_status_bar():
    """Add a bottom bar showing logged-in user and current time."""
    global status_bar
    bar = tk.Frame(root, bg="#212529", height=28)
    bar.pack(side=BOTTOM, fill=X)
    bar.pack_propagate(False)

    name = current_user['full_name'] if current_user else ''
    role = current_user['role'].capitalize() if current_user else ''
    tk.Label(bar, text=f"  👤 {name}  |  {role}",
             bg="#212529", fg="#adb5bd",
             font=("Segoe UI", 8)).pack(side=LEFT, padx=6)

    time_lbl = tk.Label(bar, text="", bg="#212529", fg="#adb5bd",
                        font=("Segoe UI", 8))
    time_lbl.pack(side=RIGHT, padx=10)

    def tick():
        time_lbl.config(text=datetime.datetime.now().strftime("%d-%m-%Y   %I:%M %p"))
        time_lbl.after(1000, tick)
    tick()
    status_bar = bar


# =========================================
#  LOGIN SCREEN
# =========================================

def show_login():
    clear()
    root.geometry("480x620")
    root.place_window_center()

    # Scrollable wrapper for the entire login page
    login_canvas = tk.Canvas(root, highlightthickness=0)
    login_sb = ttk.Scrollbar(root, orient=VERTICAL, command=login_canvas.yview)
    login_frame = tk.Frame(login_canvas)

    login_frame.bind("<Configure>", lambda e: login_canvas.configure(scrollregion=login_canvas.bbox("all")))
    login_canvas.create_window((0, 0), window=login_frame, anchor="nw")
    login_canvas.configure(yscrollcommand=login_sb.set)

    login_canvas.pack(side=LEFT, fill=BOTH, expand=True)
    login_sb.pack(side=RIGHT, fill=Y)

    def _login_mousewheel(event):
        try:
            login_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass
    root.bind_all("<MouseWheel>", _login_mousewheel)

    def _login_canvas_resize(event):
        login_canvas.itemconfig(login_canvas.find_withtag("all")[0], width=event.width)
    login_canvas.bind("<Configure>", _login_canvas_resize)

    ttk.Label(login_frame, text="🚌  Bus System",
              font=("Segoe UI", 20, "bold")).pack(pady=(40, 4))
    ttk.Label(login_frame, text="Bus Pass & Ticket Management",
              foreground="gray").pack(pady=(0, 20))

    nb = ttk.Notebook(login_frame)
    nb.pack(padx=40, fill=X)

    # ── LOGIN TAB ──
    lt = ttk.Frame(nb, padding=16)
    nb.add(lt, text="   Login   ")

    ttk.Label(lt, text="Email").pack(anchor=W)
    email_var = tk.StringVar()
    email_entry = ttk.Entry(lt, textvariable=email_var, width=36)
    email_entry.pack(fill=X, pady=(2, 10))

    ttk.Label(lt, text="Password").pack(anchor=W)
    pass_var = tk.StringVar()
    pass_entry = ttk.Entry(lt, textvariable=pass_var, show="*", width=36)
    pass_entry.pack(fill=X, pady=(2, 10))

    def do_login():
        from auth_controller import login
        ok, result = login(email_var.get(), pass_var.get())
        if ok:
            global current_user
            current_user = result
            if result["role"] == "admin":
                show_admin()
            else:
                show_commuter()
        else:
            mb.showerror("Login Failed", result)

    ttk.Button(lt, text="Login", bootstyle=PRIMARY,
               command=do_login).pack(fill=X, pady=8)
    email_entry.bind("<Return>", lambda e: do_login())
    pass_entry.bind("<Return>", lambda e: do_login())

    # ── REGISTER TAB ──
    rt = ttk.Frame(nb, padding=16)
    nb.add(rt, text="   Register   ")

    fields = {}
    for label, key, hide in [
        ("Full Name *",          "name",    False),
        ("Email *",              "email",   False),
        ("Mobile (10 digits) *", "mobile",  False),
        ("Password *",           "pass",    True),
        ("Confirm Password *",   "confirm", True),
    ]:
        ttk.Label(rt, text=label).pack(anchor=W)
        v = tk.StringVar()
        ttk.Entry(rt, textvariable=v, show="*" if hide else "",
                  width=36).pack(fill=X, pady=(2, 8))
        fields[key] = v

    gender_var = tk.StringVar()
    ttk.Label(rt, text="Gender").pack(anchor=W)
    ttk.Combobox(rt, textvariable=gender_var,
                 values=["", "Male", "Female", "Other"],
                 state="readonly", width=34).pack(fill=X, pady=(2, 8))

    def do_register():
        from auth_controller import register
        ok, result = register(
            full_name        = fields["name"].get(),
            email            = fields["email"].get(),
            password         = fields["pass"].get(),
            confirm_password = fields["confirm"].get(),
            mobile           = fields["mobile"].get(),
            gender           = gender_var.get()
        )
        if ok:
            mb.showinfo("Success", "Account created! You can now log in.")
            for v in fields.values():
                v.set("")
        else:
            mb.showerror("Error", result)

    ttk.Button(rt, text="Create Account", bootstyle=SUCCESS,
               command=do_register).pack(fill=X, pady=8)


# =========================================
#  ADMIN DASHBOARD
# =========================================

def show_admin():
    clear()
    root.geometry("1150x750")
    root.place_window_center()

    # ── Status bar (bottom) ──
    add_status_bar()

    # ── Top bar ──
    top = tk.Frame(root, bg="#212529")
    top.pack(side=TOP, fill=X)
    tk.Label(top, text="  🚌  Bus System — Admin Panel",
             bg="#212529", fg="white",
             font=("Segoe UI", 11, "bold")).pack(side=LEFT, padx=10, pady=10)
    tk.Label(top, text=f"👤  {current_user['full_name']}",
             bg="#212529", fg="#adb5bd").pack(side=RIGHT, padx=10, pady=10)
    ttk.Button(top, text="Logout", bootstyle=DANGER,
               command=show_login).pack(side=RIGHT, padx=8, pady=8)
    ttk.Button(top, text="ℹ About", bootstyle=SECONDARY,
               command=_show_about).pack(side=RIGHT, padx=(0, 4), pady=8)

    # ── Body ──
    body = tk.Frame(root)
    body.pack(fill=BOTH, expand=True)

    # Sidebar
    sb = tk.Frame(body, bg="#1e3a5f", width=230)
    sb.pack(side=LEFT, fill=Y)
    sb.pack_propagate(False)
    tk.Label(sb, text="MENU", bg="#1e3a5f", fg="#7faacc",
             font=("Segoe UI", 8, "bold")).pack(anchor=W, padx=16, pady=(18, 6))

    # Content area (scrollable)
    content_outer = tk.Frame(body, bg="white")
    content_outer.pack(side=LEFT, fill=BOTH, expand=True)

    canvas = tk.Canvas(content_outer, bg="white", highlightthickness=0)
    scrollbar = ttk.Scrollbar(content_outer, orient=VERTICAL, command=canvas.yview)
    content = tk.Frame(canvas, bg="white")

    content.bind("<Configure>", lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
    canvas.create_window((0, 0), window=content, anchor="nw")
    canvas.configure(yscrollcommand=scrollbar.set)

    canvas.pack(side=LEFT, fill=BOTH, expand=True)
    scrollbar.pack(side=RIGHT, fill=Y)

    # Mouse-wheel scrolling
    def _on_mousewheel(event):
        try:
            canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass
    root.bind_all("<MouseWheel>", _on_mousewheel)

    # Make content fill the canvas width
    def _on_canvas_configure(event):
        canvas.itemconfig(canvas.find_withtag("all")[0], width=event.width)
    canvas.bind("<Configure>", _on_canvas_configure)

    def clear_content():
        for w in content.winfo_children():
            w.destroy()

    # ── Dashboard page ──
    def page_dashboard():
        clear_content()
        from db_connection import run_query

        tk.Label(content, text="Dashboard", bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=20, pady=(20, 14))

        card_row = tk.Frame(content, bg="white")
        card_row.pack(anchor=W, padx=20)

        try:
            stats = [
                (run_query("SELECT COUNT(*) AS c FROM routes", fetch=True)[0]["c"],
                 "Routes", "#0d6efd"),
                (run_query("SELECT COUNT(*) AS c FROM users WHERE role='commuter'", fetch=True)[0]["c"],
                 "Commuters", "#198754"),
                (run_query("SELECT COUNT(*) AS c FROM passes WHERE status='Active'", fetch=True)[0]["c"],
                 "Active Passes", "#ffc107"),
                (run_query("SELECT COUNT(*) AS c FROM tickets WHERE date(issued_at)=date('now')", fetch=True)[0]["c"],
                 "Tickets Today", "#0dcaf0"),
                (run_query("SELECT COALESCE(SUM(amount),0) AS s FROM payments WHERE payment_status='Success'", fetch=True)[0]["s"],
                 "Total Revenue ₹", "#6f42c1"),
            ]
        except Exception:
            stats = [(0,"Routes","#0d6efd"),(0,"Commuters","#198754"),
                     (0,"Active Passes","#ffc107"),(0,"Tickets Today","#0dcaf0"),
                     (0,"Total Revenue ₹","#6f42c1")]

        for val, label, color in stats:
            f = tk.Frame(card_row, bg=color, padx=20, pady=14)
            f.pack(side=LEFT, padx=(0, 12))
            tk.Label(f, text=str(val), bg=color, fg="white",
                     font=("Segoe UI", 22, "bold")).pack()
            tk.Label(f, text=label, bg=color, fg="white",
                     font=("Segoe UI", 9)).pack()

        ttk.Separator(content).pack(fill=X, padx=20, pady=20)
        tk.Label(content, text=f"Welcome, {current_user['full_name']} 👋",
                 bg="white", font=("Segoe UI", 11)).pack(anchor=W, padx=20)
        tk.Label(content,
                 text="Use the sidebar to manage routes, fares, passes and tickets.",
                 bg="white", fg="gray").pack(anchor=W, padx=20, pady=4)

        # ── Recent Activity ──
        ttk.Separator(content).pack(fill=X, padx=20, pady=(16, 10))
        tk.Label(content, text="Recent Activity", bg="white",
                 font=("Segoe UI", 11, "bold")).pack(anchor=W, padx=20, pady=(0, 6))
        try:
            recent = run_query("""
                SELECT txn_reference, transaction_type, amount,
                       payment_method, payment_date
                FROM payments ORDER BY payment_date DESC LIMIT 5
            """, fetch=True)
            for r in recent:
                pay_dt = r['payment_date']
                try:
                    pay_dt = datetime.datetime.strptime(str(pay_dt)[:19], '%Y-%m-%d %H:%M:%S').strftime('%d-%m-%Y %H:%M')
                except Exception:
                    pay_dt = str(pay_dt)[:16]
                txt = (f"  {r['transaction_type']}  —  ₹{r['amount']}  "
                       f"({r['payment_method']})  •  {pay_dt}")
                tk.Label(content, text=txt, bg="white", fg="#495057",
                         font=("Segoe UI", 9)).pack(anchor=W, padx=28)
            if not recent:
                tk.Label(content, text="  No transactions yet.",
                         bg="white", fg="gray").pack(anchor=W, padx=28)
        except Exception:
            tk.Label(content, text="  Could not load recent activity.",
                     bg="white", fg="gray").pack(anchor=W, padx=28)

    # ── Route page ──
    def page_routes():
        clear_content()
        from route_management import RouteManagement
        RouteManagement(content).pack(fill=BOTH, expand=True)

    # ── Fare page ──
    def page_fares():
        clear_content()
        from fare_management import FareManagement
        FareManagement(content).pack(fill=BOTH, expand=True)

    # ── Pass page ──
    def page_passes():
        clear_content()
        from pass_management import PassManagement
        PassManagement(content, current_user=current_user).pack(fill=BOTH, expand=True)

    # ── Ticket page ──
    def page_tickets():
        clear_content()
        from ticket_management import TicketManagement
        TicketManagement(content, current_user=current_user).pack(fill=BOTH, expand=True)

    # ── Commuters page ──
    def page_commuters():
        clear_content()
        from db_connection import run_query

        tk.Label(content, text="Commuters", bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=20, pady=(20, 12))

        fr = tk.Frame(content)
        fr.pack(fill=BOTH, expand=True, padx=20, pady=(0, 20))

        cols   = ("ID", "Name", "Email", "Mobile", "Gender", "Joined")
        widths = (50, 160, 200, 120, 80, 150)
        tree   = ttk.Treeview(fr, columns=cols, show="headings", bootstyle=INFO)
        for col, w in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor=CENTER)

        vsb = ttk.Scrollbar(fr, orient=VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        fr.rowconfigure(0, weight=1)
        fr.columnconfigure(0, weight=1)

        try:
            records = run_query("SELECT * FROM users WHERE role='commuter' ORDER BY created_at DESC", fetch=True)
            for r in records:
                tree.insert("", END, values=(
                    r["user_id"], r["full_name"], r["email"],
                    r["mobile"], r["gender"] or "—",
                    datetime.datetime.strptime(str(r["created_at"])[:19], '%Y-%m-%d %H:%M:%S').strftime('%d-%m-%Y') if r["created_at"] else "—"
                ))
            tk.Label(content, text=f"Total Registered Commuters: {len(records)}", 
                     bg="white", fg="gray", font=("Segoe UI", 9)).pack(anchor=W, padx=20)
        except Exception as e:
            tk.Label(content, text=str(e), fg="red", bg="white").pack(padx=20)

    # ── Admin sidebar nav buttons (place-based, pixel-perfect alignment) ──
    _DARK = "#1e3a5f"
    _BLUE = "#0d6efd"
    admin_items  = []
    admin_active = {"v": None}

    def _a_set(color, frm, li, lt):
        frm.config(bg=color)
        li.config(bg=color, fg="white")
        lt.config(bg=color, fg="white")

    def set_admin_active(target_frm):
        for (frm, li, lt) in admin_items:
            _a_set(_DARK, frm, li, lt)
        for (frm, li, lt) in admin_items:
            if frm is target_frm:
                _a_set(_BLUE, frm, li, lt)
                break
        admin_active["v"] = target_frm

    for _icon, _label, _cmd in [
        ("📊", "Dashboard",         page_dashboard),
        ("🗺",  "Route Management",  page_routes),
        ("💰", "Fare Management",   page_fares),
        ("🎫", "Pass Management",   page_passes),
        ("🎟", "Ticket Management", page_tickets),
        ("👥", "Commuters",         page_commuters),
    ]:
        _frm = tk.Frame(sb, bg=_DARK, cursor="hand2", height=44)
        _frm.pack(fill=X)
        _frm.pack_propagate(False)

        # Icon pinned at exact x=8 — always same position
        _li = tk.Label(_frm, text=_icon, bg=_DARK, fg="white",
                       font=("Segoe UI", 13), cursor="hand2")
        _li.place(x=8, y=2, width=38, height=40)

        # Text always starts at x=50 — zero drift from emoji width
        _lt = tk.Label(_frm, text=_label, bg=_DARK, fg="white",
                       font=("Segoe UI", 10), cursor="hand2", anchor=W)
        _lt.place(x=50, y=2, width=172, height=40)

        admin_items.append((_frm, _li, _lt))

        def _ae(e, f=_frm, li=_li, lt=_lt):
            if admin_active["v"] is not f:
                _a_set(_BLUE, f, li, lt)
        def _al(e, f=_frm, li=_li, lt=_lt):
            if admin_active["v"] is not f:
                _a_set(_DARK, f, li, lt)
        def _ac(e, f=_frm, c=_cmd):
            set_admin_active(f)
            c()

        for _w in (_frm, _li, _lt):
            _w.bind("<Enter>",    _ae)
            _w.bind("<Leave>",    _al)
            _w.bind("<Button-1>", _ac)

    set_admin_active(admin_items[0][0])
    page_dashboard()


# =========================================
#  COMMUTER DASHBOARD
# =========================================

def show_commuter():
    clear()
    root.geometry("1100x730")
    root.place_window_center()

    # ── Status bar (bottom) ──
    add_status_bar()

    # ── Top bar ──────────────────────────
    top = tk.Frame(root, bg="#0d6efd")
    top.pack(side=TOP, fill=X)

    tk.Label(top, text="  🚌  Bus System",
             bg="#0d6efd", fg="white",
             font=("Segoe UI", 11, "bold")).pack(side=LEFT, padx=10, pady=10)

    tk.Label(top, text=f"👤  {current_user['full_name']}",
             bg="#0d6efd", fg="#cfe2ff").pack(side=RIGHT, padx=10, pady=10)

    ttk.Button(top, text="Logout", bootstyle=DANGER,
               command=show_login).pack(side=RIGHT, padx=8, pady=8)

    # ── Body ─────────────────────────────
    body = tk.Frame(root)
    body.pack(fill=BOTH, expand=True)

    # Sidebar
    sb = tk.Frame(body, bg="#1e3a5f", width=230)
    sb.pack(side=LEFT, fill=Y)
    sb.pack_propagate(False)

    tk.Label(sb, text="MENU",
             bg="#1e3a5f", fg="#7faacc",
             font=("Segoe UI", 8, "bold")).pack(anchor=W, padx=16, pady=(18, 6))

    # Content (scrollable)
    content_outer = tk.Frame(body, bg="white")
    content_outer.pack(side=LEFT, fill=BOTH, expand=True)

    c_canvas = tk.Canvas(content_outer, bg="white", highlightthickness=0)
    c_scrollbar = ttk.Scrollbar(content_outer, orient=VERTICAL, command=c_canvas.yview)
    content = tk.Frame(c_canvas, bg="white")

    content.bind("<Configure>", lambda e: c_canvas.configure(scrollregion=c_canvas.bbox("all")))
    c_canvas.create_window((0, 0), window=content, anchor="nw")
    c_canvas.configure(yscrollcommand=c_scrollbar.set)

    c_canvas.pack(side=LEFT, fill=BOTH, expand=True)
    c_scrollbar.pack(side=RIGHT, fill=Y)

    # Mouse-wheel scrolling
    def _on_mousewheel_c(event):
        try:
            c_canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
        except Exception:
            pass
    root.bind_all("<MouseWheel>", _on_mousewheel_c)

    # Make content fill the canvas width
    def _on_c_canvas_configure(event):
        c_canvas.itemconfig(c_canvas.find_withtag("all")[0], width=event.width)
    c_canvas.bind("<Configure>", _on_c_canvas_configure)

    # Track active button for highlighting
    active_btn = {"current": None}

    def clear_content():
        for w in content.winfo_children():
            w.destroy()

    # ── Commuter sidebar nav buttons (place-based, pixel-perfect) ──
    _CDARK = "#1e3a5f"
    _CBLUE = "#0d6efd"
    nav_items  = []   # list of (frm, li, lt)
    nav_active = {"v": None}

    def _c_set(color, frm, li, lt):
        frm.config(bg=color)
        li.config(bg=color, fg="white")
        lt.config(bg=color, fg="white")

    def set_active(target_frm):
        for (frm, li, lt) in nav_items:
            _c_set(_CDARK, frm, li, lt)
        for (frm, li, lt) in nav_items:
            if frm is target_frm:
                _c_set(_CBLUE, frm, li, lt)
                break
        nav_active["v"] = target_frm
        active_btn["current"] = target_frm

    nav_buttons = []

    def make_nav_btn(icon, text_label, cmd):
        _frm = tk.Frame(sb, bg=_CDARK, cursor="hand2", height=44)
        _frm.pack(fill=X)
        _frm.pack_propagate(False)

        _li = tk.Label(_frm, text=icon, bg=_CDARK, fg="white",
                       font=("Segoe UI", 13), cursor="hand2", anchor=CENTER)
        _li.place(x=8, y=2, width=38, height=40)

        _lt = tk.Label(_frm, text=text_label, bg=_CDARK, fg="white",
                       font=("Segoe UI", 10), cursor="hand2", anchor=W)
        _lt.place(x=50, y=2, width=172, height=40)

        nav_items.append((_frm, _li, _lt))
        nav_buttons.append(_frm)

        def _ce(e, f=_frm, li=_li, lt=_lt):
            if nav_active["v"] is not f:
                _c_set(_CBLUE, f, li, lt)
        def _cl(e, f=_frm, li=_li, lt=_lt):
            if nav_active["v"] is not f:
                _c_set(_CDARK, f, li, lt)
        def _cc(e, f=_frm):
            set_active(f)
            cmd()

        for _w in (_frm, _li, _lt):
            _w.bind("<Enter>",    _ce)
            _w.bind("<Leave>",    _cl)
            _w.bind("<Button-1>", _cc)

        return _frm


    # ── HOME ─────────────────────────────
    def page_home():
        clear_content()

        tk.Label(content,
                 text=f"Welcome, {current_user['full_name']} 👋",
                 bg="white",
                 font=("Segoe UI", 15, "bold")).pack(anchor=W, padx=24, pady=(24, 4))

        tk.Label(content,
                 text="Use the sidebar to navigate.",
                 bg="white", fg="gray").pack(anchor=W, padx=24)

        ttk.Separator(content).pack(fill=X, padx=24, pady=18)

        # Profile card
        card = ttk.LabelFrame(content, text="  My Profile  ")
        card.pack(fill=X, padx=24, pady=(0, 16))

        for label, val in [
            ("Name",   current_user["full_name"]),
            ("Email",  current_user["email"]),
            ("Mobile", current_user["mobile"]),
            ("Gender", current_user.get("gender") or "—"),
        ]:
            row = tk.Frame(card, bg="white")
            row.pack(fill=X, pady=4)
            tk.Label(row, text=f"{label} :",
                     width=10, anchor=W,
                     fg="gray", bg="white").pack(side=LEFT)
            tk.Label(row, text=val,
                     font=("Segoe UI", 10, "bold"),
                     bg="white").pack(side=LEFT)

        # Quick stats
        from db_connection import run_query
        try:
            # Auto-expire passes that have passed their expiry date
            run_query(
                "UPDATE passes SET status='Expired' WHERE status='Active' AND expiry_date < date('now')"
            )
            total_passes  = run_query(
                "SELECT COUNT(*) AS c FROM passes  WHERE user_id=?",
                (current_user["user_id"],), fetch=True)[0]["c"]
            active_passes = run_query(
                "SELECT COUNT(*) AS c FROM passes  WHERE user_id=? AND status='Active'",
                (current_user["user_id"],), fetch=True)[0]["c"]
            total_tickets = run_query(
                "SELECT COUNT(*) AS c FROM tickets WHERE user_id=?",
                (current_user["user_id"],), fetch=True)[0]["c"]
        except Exception:
            total_passes = active_passes = total_tickets = 0

        stat_row = tk.Frame(content, bg="white")
        stat_row.pack(anchor=W, padx=24, pady=(0, 16))

        for val, label, color in [
            (total_passes,  "Total Passes",  "#0d6efd"),
            (active_passes, "Active Passes", "#198754"),
            (total_tickets, "Total Tickets", "#6c757d"),
        ]:
            f = tk.Frame(stat_row, bg=color, width=130, height=70)
            f.pack(side=LEFT, padx=(0, 10))
            f.pack_propagate(False)
            tk.Label(f, text=str(val), bg=color, fg="white",
                     font=("Segoe UI", 20, "bold")).pack(expand=True)
            tk.Label(f, text=label, bg=color, fg="white",
                     font=("Segoe UI", 9)).pack(pady=(0, 8))

    # ── VIEW ROUTES ──────────────────────
    def page_routes():
        clear_content()
        from db_connection import run_query

        tk.Label(content, text="Available Routes",
                 bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=24, pady=(20, 8))

        # Action buttons
        bf = tk.Frame(content, bg="white")
        bf.pack(fill=X, padx=24, pady=(0, 10))

        tk.Label(bf,
                 text="Select a route then click an action:",
                 bg="white", fg="gray",
                 font=("Segoe UI", 9)).pack(side=LEFT, padx=(0, 16))

        def on_apply_pass():
            sel = tree.selection()
            if not sel:
                mb.showwarning("No Selection", "Please select a route first.")
                return
            route_id = int(sel[0])
            set_active(btn_apply)
            page_apply_pass(route_id)

        def on_buy_ticket():
            sel = tree.selection()
            if not sel:
                mb.showwarning("No Selection", "Please select a route first.")
                return
            route_id = int(sel[0])
            set_active(btn_ticket)
            page_buy_ticket(route_id)

        ttk.Button(bf, text="🎫  Apply for Pass",
                   bootstyle=PRIMARY,
                   command=on_apply_pass).pack(side=LEFT, padx=(0, 8))

        ttk.Button(bf, text="🎟  Buy Ticket",
                   bootstyle=SUCCESS,
                   command=on_buy_ticket).pack(side=LEFT)

        fr = tk.Frame(content, bg="white")
        fr.pack(fill=BOTH, expand=True, padx=24, pady=(0, 16))

        cols   = ("No.", "Route Name", "From", "To",
                  "Dist km", "Freq min", "First Bus", "Last Bus", "Trips/Day")
        widths = (60, 160, 120, 120, 70, 75, 80, 80, 75)
        keys   = ("route_number", "route_name", "origin", "destination",
                  "distance_km", "frequency_min", "first_bus", "last_bus", "total_trips")

        tree = ttk.Treeview(fr, columns=cols, show="headings", bootstyle=INFO)
        for col, w in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor=CENTER)

        vsb = ttk.Scrollbar(fr, orient=VERTICAL,   command=tree.yview)
        hsb = ttk.Scrollbar(fr, orient=HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        fr.rowconfigure(0, weight=1)
        fr.columnconfigure(0, weight=1)

        try:
            routes_data = run_query("SELECT * FROM routes ORDER BY route_number", fetch=True)
            for r in routes_data:
                tree.insert("", END, iid=str(r["route_id"]), values=tuple(
                    str(r[k]) if r[k] is not None else "—" for k in keys
                ))
        except Exception as e:
            tk.Label(content, text=str(e), fg="red", bg="white").pack(padx=24)

    # ── APPLY FOR PASS ───────────────────
    def page_apply_pass(preselect_route_id=None):
        clear_content()
        from db_connection import run_query
        import datetime, random, string

        tk.Label(content, text="Apply for Bus Pass",
                 bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=24, pady=(20, 4))
        tk.Label(content,
                 text="Select pass type and route, choose payment method, then click Apply.",
                 bg="white", fg="gray").pack(anchor=W, padx=24, pady=(0, 16))

        form = tk.Frame(content, bg="white")
        form.pack(fill=X, padx=24)

        # Route
        routes_data = run_query("SELECT * FROM routes ORDER BY route_number", fetch=True)
        route_labels = ["All Routes"] + [f"{r['route_number']} — {r['route_name']}" for r in routes_data]
        tk.Label(form, text="Route", bg="white", anchor=W).grid(row=0, column=0, sticky=W, pady=6)
        route_var = tk.StringVar()
        route_box = ttk.Combobox(form, textvariable=route_var,
                                 values=route_labels, state="readonly", width=38)
        route_box.grid(row=0, column=1, sticky=W, padx=(12,0), pady=6)

        # Pre-select route if came from route table
        if preselect_route_id:
            for i, r in enumerate(routes_data):
                if r["route_id"] == preselect_route_id:
                    route_box.current(i + 1)
                    break
        else:
            route_box.current(0)

        # Pass type
        fares = run_query("SELECT * FROM fare_rules ORDER BY duration_days", fetch=True)
        fare_labels = [f"{f['pass_type']}  —  ₹{f['fare_amount']}  ({f['duration_days']} days)"
                       for f in fares]
        tk.Label(form, text="Pass Type *", bg="white", anchor=W).grid(row=1, column=0, sticky=W, pady=6)
        type_var = tk.StringVar()
        type_box = ttk.Combobox(form, textvariable=type_var,
                                values=fare_labels, state="readonly", width=38)
        type_box.grid(row=1, column=1, sticky=W, padx=(12,0), pady=6)

        # Issue date
        tk.Label(form, text="Start Date * (dd-mm-yyyy)", bg="white", anchor=W).grid(row=2, column=0, sticky=W, pady=6)
        date_var = tk.StringVar(value=datetime.date.today().strftime('%d-%m-%Y'))
        ttk.Entry(form, textvariable=date_var, width=40).grid(row=2, column=1, sticky=W, padx=(12,0), pady=6)

        # Payment method
        tk.Label(form, text="Payment Method *", bg="white", anchor=W).grid(row=3, column=0, sticky=W, pady=6)
        pay_var = tk.StringVar(value="Cash")
        ttk.Combobox(form, textvariable=pay_var,
                     values=["Cash", "UPI", "Card"],
                     state="readonly", width=38).grid(row=3, column=1, sticky=W, padx=(12,0), pady=6)

        # Fare display
        fare_lbl = tk.Label(content, text="",
                            bg="white", fg="#0d6efd",
                            font=("Segoe UI", 12, "bold"))
        fare_lbl.pack(anchor=W, padx=24, pady=(12, 0))

        def update_fare(*args):
            i = type_box.current()
            if i >= 0:
                f = fares[i]
                fare_lbl.config(
                    text=f"Fare: ₹{f['fare_amount']}   |   Valid for {f['duration_days']} days"
                )
        type_box.bind("<<ComboboxSelected>>", update_fare)

        def do_apply():
            ti = type_box.current()
            if ti < 0:
                mb.showerror("Error", "Please select a pass type."); return
            try:
                issue_date = datetime.datetime.strptime(date_var.get().strip(), '%d-%m-%Y').date()
            except ValueError:
                mb.showerror("Error", "Invalid date. Use dd-mm-yyyy format."); return

            fare_rule = fares[ti]
            ri = route_box.current()
            route_id = None if ri <= 0 else routes_data[ri - 1]["route_id"]

            # Check existing active pass
            existing = run_query(
                "SELECT pass_code FROM passes WHERE user_id=? AND status='Active' LIMIT 1",
                (current_user["user_id"],), fetch=True
            )
            if existing:
                mb.showerror("Already Active",
                             "You already have an active pass: " + existing[0]['pass_code'] + ".\n"
                             "It must expire or be revoked before applying for a new one.")
                return

            expiry = issue_date + datetime.timedelta(days=fare_rule["duration_days"])
            code   = "BP-" + ''.join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=6))
            txn    = "TXN-" + datetime.date.today().strftime("%Y%m%d") + "-" + \
                     ''.join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=6))

            results = run_transaction([
                ("""INSERT INTO passes
                   (pass_code, user_id, route_id, fare_id, pass_type,
                    issue_date, expiry_date, fare_paid, status, issued_by)
                   VALUES (?,?,?,?,?,?,?,?,'Active',?)""",
                 (code, current_user["user_id"], route_id,
                  fare_rule["fare_id"], fare_rule["pass_type"],
                  str(issue_date), str(expiry),
                  fare_rule["fare_amount"], current_user["user_id"])),
            ])
            pass_id = results[0]
            run_transaction([
                ("""INSERT INTO payments
                   (txn_reference, user_id, transaction_type,
                    reference_id, amount, payment_method, payment_status)
                   VALUES (?,?,'Pass',?,?,?,'Success')""",
                 (txn, current_user["user_id"], pass_id,
                  fare_rule["fare_amount"], pay_var.get())),
            ])
            msg = ("Pass Code  :  " + code + "\n" +
                   "Type       :  " + fare_rule['pass_type'] + "\n" +
                   "Valid      :  " + issue_date.strftime('%d-%m-%Y') + "  to  " + expiry.strftime('%d-%m-%Y') + "\n" +
                   "Fare Paid  :  Rs." + str(fare_rule['fare_amount']) + "\n" +
                   "Payment    :  " + pay_var.get() + "\n\n" +
                   "Your pass is now Active.")
            mb.showinfo("Pass Issued!", msg)
            set_active(btn_passes)
            page_passes()

        ttk.Button(content, text="  Apply for Pass  ",
                   bootstyle=PRIMARY,
                   command=do_apply).pack(anchor=W, padx=24, pady=16)

        ttk.Button(content, text="← Back to Routes",
                   bootstyle=SECONDARY,
                   command=lambda: [set_active(btn_routes), page_routes()]
                   ).pack(anchor=W, padx=24)

    # ── BUY TICKET ───────────────────────
    def page_buy_ticket(preselect_route_id=None):
        clear_content()
        from db_connection import run_query, run_transaction
        import datetime, random

        tk.Label(content, text="Buy Ticket",
                 bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=24, pady=(20, 4))
        tk.Label(content,
                 text="Fill in your journey details and click Buy Ticket.",
                 bg="white", fg="gray").pack(anchor=W, padx=24, pady=(0, 16))

        form = tk.Frame(content, bg="white")
        form.pack(fill=X, padx=24)

        routes_data = run_query("SELECT * FROM routes ORDER BY route_number", fetch=True)
        route_labels = [f"{r['route_number']} — {r['route_name']}" for r in routes_data]

        # Route
        tk.Label(form, text="Route *", bg="white", anchor=W).grid(row=0, column=0, sticky=W, pady=6)
        route_var = tk.StringVar()
        route_box = ttk.Combobox(form, textvariable=route_var,
                                 values=route_labels, state="readonly", width=38)
        route_box.grid(row=0, column=1, sticky=W, padx=(12,0), pady=6)
        if preselect_route_id:
            for i, r in enumerate(routes_data):
                if r["route_id"] == preselect_route_id:
                    route_box.current(i); break
        route_box.bind("<<ComboboxSelected>>", lambda e: update_fare())

        # Boarding stop
        tk.Label(form, text="Boarding Stop *", bg="white", anchor=W).grid(row=1, column=0, sticky=W, pady=6)
        from_var = tk.StringVar()
        ttk.Entry(form, textvariable=from_var, width=40).grid(row=1, column=1, sticky=W, padx=(12,0), pady=6)

        # Destination stop
        tk.Label(form, text="Destination Stop *", bg="white", anchor=W).grid(row=2, column=0, sticky=W, pady=6)
        to_var = tk.StringVar()
        ttk.Entry(form, textvariable=to_var, width=40).grid(row=2, column=1, sticky=W, padx=(12,0), pady=6)

        # Ticket type
        tk.Label(form, text="Ticket Type *", bg="white", anchor=W).grid(row=3, column=0, sticky=W, pady=6)
        type_var = tk.StringVar(value="Single")
        type_box = ttk.Combobox(form, textvariable=type_var,
                                values=["Single", "Return", "Day Pass"],
                                state="readonly", width=38)
        type_box.grid(row=3, column=1, sticky=W, padx=(12,0), pady=6)
        type_box.bind("<<ComboboxSelected>>", lambda e: update_fare())

        # Passengers
        tk.Label(form, text="Passengers *", bg="white", anchor=W).grid(row=4, column=0, sticky=W, pady=6)
        pax_var = tk.StringVar(value="1")
        pax_entry = ttk.Entry(form, textvariable=pax_var, width=10)
        pax_entry.grid(row=4, column=1, sticky=W, padx=(12,0), pady=6)
        pax_var.trace_add("write", lambda *a: update_fare())

        # Travel date
        tk.Label(form, text="Travel Date * (dd-mm-yyyy)", bg="white", anchor=W).grid(row=5, column=0, sticky=W, pady=6)
        date_var = tk.StringVar(value=datetime.date.today().strftime('%d-%m-%Y'))
        ttk.Entry(form, textvariable=date_var, width=40).grid(row=5, column=1, sticky=W, padx=(12,0), pady=6)

        # Payment
        tk.Label(form, text="Payment Method *", bg="white", anchor=W).grid(row=6, column=0, sticky=W, pady=6)
        pay_var = tk.StringVar(value="Cash")
        ttk.Combobox(form, textvariable=pay_var,
                     values=["Cash", "UPI", "Card"],
                     state="readonly", width=38).grid(row=6, column=1, sticky=W, padx=(12,0), pady=6)

        # Fare display
        fare_lbl = tk.Label(content, text="Total Fare: —",
                            bg="white", fg="#198754",
                            font=("Segoe UI", 12, "bold"))
        fare_lbl.pack(anchor=W, padx=24, pady=(12, 0))

        def update_fare(*args):
            ri = route_box.current()
            if ri < 0:
                return
            try:
                pax  = int(pax_var.get())
                dist = float(routes_data[ri]["distance_km"])
                rate_rows = run_query(
                    "SELECT per_km_rate FROM fare_rules WHERE pass_type='Daily'", fetch=True)
                rate = float(rate_rows[0]["per_km_rate"]) if rate_rows else 2.0
                base = max(round(dist * rate, 2), 8.0)
                mult = {"Single": 1.0, "Return": 1.8, "Day Pass": 2.5}.get(type_var.get(), 1.0)
                total = round(base * mult * pax, 2)
                fare_lbl.config(text=f"Total Fare: ₹{total}  ({type_var.get()} × {pax} passenger(s))")
            except Exception:
                fare_lbl.config(text="Total Fare: —")

        def do_buy():
            ri = route_box.current()
            if ri < 0:
                mb.showerror("Error", "Please select a route."); return
            from_stop = from_var.get().strip()
            to_stop   = to_var.get().strip()
            if not from_stop:
                mb.showerror("Error", "Boarding stop is required."); return
            if not to_stop:
                mb.showerror("Error", "Destination stop is required."); return
            if from_stop.lower() == to_stop.lower():
                mb.showerror("Error", "Boarding and destination cannot be the same."); return
            try:
                pax = int(pax_var.get())
                if pax < 1 or pax > 50: raise ValueError
            except ValueError:
                mb.showerror("Error", "Passengers must be between 1 and 50."); return
            try:
                travel_date = datetime.datetime.strptime(date_var.get().strip(), '%d-%m-%Y').date()
            except ValueError:
                mb.showerror("Error", "Invalid date. Use dd-mm-yyyy format."); return
            if travel_date < datetime.date.today():
                mb.showerror("Error", "Travel date cannot be in the past."); return

            route    = routes_data[ri]
            ttype    = type_var.get()
            dist     = float(route["distance_km"])
            rate_rows = run_query(
                "SELECT per_km_rate FROM fare_rules WHERE pass_type='Daily'", fetch=True)
            rate     = float(rate_rows[0]["per_km_rate"]) if rate_rows else 2.0
            base     = max(round(dist * rate, 2), 8.0)
            mult     = {"Single": 1.0, "Return": 1.8, "Day Pass": 2.5}.get(ttype, 1.0)
            fare_pp  = round(base * mult, 2)
            total    = round(fare_pp * pax, 2)

            code  = "TK-" + ''.join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=6))
            txn   = "TXN-" + datetime.date.today().strftime("%Y%m%d") + "-" + \
                    ''.join(random.choices("ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789", k=6))

            results = run_transaction([
                ("""INSERT INTO tickets
                   (ticket_code, user_id, route_id, boarding_stop, destination_stop,
                    ticket_type, passengers, fare_per_person, total_fare,
                    travel_date, status, issued_by)
                   VALUES (?,?,?,?,?,?,?,?,?,?,'Active',?)""",
                 (code, current_user["user_id"], route["route_id"],
                  from_stop, to_stop, ttype, pax,
                  fare_pp, total, str(travel_date), current_user["user_id"])),
            ])
            ticket_id = results[0]
            run_transaction([
                ("""INSERT INTO payments
                   (txn_reference, user_id, transaction_type,
                    reference_id, amount, payment_method, payment_status)
                   VALUES (?,?,'Ticket',?,?,?,'Success')""",
                 (txn, current_user["user_id"], ticket_id, total, pay_var.get())),
            ])
            msg = ("Ticket Code  :  " + code + "\n" +
                   "Route        :  " + route['route_number'] + " " + route['route_name'] + "\n" +
                   "From         :  " + from_stop + "\n" +
                   "To           :  " + to_stop + "\n" +
                   "Type         :  " + ttype + "\n" +
                   "Passengers   :  " + str(pax) + "\n" +
                   "Total Fare   :  Rs." + str(total) + "\n" +
                   "Payment      :  " + pay_var.get() + "\n" +
                   "Travel Date  :  " + travel_date.strftime('%d-%m-%Y'))
            mb.showinfo("Ticket Issued!", msg)
            set_active(btn_tickets)
            page_tickets()

        ttk.Button(content, text="  Buy Ticket  ",
                   bootstyle=SUCCESS,
                   command=do_buy).pack(anchor=W, padx=24, pady=16)

        ttk.Button(content, text="← Back to Routes",
                   bootstyle=SECONDARY,
                   command=lambda: [set_active(btn_routes), page_routes()]
                   ).pack(anchor=W, padx=24)

    # ── MY PASSES ────────────────────────
    def page_passes():
        clear_content()
        from db_connection import run_query

        tk.Label(content, text="My Passes",
                 bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=24, pady=(20, 12))

        fr = tk.Frame(content, bg="white")
        fr.pack(fill=BOTH, expand=True, padx=24, pady=(0, 16))

        cols   = ("Pass Code", "Type", "Route",
                  "Issue Date", "Expiry Date", "Fare", "Status")
        widths = (120, 100, 110, 110, 110, 90, 90)

        tree = ttk.Treeview(fr, columns=cols, show="headings", bootstyle=INFO)
        for col, w in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor=CENTER)

        vsb = ttk.Scrollbar(fr, orient=VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        fr.rowconfigure(0, weight=1)
        fr.columnconfigure(0, weight=1)

        try:
            rows = run_query(
                """SELECT p.pass_code, p.pass_type,
                          COALESCE(r.route_number, 'All Routes') AS route,
                          p.issue_date, p.expiry_date, p.fare_paid, p.status,
                          p.pass_id
                   FROM   passes p
                   LEFT JOIN routes r ON p.route_id = r.route_id
                   WHERE  p.user_id = ?
                   ORDER  BY p.created_at DESC""",
                (current_user["user_id"],), fetch=True
            )
            if not rows:
                tk.Label(fr, text="No passes found.",
                         fg="gray").grid(row=0, column=0, pady=30)
            for p in rows:
                tag = p["status"].lower()
                _idate = datetime.datetime.strptime(str(p["issue_date"]), '%Y-%m-%d').strftime('%d-%m-%Y') if p["issue_date"] else "—"
                _edate = datetime.datetime.strptime(str(p["expiry_date"]), '%Y-%m-%d').strftime('%d-%m-%Y') if p["expiry_date"] else "—"
                tree.insert("", END, iid=str(p["pass_id"]), tags=(tag,), values=(
                    p["pass_code"], p["pass_type"], p["route"],
                    _idate, _edate,
                    "Rs." + str(p["fare_paid"]), p["status"]
                ))
            tree.tag_configure("active",  background="#d1e7dd", foreground="#0f5132")
            tree.tag_configure("expired", background="#f8d7da", foreground="#842029")
            tree.tag_configure("revoked", background="#e2e3e5", foreground="#41464b")
        except Exception as e:
            tk.Label(content, text=str(e), fg="red", bg="white").pack(padx=24)

        def print_pass_pdf():
            sel = tree.selection()
            if not sel:
                mb.showwarning("No Selection", "Please select a pass to print.")
                return
            pass_id = int(sel[0])
            try:
                import os, subprocess, sys
                from pdf_generator import generate_pass_pdf
                rows2 = run_query("""
                    SELECT p.*, u.full_name AS commuter_name, u.mobile AS commuter_mobile,
                           COALESCE(r.route_number,'All Routes') AS route,
                           pay.payment_method
                    FROM passes p
                    JOIN users u ON p.user_id = u.user_id
                    LEFT JOIN routes r ON p.route_id = r.route_id
                    LEFT JOIN payments pay ON pay.reference_id = p.pass_id
                        AND pay.transaction_type IN ('Pass','Renewal')
                    WHERE p.pass_id = ?
                    ORDER BY pay.payment_date DESC LIMIT 1
                """, (pass_id,), fetch=True)
                if not rows2:
                    mb.showerror("Error", "Pass not found."); return
                p2 = rows2[0]
                filepath = generate_pass_pdf({
                    "pass_code"       : p2["pass_code"],
                    "commuter_name"   : p2["commuter_name"],
                    "commuter_mobile" : p2["commuter_mobile"],
                    "pass_type"       : p2["pass_type"],
                    "route"           : p2["route"],
                    "issue_date"      : str(p2["issue_date"]),
                    "expiry_date"     : str(p2["expiry_date"]),
                    "fare_paid"       : p2["fare_paid"],
                    "payment_method"  : p2.get("payment_method","Cash"),
                    "status"          : p2["status"],
                })
                mb.showinfo("PDF Saved", "Pass PDF saved to Desktop:\n" + filepath)
                if sys.platform == "win32":
                    os.startfile(filepath)
                elif sys.platform == "darwin":
                    subprocess.call(["open", filepath])
                else:
                    subprocess.call(["xdg-open", filepath])
            except Exception as e:
                mb.showerror("PDF Error", str(e))

        ttk.Button(content, text="🖨  Print Selected Pass as PDF",
                   bootstyle=INFO,
                   command=print_pass_pdf).pack(anchor=W, padx=24, pady=(8,16))

    # ── MY TICKETS ───────────────────────
    def page_tickets():
        clear_content()
        from db_connection import run_query

        tk.Label(content, text="My Tickets",
                 bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=24, pady=(20, 12))

        fr = tk.Frame(content, bg="white")
        fr.pack(fill=BOTH, expand=True, padx=24, pady=(0, 16))

        cols   = ("Ticket Code", "Route", "From", "To",
                  "Type", "Pax", "Fare", "Travel Date", "Status")
        widths = (110, 80, 120, 120, 80, 40, 80, 110, 80)

        tree = ttk.Treeview(fr, columns=cols, show="headings", bootstyle=INFO)
        for col, w in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor=CENTER)

        vsb = ttk.Scrollbar(fr, orient=VERTICAL,   command=tree.yview)
        hsb = ttk.Scrollbar(fr, orient=HORIZONTAL, command=tree.xview)
        tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        fr.rowconfigure(0, weight=1)
        fr.columnconfigure(0, weight=1)

        try:
            rows = run_query(
                """SELECT t.ticket_code, r.route_number,
                          t.boarding_stop, t.destination_stop,
                          t.ticket_type, t.passengers, t.total_fare,
                          t.travel_date, t.status, t.ticket_id,
                          t.fare_per_person, r.route_name
                   FROM   tickets t
                   JOIN   routes  r ON t.route_id = r.route_id
                   WHERE  t.user_id = ?
                   ORDER  BY t.issued_at DESC""",
                (current_user["user_id"],), fetch=True
            )
            if not rows:
                tk.Label(fr, text="No tickets found.",
                         fg="gray").grid(row=0, column=0, pady=30)
            for t in rows:
                tag = t["status"].lower()
                _tdate = datetime.datetime.strptime(str(t["travel_date"]), '%Y-%m-%d').strftime('%d-%m-%Y') if t["travel_date"] else "—"
                tree.insert("", END, iid=str(t["ticket_id"]), tags=(tag,), values=(
                    t["ticket_code"], t["route_number"],
                    t["boarding_stop"], t["destination_stop"],
                    t["ticket_type"], t["passengers"],
                    "Rs." + str(t["total_fare"]), _tdate, t["status"]
                ))
            tree.tag_configure("active",    background="#d1e7dd", foreground="#0f5132")
            tree.tag_configure("used",      background="#e2e3e5", foreground="#41464b")
            tree.tag_configure("cancelled", background="#f8d7da", foreground="#842029")
        except Exception as e:
            tk.Label(content, text=str(e), fg="red", bg="white").pack(padx=24)

        def print_ticket_pdf():
            sel = tree.selection()
            if not sel:
                mb.showwarning("No Selection", "Please select a ticket to print.")
                return
            ticket_id = int(sel[0])
            try:
                import os, subprocess, sys
                from pdf_generator import generate_ticket_pdf
                rows2 = run_query("""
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
                """, (ticket_id,), fetch=True)
                if not rows2:
                    mb.showerror("Error", "Ticket not found."); return
                t2 = rows2[0]
                filepath = generate_ticket_pdf({
                    "ticket_code"     : t2["ticket_code"],
                    "commuter_name"   : t2["commuter_name"],
                    "route_number"    : t2["route_number"],
                    "route_name"      : t2["route_name"],
                    "boarding_stop"   : t2["boarding_stop"],
                    "destination_stop": t2["destination_stop"],
                    "ticket_type"     : t2["ticket_type"],
                    "passengers"      : t2["passengers"],
                    "fare_per_person" : t2["fare_per_person"],
                    "total_fare"      : t2["total_fare"],
                    "travel_date"     : str(t2["travel_date"]),
                    "payment_method"  : t2.get("payment_method","Cash"),
                    "status"          : t2["status"],
                })
                mb.showinfo("PDF Saved", "Ticket PDF saved to Desktop:\n" + filepath)
                if sys.platform == "win32":
                    os.startfile(filepath)
                elif sys.platform == "darwin":
                    subprocess.call(["open", filepath])
                else:
                    subprocess.call(["xdg-open", filepath])
            except Exception as e:
                mb.showerror("PDF Error", str(e))

        ttk.Button(content, text="🖨  Print Selected Ticket as PDF",
                   bootstyle=INFO,
                   command=print_ticket_pdf).pack(anchor=W, padx=24, pady=(8,16))

    # ── PAYMENT HISTORY ──────────────────
    def page_payments():
        clear_content()
        from db_connection import run_query

        tk.Label(content, text="Payment History",
                 bg="white",
                 font=("Segoe UI", 14, "bold")).pack(anchor=W, padx=24, pady=(20, 12))

        fr = tk.Frame(content, bg="white")
        fr.pack(fill=BOTH, expand=True, padx=24, pady=(0, 16))

        cols   = ("Txn Reference", "Type", "Amount",
                  "Method", "Status", "Date")
        widths = (160, 100, 90, 90, 90, 160)

        tree = ttk.Treeview(fr, columns=cols, show="headings", bootstyle=INFO)
        for col, w in zip(cols, widths):
            tree.heading(col, text=col)
            tree.column(col, width=w, anchor=CENTER)

        vsb = ttk.Scrollbar(fr, orient=VERTICAL, command=tree.yview)
        tree.configure(yscrollcommand=vsb.set)
        tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        fr.rowconfigure(0, weight=1)
        fr.columnconfigure(0, weight=1)

        try:
            rows = run_query(
                """SELECT txn_reference, transaction_type,
                          amount, payment_method,
                          payment_status, payment_date
                   FROM   payments
                   WHERE  user_id = ?
                   ORDER  BY payment_date DESC""",
                (current_user["user_id"],), fetch=True
            )
            if not rows:
                tk.Label(fr, text="No payment records found.",
                         fg="gray").grid(row=0, column=0, pady=30)
            for p in rows:
                tree.insert("", END, values=(
                    p["txn_reference"],
                    p["transaction_type"],
                    f"₹{p['amount']}",
                    p["payment_method"],
                    p["payment_status"],
                    datetime.datetime.strptime(str(p["payment_date"])[:19], '%Y-%m-%d %H:%M:%S').strftime('%d-%m-%Y %H:%M') if p["payment_date"] else "—"
                ))
        except Exception as e:
            tk.Label(content, text=str(e), fg="red", bg="white").pack(padx=24)

    # ── BUILD SIDEBAR BUTTONS ─────────────
    btn_home     = make_nav_btn("🏠", "Home",             page_home)
    btn_routes   = make_nav_btn("🗺",  "View Routes",      page_routes)
    btn_apply    = make_nav_btn("🎫", "Apply for Pass",   page_apply_pass)
    btn_ticket   = make_nav_btn("🎟",  "Buy Ticket",       page_buy_ticket)
    btn_passes   = make_nav_btn("📋", "My Passes",        page_passes)
    btn_tickets  = make_nav_btn("🧾", "My Tickets",       page_tickets)
    btn_payments = make_nav_btn("💳", "Payment History",  page_payments)

    # Load home by default + highlight it
    set_active(btn_home)
    page_home()

# =========================================
#  ENTRY POINT

def _show_about():
    """Display an About dialog with project details."""
    mb.showinfo(
        "About Bus System",
        "Bus System — Bus Pass & Ticket Management System\n\n"
        "Version  :  1.0\n"
        "Database :  SQLite 3\n"
        "GUI      :  Tkinter + ttkbootstrap\n"
        "PDF      :  ReportLab\n\n"
        "Built as a college project demonstrating\n"
        "Python, SQL, OOP, and GUI programming."
    )


# =========================================

if __name__ == "__main__":

    # Create root window first so messagebox dialogs work correctly
    root = ttk.Window(
        title     = "Bus System — Bus Pass & Ticket System",
        themename = "cosmo"
    )
    root.geometry("480x580")
    root.withdraw()  # hide until ready

    if not test_connection():
        mb.showerror("Database Error",
                     "Cannot connect to SQLite database.\n\n"
                     "Check:\n• bus_pass_system.db file exists\n"
                     "• File is not locked by another process")
        root.destroy()
        exit()

    run_schema()

    root.deiconify()
    root.place_window_center()

    show_login()
    root.mainloop()
