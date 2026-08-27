# =========================================
#  route_controller.py
#  Business logic for route operations:
#  validation, CRUD queries, and auto-
#  calculation of daily trip counts.
# =========================================

import logging
from db_connection import run_query

logger = logging.getLogger(__name__)


# ── Route DB Queries (was route_model.py) ─

def insert_route(route_number, route_name, origin, destination,
                 distance_km, stops, frequency_min,
                 first_bus, last_bus, total_trips):
    """Insert a new route into the database and return the new route_id."""
    sql = """
        INSERT INTO routes
            (route_number, route_name, origin, destination,
             distance_km, stops, frequency_min,
             first_bus, last_bus, total_trips)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
    """
    return run_query(sql, (
        route_number, route_name, origin, destination,
        distance_km, stops, frequency_min,
        first_bus, last_bus, total_trips
    ))


def fetch_all_routes():
    """Return all routes ordered by route number."""
    return run_query("SELECT * FROM routes ORDER BY route_number", fetch=True)


def fetch_route_by_id(route_id):
    """Fetch a single route by its ID, or None if not found."""
    rows = run_query(
        "SELECT * FROM routes WHERE route_id = ?",
        (route_id,), fetch=True
    )
    return rows[0] if rows else None


def route_number_exists(route_number, exclude_id=None):
    """Check if a route number is already in use (optionally excluding one route)."""
    if exclude_id:
        rows = run_query(
            "SELECT COUNT(*) AS cnt FROM routes WHERE route_number = ? AND route_id != ?",
            (route_number, exclude_id), fetch=True
        )
    else:
        rows = run_query(
            "SELECT COUNT(*) AS cnt FROM routes WHERE route_number = ?",
            (route_number,), fetch=True
        )
    return rows[0]["cnt"] > 0


def update_route_db(route_id, route_number, route_name, origin, destination,
                    distance_km, stops, frequency_min,
                    first_bus, last_bus, total_trips):
    sql = """
        UPDATE routes SET
            route_number  = ?,
            route_name    = ?,
            origin        = ?,
            destination   = ?,
            distance_km   = ?,
            stops         = ?,
            frequency_min = ?,
            first_bus     = ?,
            last_bus      = ?,
            total_trips   = ?
        WHERE route_id = ?
    """
    return run_query(sql, (
        route_number, route_name, origin, destination,
        distance_km, stops, frequency_min,
        first_bus, last_bus, total_trips,
        route_id
    ))


def delete_route_db(route_id):
    return run_query(
        "DELETE FROM routes WHERE route_id = ?",
        (route_id,)
    )


# ── Validation ────────────────────────────

def _calc_trips(first_bus, last_bus, frequency_min):
    """Calculate total daily trips from first/last bus times and frequency."""
    try:
        fh, fm = map(int, first_bus.split(":"))
        lh, lm = map(int, last_bus.split(":"))
        total  = (lh * 60 + lm) - (fh * 60 + fm)
        if total <= 0 or frequency_min <= 0:
            return 1
        return (total // frequency_min) + 1
    except Exception:
        return 0


def _validate(route_number, route_name, origin, destination,
              distance_km, frequency_min, first_bus, last_bus):
    """Validate all route fields; returns (True, None) or (False, error_msg)."""
    if not route_number.strip():
        return False, "Route number is required."
    if not route_name.strip():
        return False, "Route name is required."
    if not origin.strip():
        return False, "Origin is required."
    if not destination.strip():
        return False, "Destination is required."
    if origin.strip().lower() == destination.strip().lower():
        return False, "Origin and destination cannot be the same."
    try:
        if float(distance_km) <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return False, "Distance must be a positive number."
    try:
        if int(frequency_min) <= 0:
            raise ValueError
    except (ValueError, TypeError):
        return False, "Frequency must be a positive number (minutes)."
    if not first_bus or not last_bus:
        return False, "First bus and last bus times are required."
    return True, None


# ── Public Functions ─────────────────────

def add_route(route_number, route_name, origin, destination,
              distance_km, stops, frequency_min, first_bus, last_bus):
    ok, err = _validate(route_number, route_name, origin, destination,
                        distance_km, frequency_min, first_bus, last_bus)
    if not ok:
        return False, err

    route_number = route_number.strip().upper()
    if route_number_exists(route_number):
        return False, f"Route number '{route_number}' already exists."

    trips = _calc_trips(first_bus, last_bus, int(frequency_min))

    rid = insert_route(
        route_number  = route_number,
        route_name    = route_name.strip(),
        origin        = origin.strip(),
        destination   = destination.strip(),
        distance_km   = float(distance_km),
        stops         = stops.strip() if stops else None,
        frequency_min = int(frequency_min),
        first_bus     = first_bus,
        last_bus      = last_bus,
        total_trips   = trips
    )
    return True, rid


def edit_route(route_id, route_number, route_name, origin, destination,
               distance_km, stops, frequency_min, first_bus, last_bus):
    ok, err = _validate(route_number, route_name, origin, destination,
                        distance_km, frequency_min, first_bus, last_bus)
    if not ok:
        return False, err

    route_number = route_number.strip().upper()
    if route_number_exists(route_number, exclude_id=route_id):
        return False, f"Route number '{route_number}' is already used."

    trips = _calc_trips(first_bus, last_bus, int(frequency_min))

    rows = update_route_db(
        route_id      = route_id,
        route_number  = route_number,
        route_name    = route_name.strip(),
        origin        = origin.strip(),
        destination   = destination.strip(),
        distance_km   = float(distance_km),
        stops         = stops.strip() if stops else None,
        frequency_min = int(frequency_min),
        first_bus     = first_bus,
        last_bus      = last_bus,
        total_trips   = trips
    )
    return True, rows


def remove_route(route_id):
    try:
        delete_route_db(route_id)
        return True, "Route deleted successfully."
    except Exception as e:
        if "foreign key" in str(e).lower():
            return False, "Cannot delete: passes or tickets are linked to this route."
        return False, f"Delete failed: {e}"


def get_all_routes():
    return fetch_all_routes()


def get_route(route_id):
    return fetch_route_by_id(route_id)
