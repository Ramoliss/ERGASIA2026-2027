"""Lerna Rooms – backend (Flask + SQLite).

Εκκίνηση:
    pip install -r requirements.txt
    python3 server.py

Το συμβόλαιο του API είναι στο README.md.
"""
import os
import random
import re
import sqlite3
from datetime import date, datetime

from flask import Flask, g, jsonify, request, send_from_directory, session
from werkzeug.security import check_password_hash, generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("LERNA_DB", os.path.join(BASE_DIR, "bookings.db"))

# Ο server σερβίρει ΜΟΝΟ αυτά τα αρχεία (και εικόνες από τον φάκελο img/).
PUBLIC_FILES = {
    "index.html",
    "rooms.html",
    "booking.html",
    "my-bookings.html",
    "contact.html",
    "login.html",
    "register.html",
    "style.css",
    "app.js",
    "account.js",
}
PUBLIC_DIRS = ("img/",)
ALLOWED_IMAGE_EXT = (".jpg", ".jpeg", ".png", ".webp", ".svg")

app = Flask(__name__, static_folder=None)
app.json.ensure_ascii = False
# Το κλειδί των sessions έρχεται από τη μεταβλητή περιβάλλοντος SECRET_KEY.
# Χωρίς αυτήν χρησιμοποιείται κλειδί ανάπτυξης, μόνο για δοκιμές.
app.secret_key = os.environ.get("SECRET_KEY") or "dev-only-key-change-me"
app.config.update(
    SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE="Lax",
    MAX_CONTENT_LENGTH=64 * 1024,
)

EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")
PHONE_RE = re.compile(r"^\+?[0-9][0-9 ]{8,16}[0-9]$")


# ---------------------------------------------------------------- βάση

def get_db():
    if "db" not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute("PRAGMA foreign_keys = ON")
    return g.db


@app.teardown_appcontext
def close_db(_exc):
    db = g.pop("db", None)
    if db is not None:
        db.close()


SEED_ROOMS = [
    ("Δίκλινο με θέα στη θάλασσα", "Δίκλινο", 2, 45.0,
     "Μπαλκόνι με θέα,Κλιματισμός,TV,Wi-Fi,Πετσέτες",
     "img/room-diklino.svg", "Δίκλινο δωμάτιο με μπαλκόνι και θέα στη θάλασσα"),
    ("Studio με κουζίνα", "Studio", 2, 50.0,
     "Μικρή κουζίνα,Κλιματισμός,TV,Wi-Fi,Πετσέτες",
     "img/room-studio.svg", "Studio με μικρή κουζίνα και χώρο καθιστικού"),
    ("Τρίκλινο με μπαλκόνι", "Τρίκλινο", 3, 55.0,
     "Μπαλκόνι με θέα,Κλιματισμός,TV,Wi-Fi,Μικρή κουζίνα",
     "img/room-triklino.svg", "Τρίκλινο δωμάτιο με μπαλκόνι"),
    ("Τετράκλινο οικογενειακό", "Τετράκλινο", 4, 65.0,
     "Μπαλκόνι με θέα,Κλιματισμός,TV,Wi-Fi,Μικρή κουζίνα",
     "img/room-tetraklino.svg", "Οικογενειακό δωμάτιο για τέσσερα άτομα"),
    ("Διαμέρισμα πέντε ατόμων", "Διαμέρισμα", 5, 75.0,
     "Μπαλκόνι με θέα,Κλιματισμός,TV,Wi-Fi,Κουζίνα",
     "img/room-diamerisma.svg", "Διαμέρισμα για πέντε άτομα με κουζίνα και μπαλκόνι"),
]


