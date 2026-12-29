"""Αυτόματες δοκιμές του API. Τρέξτε:  python3 test_api.py"""
import os
import sqlite3
import tempfile
from datetime import date, timedelta

tmp = tempfile.mkdtemp()
os.environ["LERNA_DB"] = os.path.join(tmp, "test.db")
os.environ["SECRET_KEY"] = "test-key"

import server  # noqa: E402

app = server.app
app.testing = True

results = []


def check(name, got, expected):
    ok = got == expected
    results.append(ok)
    print(("OK   " if ok else "FAIL ") + f"{name}: {got}" + ("" if ok else f" (αναμενόταν {expected})"))


def d(days):
    return (date.today() + timedelta(days=days)).isoformat()


def new_client():
    return app.test_client()


def register(c, email="maria@example.com", name="Μαρία Παπαδάκη", phone="6912345678", pw="kalos-kodikos"):
    return c.post("/api/register", json={"name": name, "email": email, "phone": phone, "password": pw})


A, B = new_client(), new_client()
anon = new_client()

# --- δωμάτια
r = anon.get("/api/rooms")
check("GET /api/rooms", r.status_code, 200)
rooms = r.get_json()
check("5 δωμάτια με τιμή", (len(rooms), all(x["price_per_night"] > 0 for x in rooms)), (5, True))
check("amenities λίστα", isinstance(rooms[0]["amenities"], list), True)
check("image_alt υπάρχει", all(x["image_alt"] for x in rooms), True)
check("rooms χωρίς ημερομηνίες: total_price None", rooms[0]["total_price"], None)
check("rooms λάθος ημερομηνίες", anon.get("/api/rooms?checkin=2027-02-10&checkout=2027-02-09").status_code, 400)
check("rooms μόνο checkin", anon.get("/api/rooms?checkin=2027-02-10").status_code, 400)
check("rooms άκυρη μορφή", anon.get("/api/rooms?checkin=abc&checkout=def").status_code, 400)
check("rooms guests=0", anon.get("/api/rooms?guests=0").status_code, 400)
r = anon.get(f"/api/rooms?checkin={d(30)}&checkout={d(33)}&guests=5")
data = r.get_json()
check("guests=5: μόνο το πενταθέσιο διαθέσιμο", [x["capacity"] for x in data if x["available"]], [5])
check("total_price = 3 νύχτες", data[0]["total_price"], round(3 * data[0]["price_per_night"], 2))

# --- εγγραφή / σύνδεση
check("register OK", register(A).status_code, 201)
check("me μετά την εγγραφή", A.get("/api/me").status_code, 200)
check("register ίδιο email (κεφαλαία)", register(new_client(), email="MARIA@example.com").status_code, 409)
r = register(new_client(), email="xyz", pw="123")
check("register άκυρα πεδία 400", r.status_code, 400)
check("register fields", sorted(r.get_json()["fields"]), ["email", "password"])
check("register κενό όνομα", register(new_client(), email="a@b.gr", name="  ").status_code, 400)
check("register τηλέφωνο με γράμματα", register(new_client(), email="a@b.gr", phone="abc").status_code, 400)
check("register χωρίς JSON", new_client().post("/api/register", data="x").status_code, 400)
check("me χωρίς σύνδεση", anon.get("/api/me").status_code, 401)
check("login λάθος κωδικός", anon.post("/api/login", json={"email": "maria@example.com", "password": "lathos"}).status_code, 401)
r1 = anon.post("/api/login", json={"email": "nobody@example.com", "password": "lathos"})
r2 = anon.post("/api/login", json={"email": "maria@example.com", "password": "lathos"})
check("ίδιο μήνυμα για email/κωδικό", r1.get_json() == r2.get_json(), True)
check("login OK (κεφαλαία)", B.post("/api/login", json={"email": "MARIA@example.com", "password": "kalos-kodikos"}).status_code, 200)
check("logout", B.post("/api/logout").status_code, 200)
check("me μετά το logout", B.get("/api/me").status_code, 401)

# --- κωδικός ως hash
row = sqlite3.connect(os.environ["LERNA_DB"]).execute("SELECT password_hash FROM users").fetchone()
check("κωδικός αποθηκευμένος ως hash", row[0].startswith(("scrypt:", "pbkdf2:")) and "kalos-kodikos" not in row[0], True)

# --- κρατήσεις
check("κράτηση χωρίς σύνδεση", anon.post("/api/bookings", json={"room_id": 1, "checkin": d(10), "checkout": d(12), "guests": 2}).status_code, 401)
r = A.post("/api/bookings", json={"room_id": 1, "checkin": d(10), "checkout": d(12), "guests": 2, "notes": "Ήσυχο δωμάτιο"})
check("κράτηση OK 201", r.status_code, 201)
code = r.get_json()["code"]
check("κωδικός μορφής LR-nnnn", code.startswith("LR-") and len(code) == 7, True)
check("total_price 2 νύχτες", r.get_json()["total_price"], round(2 * rooms[0]["price_per_night"], 2))

