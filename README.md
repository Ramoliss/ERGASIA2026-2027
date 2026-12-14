# ERGASIA2026-2027
# Lerna Rooms – Σύστημα Διαχείρισης & Κρατήσεων Δωματίων

Εκσυγχρονισμένη web εφαρμογή για τα ενοικιαζόμενα δωμάτια/διαμερίσματα **Lerna Rooms** στους Μύλους Αργολίδας, με πλήρες σύστημα λογαριασμών χρηστών, έλεγχο διαθεσιμότητας ανά ημερομηνία, υπολογισμό κόστους διαμονής και διαχείριση κρατήσεων.

---

## Συμβόλαιο API

| Μέθοδος | Διαδρομή | Παράμετροι / Σώμα (JSON) | Επιτυχία | Σφάλματα |
| :--- | :--- | :--- | :--- | :--- |
| **GET** | `/api/rooms` | Query: `?checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&guests=N` *(προαιρετικά)* | `200` `[{id, name, type, capacity, price_per_night, amenities, image, available, total_price}]` | `400` (λάθος ημερομηνίες ή `checkout <= checkin`) |
| **POST** | `/api/register` | `name, email, phone, password` | `201` `{id, name, email, phone}` και σύνδεση χρήστη | `400` (κενά πεδία, λάθος email/τηλέφωνο, κωδικός < 8 χαρ.), `409` (το email υπάρχει) |
| **POST** | `/api/login` | `email, password` | `200` `{id, name, email, phone}` | `401` `{"error": "Λάθος email ή κωδικός."}` |
| **POST** | `/api/logout` | – | `200` `{"message": "..."}` | – |
| **GET** | `/api/me` | – | `200` `{id, name, email, phone}` | `401` (κανείς συνδεδεμένος) |
| **GET** | `/api/my-bookings` | – | `200` `[{code, room_id, room_name, checkin, checkout, nights, guests, total_price, status}]` | `401` |
| **POST** | `/api/bookings` | `room_id, checkin, checkout, guests, notes` | `201` `{code, total_price}` | `400` (μη έγκυρα στοιχεία / υπέρβαση χωρητικότητας), `401`, `409` (μη διαθέσιμο στις ημερομηνίες αυτές) |
| **PUT** | `/api/bookings/<code>` | `checkin, checkout, guests` | `200` `{message, total_price}` | `400`, `401`, `403` (όχι δική σας), `404`, `409` (μη διαθέσιμο στις νέες ημερομηνίες) |
| **DELETE** | `/api/bookings/<code>` | – | `200` `{message}` | `401`, `403`, `404` |
| **POST** | `/api/contact` | `name, email, message` | `201` `{message}` | `400` (κενό μήνυμα ή λάθος email) |

---

## Κοινοί Κανόνες & Προδιαγραφές

* **Μορφή σφαλμάτων:** Όλα τα σφάλματα επιστρέφονται ως `{"error": "μήνυμα στα ελληνικά"}`.
* **Επικάλυψη ημερομηνιών (`409 Conflict`):** Ένα δωμάτιο θεωρείται κατειλημμένο αν υπάρχει ήδη κράτηση όπου `existing.checkin < new.checkout` **και** `existing.checkout > new.checkin`.
* **Απόρρητο δεδομένων:** Δεν υπάρχει δημόσιο `GET /api/bookings` που να εκθέτει προσωπικά στοιχεία επισκεπτών. Κάθε χρήστης βλέπει μόνο τις δικές του κρατήσεις μέσω `GET /api/my-bookings`.
* **Ασφάλεια:**
  * Τα passwords αποθηκεύονται αποκλειστικά κρυπτογραφημένα (`generate_password_hash` / `check_password_hash`).
  * Όλα τα ερωτήματα στη βάση SQLite εκτελούνται παραμετρικά (`?`) για προστασία από SQL Injection.
  * Ο server σερβίρει αποκλειστικά τα αρχεία που ορίζονται στη λίστα `PUBLIC_FILES`.

---

## Αρχεία Frontend (`PUBLIC_FILES`)

* `index.html` – Αρχική σελίδα & γρήγορη αναζήτηση διαθεσιμότητας
* `rooms.html` – Παρουσίαση δωματίων, παροχών και τιμών ανά διανυκτέρευση
* `booking.html` – Φόρμα νέας κράτησης
* `my-bookings.html` – Προβολή, τροποποίηση ημερομηνιών και ακύρωση κρατήσεων χρήστη
* `lerna.html` – Πληροφορίες για τη Λέρνα / Μύλους Αργολίδας & αξιοθέατα
* `contact.html` – Στοιχεία επικοινωνίας, χάρτης & φόρμα αποστολής μηνύματος
* `login.html` / `register.html` – Σελίδες σύνδεσης και εγγραφής
* `style.css`, `app.js`, `account.js` – Στυλ και λογική επικοινωνίας με το API

---

## Εκκίνηση Εφαρμογής

```bash
pip install -r requirements.txt
python3 server.py
```