def init_db():
    """Δημιουργεί τους πίνακες και, αν τα δωμάτια είναι άδεια, τα ψεύτικα δεδομένα."""
    db = sqlite3.connect(DB_PATH)
    db.execute("PRAGMA foreign_keys = ON")
    db.executescript(
        """
        CREATE TABLE IF NOT EXISTS users (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            name          TEXT NOT NULL,
            email         TEXT NOT NULL UNIQUE,
            phone         TEXT NOT NULL,
            password_hash TEXT NOT NULL,
            created       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE TABLE IF NOT EXISTS rooms (
            id              INTEGER PRIMARY KEY AUTOINCREMENT,
            name            TEXT NOT NULL,
            type            TEXT NOT NULL,
            capacity        INTEGER NOT NULL CHECK (capacity > 0),
            price_per_night REAL NOT NULL CHECK (price_per_night > 0),
            amenities       TEXT NOT NULL DEFAULT '',
            image           TEXT NOT NULL DEFAULT '',
            image_alt       TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS bookings (
            id          INTEGER PRIMARY KEY AUTOINCREMENT,
            code        TEXT NOT NULL UNIQUE,
            user_id     INTEGER NOT NULL REFERENCES users(id),
            room_id     INTEGER NOT NULL REFERENCES rooms(id),
            checkin     TEXT NOT NULL,
            checkout    TEXT NOT NULL,
            guests      INTEGER NOT NULL CHECK (guests > 0),
            notes       TEXT NOT NULL DEFAULT '',
            total_price REAL NOT NULL,
            created     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            CHECK (checkout > checkin)
        );
        """
    )
    if db.execute("SELECT COUNT(*) FROM rooms").fetchone()[0] == 0:
        db.executemany(
            "INSERT INTO rooms (name, type, capacity, price_per_night, amenities, image, image_alt) "
            "VALUES (?, ?, ?, ?, ?, ?, ?)",
            SEED_ROOMS,
        )
    db.commit()
    db.close()


# ---------------------------------------------------------------- βοηθητικά

def error(message, status, fields=None):
    body = {"error": message}
    if fields:
        body["fields"] = fields
    return jsonify(body), status


def json_body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else None


def current_user():
    uid = session.get("user_id")
    if uid is None:
        return None
    return get_db().execute(
        "SELECT id, name, email, phone FROM users WHERE id = ?", (uid,)
    ).fetchone()


def user_json(row):
    return {"id": row["id"], "name": row["name"], "email": row["email"], "phone": row["phone"]}


def parse_date(value):
    if not isinstance(value, str):
        return None
    try:
        return date.fromisoformat(value)
    except ValueError:
        return None


def parse_int(value):
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str) and value.strip().isdigit():
        return int(value.strip())
    return None


def nights_between(checkin, checkout):
    return (date.fromisoformat(checkout) - date.fromisoformat(checkin)).days


def is_taken(db, room_id, checkin, checkout, ignore_code=None):
    """Επικάλυψη: existing.checkin < new.checkout ΚΑΙ existing.checkout > new.checkin."""
    sql = (
        "SELECT 1 FROM bookings WHERE room_id = ? AND checkin < ? AND checkout > ?"
    )
    params = [room_id, checkout, checkin]
    if ignore_code:
        sql += " AND code != ?"
        params.append(ignore_code)
    return db.execute(sql, params).fetchone() is not None


def validate_stay(checkin_raw, checkout_raw, guests_raw, room=None):
    """Επιστρέφει (checkin, checkout, guests, fields) – fields = λεξικό σφαλμάτων ανά πεδίο."""
    fields = {}
    checkin = parse_date(checkin_raw)
    checkout = parse_date(checkout_raw)
    guests = parse_int(guests_raw)

    if checkin is None:
        fields["checkin"] = "Δώστε έγκυρη ημερομηνία άφιξης."
    elif checkin < date.today():
        fields["checkin"] = "Η ημερομηνία άφιξης δεν μπορεί να είναι στο παρελθόν."
    if checkout is None:
        fields["checkout"] = "Δώστε έγκυρη ημερομηνία αναχώρησης."
    elif checkin is not None and checkout <= checkin:
        fields["checkout"] = "Η αναχώρηση πρέπει να είναι μετά την άφιξη."

    if guests is None or guests < 1:
        fields["guests"] = "Δώστε αριθμό ατόμων (τουλάχιστον 1)."
    elif room is not None and guests > room["capacity"]:
        fields["guests"] = f"Το δωμάτιο φιλοξενεί έως {room['capacity']} άτομα."
    return checkin, checkout, guests, fields