r = A.post("/api/bookings", json={"room_id": 1, "checkin": d(11), "checkout": d(13), "guests": 2})
check("επικάλυψη 409", r.status_code, 409)
check("συνεχόμενες ημερομηνίες (άφιξη = αναχώρηση άλλου) OK", A.post("/api/bookings", json={"room_id": 1, "checkin": d(12), "checkout": d(14), "guests": 2}).status_code, 201)
r = A.post("/api/bookings", json={"room_id": 1, "checkin": d(-3), "checkout": d(-1), "guests": 2})
check("παρελθοντική άφιξη 400", (r.status_code, "checkin" in r.get_json()["fields"]), (400, True))
r = A.post("/api/bookings", json={"room_id": 1, "checkin": d(20), "checkout": d(20), "guests": 2})
check("αναχώρηση = άφιξη 400", (r.status_code, "checkout" in r.get_json()["fields"]), (400, True))
r = A.post("/api/bookings", json={"room_id": 1, "checkin": d(20), "checkout": d(22), "guests": 3})
check("υπέρβαση χωρητικότητας 400", (r.status_code, "guests" in r.get_json()["fields"]), (400, True))
check("άγνωστο δωμάτιο 404", A.post("/api/bookings", json={"room_id": 999, "checkin": d(20), "checkout": d(22), "guests": 2}).status_code, 404)
check("room_id κείμενο 404", A.post("/api/bookings", json={"room_id": "x", "checkin": d(20), "checkout": d(22), "guests": 2}).status_code, 404)
check("άδειο σώμα 404/400", A.post("/api/bookings", data="x").status_code in (400, 404), True)
r = A.post("/api/bookings", json={"room_id": 1, "checkin": "2027-13-45", "checkout": "x", "guests": "δύο"})
check("άκυρες τιμές 400 με 3 πεδία", (r.status_code, sorted(r.get_json()["fields"])), (400, ["checkin", "checkout", "guests"]))
r = A.post("/api/bookings", json={"room_id": 1, "checkin": d(40), "checkout": d(42), "guests": 2, "notes": "x" * 501})
check("σημειώσεις > 500 → 400", r.status_code, 400)

r = A.get(f"/api/rooms?checkin={d(10)}&checkout={d(12)}")
check("κατειλημμένο δωμάτιο: available false", [x for x in r.get_json() if x["id"] == 1][0]["available"], False)

r = A.get("/api/my-bookings")
mine = r.get_json()
check("my-bookings", (r.status_code, len(mine), mine[0]["nights"], mine[0]["room_name"]), (200, 2, 2, rooms[0]["name"]))
check("my-bookings χωρίς σύνδεση", anon.get("/api/my-bookings").status_code, 401)
check("δεν υπάρχει δημόσιο GET /api/bookings", anon.get("/api/bookings").status_code, 404)

# --- δεύτερος χρήστης: 403
C = new_client()
register(C, email="giorgos@example.com", name="Γιώργος Νικολάου", phone="6988887777")
check("PUT ξένης κράτησης 403", C.put(f"/api/bookings/{code}", json={"checkin": d(10), "checkout": d(11), "guests": 1}).status_code, 403)
check("DELETE ξένης κράτησης 403", C.delete(f"/api/bookings/{code}").status_code, 403)
check("my-bookings άλλου χρήστη: άδειο", C.get("/api/my-bookings").get_json(), [])

# --- PUT
check("PUT χωρίς σύνδεση 401", anon.put(f"/api/bookings/{code}", json={}).status_code, 401)
check("PUT άγνωστος κωδικός 404", A.put("/api/bookings/LR-0000", json={"checkin": d(10), "checkout": d(11), "guests": 1}).status_code, 404)
r = A.put(f"/api/bookings/{code}", json={"checkin": d(10), "checkout": d(11), "guests": 2})
check("PUT OK 200", (r.status_code, r.get_json()["total_price"]), (200, rooms[0]["price_per_night"]))
check("PUT σε πιασμένες ημερομηνίες 409", A.put(f"/api/bookings/{code}", json={"checkin": d(11), "checkout": d(13), "guests": 2}).status_code, 409)
check("PUT στα ίδια ημερομηνίες (δεν συγκρούεται με τον εαυτό της)", A.put(f"/api/bookings/{code}", json={"checkin": d(10), "checkout": d(11), "guests": 1}).status_code, 200)
check("PUT άκυρα 400", A.put(f"/api/bookings/{code}", json={"checkin": d(10), "checkout": d(9), "guests": 9}).status_code, 400)

# --- DELETE
check("DELETE χωρίς σύνδεση 401", anon.delete(f"/api/bookings/{code}").status_code, 401)
check("DELETE άγνωστος 404", A.delete("/api/bookings/LR-0000").status_code, 404)
check("DELETE OK 200", A.delete(f"/api/bookings/{code}").status_code, 200)
check("DELETE ξανά 404", A.delete(f"/api/bookings/{code}").status_code, 404)
check("το δωμάτιο ελευθερώθηκε", [x for x in A.get(f"/api/rooms?checkin={d(10)}&checkout={d(11)}").get_json() if x["id"] == 1][0]["available"], True)

# --- ασφάλεια
r = anon.post("/api/login", json={"email": "x' OR '1'='1", "password": "x' OR '1'='1"})
check("SQL injection στο login: 401", r.status_code, 401)
r = A.post("/api/bookings", json={"room_id": "1 OR 1=1", "checkin": d(50), "checkout": d(52), "guests": 2})
check("SQL injection στο room_id: 404", r.status_code, 404)
check("δεν σερβίρεται το server.py", anon.get("/server.py").status_code, 404)
check("δεν σερβίρεται η βάση", anon.get("/bookings.db").status_code, 404)
check("δεν σερβίρεται το README", anon.get("/README.md").status_code, 404)
check("path traversal", anon.get("/img/../server.py").status_code, 404)
check("άγνωστο /api → JSON 404", (anon.get("/api/xyz").status_code, "error" in anon.get("/api/xyz").get_json()), (404, True))
check("cookie HttpOnly", any("HttpOnly" in h for h in A.post("/api/login", json={"email": "maria@example.com", "password": "kalos-kodikos"}).headers.getlist("Set-Cookie")), True)

print(f"\n{sum(results)}/{len(results)} δοκιμές πέρασαν")
raise SystemExit(0 if all(results) else 1)
