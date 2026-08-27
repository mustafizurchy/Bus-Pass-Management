# =========================================
#  route_management.py
#  Admin GUI for managing bus routes:
#  add, edit, delete routes and view
#  intermediate stops.
# =========================================

import tkinter as tk
import ttkbootstrap as ttk
from ttkbootstrap.constants import *
from ttkbootstrap.dialogs import Messagebox
from route_controller import (
    add_route, edit_route, remove_route,
    get_all_routes, get_route
)


class RouteManagement(ttk.Frame):
    """Admin screen for managing all bus routes (add, edit, delete, view stops)."""

    def __init__(self, parent, **kwargs):
        super().__init__(parent, **kwargs)
        self._build_ui()
        self._load_table()

    # ------------------------------------------
    #  UI
    # ------------------------------------------

    def _build_ui(self):

        # Top bar
        top = ttk.Frame(self)
        top.pack(fill=X, padx=20, pady=(20, 10))

        ttk.Label(top, text="Route Management",
                  font=("Segoe UI", 15, "bold")).pack(side=LEFT)

        ttk.Button(top, text="+ Add Route",
                   bootstyle=PRIMARY,
                   command=self._open_add).pack(side=RIGHT)

        # Search
        sf = ttk.Frame(self)
        sf.pack(fill=X, padx=20, pady=(0, 10))

        ttk.Label(sf, text="Search:").pack(side=LEFT, padx=(0, 6))
        self._search = tk.StringVar()
        self._search.trace_add("write", lambda *_: self._load_table())
        ttk.Entry(sf, textvariable=self._search, width=30).pack(side=LEFT)

        ttk.Button(sf, text="Refresh",
                   bootstyle=SECONDARY,
                   command=self._load_table).pack(side=LEFT, padx=8)

        # Table
        tf = ttk.Frame(self)
        tf.pack(fill=BOTH, expand=True, padx=20)

        cols = ("route_number", "route_name", "origin", "destination",
                "distance_km", "frequency_min", "first_bus", "last_bus", "total_trips")

        self._tree = ttk.Treeview(tf, columns=cols,
                                  show="headings",
                                  bootstyle=INFO,
                                  selectmode="browse")

        headers = {
            "route_number" : ("No.",         70),
            "route_name"   : ("Route Name", 170),
            "origin"       : ("Origin",     120),
            "destination"  : ("Destination",120),
            "distance_km"  : ("Dist(km)",    80),
            "frequency_min": ("Freq(min)",   80),
            "first_bus"    : ("First Bus",   80),
            "last_bus"     : ("Last Bus",    80),
            "total_trips"  : ("Trips/Day",   80),
        }

        for col, (text, width) in headers.items():
            self._tree.heading(col, text=text,
                               command=lambda c=col: self._sort(c))
            self._tree.column(col, width=width, anchor=CENTER)

        vsb = ttk.Scrollbar(tf, orient=VERTICAL,   command=self._tree.yview)
        hsb = ttk.Scrollbar(tf, orient=HORIZONTAL, command=self._tree.xview)
        self._tree.configure(yscrollcommand=vsb.set, xscrollcommand=hsb.set)

        self._tree.grid(row=0, column=0, sticky="nsew")
        vsb.grid(row=0, column=1, sticky="ns")
        hsb.grid(row=1, column=0, sticky="ew")
        tf.rowconfigure(0, weight=1)
        tf.columnconfigure(0, weight=1)

        # Action buttons
        bf = ttk.Frame(self)
        bf.pack(fill=X, padx=20, pady=12)

        ttk.Button(bf, text="✏  Edit",
                   bootstyle=WARNING,
                   command=self._open_edit).pack(side=LEFT, padx=(0, 8))

        ttk.Button(bf, text="🗑  Delete",
                   bootstyle=DANGER,
                   command=self._delete).pack(side=LEFT, padx=(0, 8))

        ttk.Button(bf, text="👁  View Stops",
                   bootstyle=INFO,
                   command=self._view_stops).pack(side=LEFT)

        self._count = tk.StringVar()
        ttk.Label(bf, textvariable=self._count,
                  foreground="gray").pack(side=RIGHT)

    # ------------------------------------------
    #  LOAD TABLE
    # ------------------------------------------

    def _load_table(self):
        for row in self._tree.get_children():
            self._tree.delete(row)

        routes = get_all_routes()
        q      = self._search.get().lower().strip()
        count  = 0

        for r in routes:
            if q and not any(q in str(r.get(f, "")).lower()
                             for f in ("route_number", "route_name",
                                       "origin", "destination")):
                continue

            self._tree.insert("", END, iid=str(r["route_id"]), values=(
                r["route_number"],
                r["route_name"],
                r["origin"],
                r["destination"],
                r["distance_km"],
                r["frequency_min"],
                str(r["first_bus"]),
                str(r["last_bus"]),
                r["total_trips"] or "—",
            ))
            count += 1

        self._count.set(f"{count} route(s)")

    # ------------------------------------------
    #  HELPERS
    # ------------------------------------------

    def _selected_id(self):
        sel = self._tree.selection()
        if not sel:
            Messagebox.show_warning("Select a route first.", title="No Selection")
            return None
        return int(sel[0])

    def _sort(self, col):
        items = [(self._tree.set(k, col), k)
                 for k in self._tree.get_children()]
        items.sort()
        for i, (_, k) in enumerate(items):
            self._tree.move(k, "", i)

    # ------------------------------------------
    #  ADD
    # ------------------------------------------

    def _open_add(self):
        RouteForm(self, title="Add New Route",
                  on_save=self._save_add)

    def _save_add(self, data):
        ok, result = add_route(**data)
        if ok:
            Messagebox.show_info("Route added successfully!", title="Success")
            self._load_table()
            return True
        else:
            Messagebox.show_error(result, title="Error")
            return False

    # ------------------------------------------
    #  EDIT
    # ------------------------------------------

    def _open_edit(self):
        rid = self._selected_id()
        if rid is None:
            return
        route = get_route(rid)
        RouteForm(self, title="Edit Route",
                  route_data=route,
                  on_save=lambda d: self._save_edit(rid, d))

    def _save_edit(self, rid, data):
        ok, result = edit_route(rid, **data)
        if ok:
            Messagebox.show_info("Route updated successfully!", title="Success")
            self._load_table()
            return True
        else:
            Messagebox.show_error(result, title="Error")
            return False

    # ------------------------------------------
    #  DELETE
    # ------------------------------------------

    def _delete(self):
        rid = self._selected_id()
        if rid is None:
            return
        route = get_route(rid)

        confirm = Messagebox.yesno(
            f"Delete  '{route['route_number']} – {route['route_name']}'?\nThis cannot be undone.",
            title="Confirm Delete"
        )
        if confirm != "Yes":
            return

        ok, msg = remove_route(rid)
        if ok:
            Messagebox.show_info(msg, title="Deleted")
            self._load_table()
        else:
            Messagebox.show_error(msg, title="Cannot Delete")

    # ------------------------------------------
    #  VIEW STOPS
    # ------------------------------------------

    def _view_stops(self):
        rid = self._selected_id()
        if rid is None:
            return
        route = get_route(rid)
        stops = [s.strip() for s in (route.get("stops") or "").split(",") if s.strip()]

        win = tk.Toplevel(self)
        win.title(f"Stops — {route['route_number']}")
        win.geometry("380x320")
        win.resizable(False, False)

        ttk.Label(win,
                  text=f"{route['route_number']}  {route['route_name']}",
                  font=("Segoe UI", 11, "bold")).pack(pady=(16, 4))

        ttk.Label(win,
                  text=f"{route['origin']}  →  {route['destination']}",
                  foreground="gray").pack()

        lf = ttk.LabelFrame(win, text="Intermediate Stops", padding=10)
        lf.pack(fill=BOTH, expand=True, padx=20, pady=12)

        if not stops:
            ttk.Label(lf, text="No intermediate stops recorded.",
                      foreground="gray").pack()
        else:
            for i, s in enumerate(stops, 1):
                ttk.Label(lf, text=f"  {i}.   {s}").pack(anchor=W, pady=2)

        ttk.Button(win, text="Close", command=win.destroy).pack(pady=(0, 12))