def new_code(db):
    while True:
        code = f"LR-{random.randint(1000, 9999)}"
        if db.execute("SELECT 1 FROM bookings WHERE code = ?", (code,)).fetchone() is None:
            return code


def booking_json(row):
    return {
        "code": row["code"],
        "room_id": row["room_id"],
        "room_name": row["room_name"],
        "checkin": row["checkin"],
        "checkout": row["checkout"],
        "nights": nights_between(row["checkin"], row["checkout"]),
        "guests": row["guests"],
        "total_price": row["total_price"],
    }


# ---------------------------------------------------------------- σελίδες

@app.get("/")
def home():
    return send_from_directory(BASE_DIR, "index.html")


@app.get("/<path:name>")
def public_file(name):
    allowed = name in PUBLIC_FILES or (
        name.startswith(PUBLIC_DIRS)
        and ".." not in name
        and name.lower().endswith(ALLOWED_IMAGE_EXT)
    )
    if not allowed:
        return not_found(None)
    return send_from_directory(BASE_DIR, name)


# ---------------------------------------------------------------- δωμάτια

@app.get("/api/rooms")
def api_rooms():
    checkin_raw = request.args.get("checkin")
    checkout_raw = request.args.get("checkout")
    guests_raw = request.args.get("guests")

    checkin = checkout = None
    guests = None
    fields = {}
    if checkin_raw or checkout_raw:
        checkin, checkout = parse_date(checkin_raw), parse_date(checkout_raw)
        if checkin is None:
            fields["checkin"] = "Δώστε έγκυρη ημερομηνία άφιξης (ΕΕΕΕ-ΜΜ-ΗΗ)."
        if checkout is None:
            fields["checkout"] = "Δώστε έγκυρη ημερομηνία αναχώρησης (ΕΕΕΕ-ΜΜ-ΗΗ)."
        if checkin and checkout and checkout <= checkin:
            fields["checkout"] = "Η αναχώρηση πρέπει να είναι μετά την άφιξη."
    if guests_raw:
        guests = parse_int(guests_raw)
        if guests is None or guests < 1:
            fields["guests"] = "Δώστε αριθμό ατόμων (τουλάχιστον 1)."
    if fields:
        return error("Ελέγξτε τα στοιχεία αναζήτησης.", 400, fields)

    db = get_db()
    result = []
    for room in db.execute("SELECT * FROM rooms ORDER BY price_per_night, id"):
        available = True
        total = None
        if guests is not None and guests > room["capacity"]:
            available = False
        if checkin and checkout:
            if is_taken(db, room["id"], checkin.isoformat(), checkout.isoformat()):
                available = False
            total = round((checkout - checkin).days * room["price_per_night"], 2)
        result.append({
            "id": room["id"],
            "name": room["name"],
            "type": room["type"],
            "capacity": room["capacity"],
            "price_per_night": room["price_per_night"],
            "amenities": [a for a in room["amenities"].split(",") if a],
            "image": room["image"],
            "image_alt": room["image_alt"],
            "available": available,
            "total_price": total,
        })
    return jsonify(result), 200


# ---------------------------------------------------------------- λογαριασμοί

@app.post("/api/register")
def api_register():
    data = json_body()
    if data is None:
        return error("Μη έγκυρα δεδομένα.", 400)
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip().lower()
    phone = str(data.get("phone", "")).strip()
    password = data.get("password", "")
    password = password if isinstance(password, str) else ""

    fields = {}
    if not name or len(name) > 80:
        fields["name"] = "Δώστε ονοματεπώνυμο (έως 80 χαρακτήρες)."
    if not EMAIL_RE.match(email) or len(email) > 120:
        fields["email"] = "Δώστε έγκυρο email."
    if not PHONE_RE.match(phone):
        fields["phone"] = "Δώστε έγκυρο τηλέφωνο (μόνο ψηφία, προαιρετικά με +)."
    if len(password) < 8:
        fields["password"] = "Ο κωδικός πρέπει να έχει τουλάχιστον 8 χαρακτήρες."
    if fields:
        return error("Ελέγξτε τα στοιχεία της εγγραφής.", 400, fields)

    db = get_db()
    try:
        cur = db.execute(
            "INSERT INTO users (name, email, phone, password_hash) VALUES (?, ?, ?, ?)",
            (name, email, phone, generate_password_hash(password)),
        )
        db.commit()
    except sqlite3.IntegrityError:
        return error("Υπάρχει ήδη λογαριασμός με αυτό το email.", 409, {"email": "Το email χρησιμοποιείται ήδη."})
    session.clear()
    session["user_id"] = cur.lastrowid
    return jsonify({"id": cur.lastrowid, "name": name, "email": email, "phone": phone}), 201


@app.post("/api/login")
def api_login():
    data = json_body() or {}
    email = str(data.get("email", "")).strip().lower()
    password = data.get("password", "")
    password = password if isinstance(password, str) else ""
    row = get_db().execute(
        "SELECT id, name, email, phone, password_hash FROM users WHERE email = ?", (email,)
    ).fetchone()
    # Το ίδιο μήνυμα για λάθος email και λάθος κωδικό.
    if row is None or not check_password_hash(row["password_hash"], password):
        return error("Λάθος email ή κωδικός.", 401)
    session.clear()
    session["user_id"] = row["id"]
    return jsonify(user_json(row)), 200


@app.post("/api/logout")
def api_logout():
    session.clear()
    return jsonify({"message": "Αποσυνδεθήκατε."}), 200


@app.get("/api/me")
def api_me():
    user = current_user()
    if user is None:
        return error("Δεν έχετε συνδεθεί.", 401)
    return jsonify(user_json(user)), 200


# ---------------------------------------------------------------- κρατήσεις

BOOKING_SELECT = (
    "SELECT b.code, b.room_id, r.name AS room_name, b.checkin, b.checkout, "
    "b.guests, b.total_price, b.user_id "
    "FROM bookings b JOIN rooms r ON r.id = b.room_id "
)


@app.get("/api/my-bookings")
def api_my_bookings():
    user = current_user()
    if user is None:
        return error("Συνδεθείτε για να δείτε τις κρατήσεις σας.", 401)
    rows = get_db().execute(
        BOOKING_SELECT + "WHERE b.user_id = ? ORDER BY b.checkin, b.id", (user["id"],)
    ).fetchall()
    return jsonify([booking_json(r) for r in rows]), 200


@app.post("/api/bookings")
def api_create_booking():
    user = current_user()
    if user is None:
        return error("Συνδεθείτε για να κάνετε κράτηση.", 401)
    data = json_body()
    if data is None:
        return error("Μη έγκυρα δεδομένα.", 400)

    db = get_db()
    room_id = parse_int(data.get("room_id"))
    room = None
    if room_id is not None:
        room = db.execute("SELECT * FROM rooms WHERE id = ?", (room_id,)).fetchone()
    if room is None:
        return error("Το δωμάτιο δεν βρέθηκε.", 404)

    checkin, checkout, guests, fields = validate_stay(
        data.get("checkin"), data.get("checkout"), data.get("guests"), room
    )
    notes = data.get("notes", "")
    notes = notes.strip() if isinstance(notes, str) else ""
    if len(notes) > 500:
        fields["notes"] = "Οι σημειώσεις δεν μπορούν να ξεπερνούν τους 500 χαρακτήρες."
    if fields:
        return error("Ελέγξτε τα στοιχεία της κράτησης.", 400, fields)

    ci, co = checkin.isoformat(), checkout.isoformat()
    if is_taken(db, room["id"], ci, co):
        return error("Το δωμάτιο δεν είναι διαθέσιμο στις ημερομηνίες που επιλέξατε.", 409)

    total = round((checkout - checkin).days * room["price_per_night"], 2)
    code = new_code(db)
    db.execute(
        "INSERT INTO bookings (code, user_id, room_id, checkin, checkout, guests, notes, total_price) "
        "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
        (code, user["id"], room["id"], ci, co, guests, notes, total),
    )
    db.commit()
    return jsonify({"code": code, "total_price": total}), 201