# =========================================
#  FORM DIALOG  (Add + Edit share this)
# =========================================

class RouteForm(tk.Toplevel):
    """Reusable modal dialog for adding or editing a route."""

    def __init__(self, parent, title, on_save, route_data=None):
        super().__init__(parent)
        self.title(title)
        self.geometry("500x600")
        self.resizable(True, True)
        self.grab_set()

        self._on_save    = on_save
        self._route_data = route_data or {}
        self._vars       = {}

        self._build()
        self._prefill()

    def _build(self):
        # Scrollable wrapper
        _canvas = tk.Canvas(self, highlightthickness=0)
        _sb = ttk.Scrollbar(self, orient=VERTICAL, command=_canvas.yview)
        _inner = tk.Frame(_canvas)

        _inner.bind("<Configure>", lambda e: _canvas.configure(scrollregion=_canvas.bbox("all")))
        _canvas.create_window((0, 0), window=_inner, anchor="nw")
        _canvas.configure(yscrollcommand=_sb.set)

        _canvas.pack(side=LEFT, fill=BOTH, expand=True)
        _sb.pack(side=RIGHT, fill=Y)

        def _mw(event):
            try: _canvas.yview_scroll(int(-1 * (event.delta / 120)), "units")
            except: pass
        _canvas.bind_all("<MouseWheel>", _mw)
        self.bind("<Destroy>", lambda e: _canvas.unbind_all("<MouseWheel>") if e.widget == self else None)

        def _resize(event):
            _canvas.itemconfig(_canvas.find_withtag("all")[0], width=event.width)
        _canvas.bind("<Configure>", _resize)

        ttk.Label(_inner, text=self.title(),
                  font=("Segoe UI", 12, "bold")).pack(pady=(16, 10))

        form = ttk.Frame(_inner, padding=(30, 0))
        form.pack(fill=BOTH, expand=True)

        fields = [
            ("route_number",  "Route Number *",           "e.g.  R-01"),
            ("route_name",    "Route Name *",              "e.g.  Name of the route"),
            ("origin",        "Origin  (Start) *",         "Starting stop"),
            ("destination",   "Destination  (End) *",      "Ending stop"),
            ("distance_km",   "Distance (km) *",           "e.g.  12"),
            ("stops",         "Intermediate Stops",        "Stop A, Stop B, Stop C"),
            ("frequency_min", "Frequency (minutes) *",     "e.g.  15"),
            ("first_bus",     "First Bus Time *",          "HH:MM  e.g.  05:30"),
            ("last_bus",      "Last Bus Time *",           "HH:MM  e.g.  22:00"),
        ]

        for key, label, hint in fields:
            row = ttk.Frame(form)
            row.pack(fill=X, pady=5)

            ttk.Label(row, text=label, width=24, anchor=W).pack(side=LEFT)

            var = tk.StringVar()
            self._vars[key] = var
            ttk.Entry(row, textvariable=var, width=22).pack(side=LEFT)

            ttk.Label(row, text=hint,
                      foreground="gray",
                      font=("Segoe UI", 8)).pack(side=LEFT, padx=6)

        # Buttons
        bf = ttk.Frame(_inner)
        bf.pack(fill=X, padx=30, pady=16)

        ttk.Button(bf, text="Cancel",
                   bootstyle=SECONDARY,
                   command=self.destroy).pack(side=RIGHT, padx=(8, 0))

        ttk.Button(bf, text="  Save  ",
                   bootstyle=SUCCESS,
                   command=self._submit).pack(side=RIGHT)

    def _prefill(self):
        for key in self._vars:
            val = self._route_data.get(key, "")
            self._vars[key].set("" if val is None else str(val))

    def _submit(self):
        data = {k: v.get() for k, v in self._vars.items()}
        result = self._on_save(data)
        if result:
            self.destroy()