def load_own_booking(code):
    """Επιστρέφει (booking, error_response). Ελέγχει 401, 404, 403."""
    user = current_user()
    if user is None:
        return None, error("Συνδεθείτε για να διαχειριστείτε τις κρατήσεις σας.", 401)
    booking = get_db().execute("SELECT * FROM bookings WHERE code = ?", (code,)).fetchone()
    if booking is None:
        return None, error("Η κράτηση δεν βρέθηκε.", 404)
    if booking["user_id"] != user["id"]:
        return None, error("Η κράτηση δεν ανήκει στον λογαριασμό σας.", 403)
    return booking, None


@app.put("/api/bookings/<code>")
def api_update_booking(code):
    booking, err = load_own_booking(code)
    if err:
        return err
    data = json_body()
    if data is None:
        return error("Μη έγκυρα δεδομένα.", 400)

    db = get_db()
    room = db.execute("SELECT * FROM rooms WHERE id = ?", (booking["room_id"],)).fetchone()
    checkin, checkout, guests, fields = validate_stay(
        data.get("checkin"), data.get("checkout"), data.get("guests"), room
    )
    if fields:
        return error("Ελέγξτε τα στοιχεία της κράτησης.", 400, fields)

    ci, co = checkin.isoformat(), checkout.isoformat()
    if is_taken(db, room["id"], ci, co, ignore_code=code):
        return error("Το δωμάτιο δεν είναι διαθέσιμο στις νέες ημερομηνίες.", 409)

    total = round((checkout - checkin).days * room["price_per_night"], 2)
    db.execute(
        "UPDATE bookings SET checkin = ?, checkout = ?, guests = ?, total_price = ? WHERE code = ?",
        (ci, co, guests, total, code),
    )
    db.commit()
    return jsonify({"message": "Η κράτηση ενημερώθηκε.", "total_price": total}), 200


@app.delete("/api/bookings/<code>")
def api_delete_booking(code):
    booking, err = load_own_booking(code)
    if err:
        return err
    db = get_db()
    db.execute("DELETE FROM bookings WHERE code = ?", (code,))
    db.commit()
    return jsonify({"message": "Η κράτηση ακυρώθηκε."}), 200


# ---------------------------------------------------------------- σφάλματα

@app.errorhandler(404)
def not_found(_e):
    if request.path.startswith("/api/"):
        return error("Η διαδρομή δεν βρέθηκε.", 404)
    return "Η σελίδα δεν βρέθηκε.", 404


@app.errorhandler(405)
def not_allowed(_e):
    return error("Μη επιτρεπτή μέθοδος.", 405)


@app.errorhandler(413)
def too_large(_e):
    return error("Το αίτημα είναι πολύ μεγάλο.", 413)


@app.errorhandler(500)
def server_error(_e):
    return error("Παρουσιάστηκε σφάλμα στον server.", 500)


@app.after_request
def security_headers(resp):
    resp.headers.setdefault("X-Content-Type-Options", "nosniff")
    return resp


# Η βάση δημιουργείται και όταν ο server φορτώνεται από άλλο πρόγραμμα (π.χ. WSGI).
init_db()

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=8000, debug=True)
