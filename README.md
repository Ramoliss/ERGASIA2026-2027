# Lerna Rooms – Σύστημα Κρατήσεων Δωματίων
 
Εκσυγχρονισμένη web εφαρμογή για τα ενοικιαζόμενα δωμάτια **Lerna Rooms** στους Μύλους Αργολίδας. Αντικαθιστά τον παλιό ιστότοπο (lernarooms.gr) και υποστηρίζει τις ίδιες τρεις εργασίες χρήστη:
 
1. Βρίσκω πληροφορίες και τιμή ενός δωματίου.
2. Κάνω αίτημα κράτησης για συγκεκριμένες ημερομηνίες και άτομα.
3. Βρίσκω στοιχεία επικοινωνίας και πώς θα φτάσω στο κατάλυμα.
 
Εργασία εξαμήνου ΑΣΔ 2026–27. Φοιτητική εργασία, δεν είναι επίσημος ιστότοπος της επιχείρησης. Όλα τα δεδομένα είναι ψεύτικα, για δοκιμή.
 
---
 
## Εκκίνηση
 
```bash
pip install -r requirements.txt
python3 server.py
```
 
Η εφαρμογή τρέχει στη θύρα 8000. Στο GitHub Codespace ανοίξτε την καρτέλα **PORTS** και πατήστε το εικονίδιο 🌐 στη γραμμή 8000.
 
Τα ψεύτικα δεδομένα (δωμάτια) φορτώνονται αυτόματα στην πρώτη εκκίνηση, αν ο πίνακας `rooms` είναι άδειος.
 
**Κλειδί session (προαιρετικό).** Για να μη χάνεται η σύνδεση κάθε φορά που ο server ξεκινά ξανά, ορίστε πριν την εκκίνηση:
 
```bash
export SECRET_KEY="$(python3 -c 'import secrets; print(secrets.token_hex(32))')"
```
 
Αν δεν οριστεί, χρησιμοποιείται κλειδί ανάπτυξης, μόνο για δοκιμές. Το κλειδί δεν γράφεται ποτέ σε αρχείο του repository.
 
---
 
## Αρχιτεκτονική
 
```
Browser (HTML/CSS/JS, fetch)  ⇄  Flask server.py (PUBLIC_FILES + /api/*)  ⇄  SQLite bookings.db
          cookie session ────────────────►  έλεγχος και επικύρωση στον server
```
 
* **Browser:** στατικές σελίδες που καλούν το API με `fetch`.
* **Server (Python, Flask):** σερβίρει μόνο τα αρχεία της λίστας `PUBLIC_FILES` και απαντά στο API με JSON και κωδικούς HTTP.
* **Βάση (SQLite):** το αρχείο `bookings.db` δεν είναι προσβάσιμο από τον browser και δεν ανεβαίνει στο GitHub (`.gitignore`).
* **Σύνδεση χρήστη:** υπογεγραμμένο cookie session (`HttpOnly`).
 
---
 
## Σχήμα βάσης δεδομένων
 
| Πίνακας | Πεδία | Σημείωση |
| :--- | :--- | :--- |
| `users` | `id` PK, `name`, `email` UNIQUE (πεζά), `phone`, `password_hash`, `created` | Ο κωδικός αποθηκεύεται μόνο ως hash |
| `rooms` | `id` PK, `name`, `type`, `capacity`, `price_per_night`, `amenities`, `image`, `image_alt` | Ψεύτικα δεδομένα που μοιάζουν με τον παλιό ιστότοπο |
| `bookings` | `id` PK, `code` UNIQUE, `user_id` → `users.id`, `room_id` → `rooms.id`, `checkin`, `checkout`, `guests`, `notes`, `total_price`, `created` | `CHECK (checkout > checkin)`, `PRAGMA foreign_keys = ON` |
 
Ένας χρήστης έχει πολλές κρατήσεις και ένα δωμάτιο έχει πολλές κρατήσεις. Το `total_price` το υπολογίζει ο server (διανυκτερεύσεις × τιμή ανά βράδυ).
 
---
 
## Συμβόλαιο API
 
| Μέθοδος | Διαδρομή | Παράμετροι / Σώμα (JSON) | Επιτυχία | Σφάλματα |
| :--- | :--- | :--- | :--- | :--- |
| **GET** | `/api/rooms` | Query (προαιρετικά): `?checkin=YYYY-MM-DD&checkout=YYYY-MM-DD&guests=N` | `200` `[{id, name, type, capacity, price_per_night, amenities, image, image_alt, available, total_price}]` | `400` (λάθος ημερομηνίες ή `checkout <= checkin`) |
| **POST** | `/api/register` | `name, email, phone, password` | `201` `{id, name, email, phone}` και σύνδεση χρήστη | `400` (κενά πεδία, λάθος email/τηλέφωνο, κωδικός < 8 χαρ.), `409` (το email υπάρχει) |
| **POST** | `/api/login` | `email, password` | `200` `{id, name, email, phone}` | `401` `{"error": "Λάθος email ή κωδικός."}` |
| **POST** | `/api/logout` | – | `200` `{"message": "..."}` | – |
| **GET** | `/api/me` | – | `200` `{id, name, email, phone}` | `401` (κανείς συνδεδεμένος) |
| **GET** | `/api/my-bookings` | – | `200` `[{code, room_id, room_name, checkin, checkout, nights, guests, total_price}]` | `401` |
| **POST** | `/api/bookings` | `room_id, checkin, checkout, guests, notes` | `201` `{code, total_price}` | `400` (μη έγκυρα στοιχεία / υπέρβαση χωρητικότητας), `401`, `404` (άγνωστο δωμάτιο), `409` (μη διαθέσιμο στις ημερομηνίες αυτές) |
| **PUT** | `/api/bookings/<code>` | `checkin, checkout, guests` | `200` `{message, total_price}` | `400`, `401`, `403` (όχι δική σας), `404`, `409` (μη διαθέσιμο στις νέες ημερομηνίες) |
| **DELETE** | `/api/bookings/<code>` | – | `200` `{message}` | `401`, `403`, `404` |
 
---
 
## Κοινοί κανόνες και προδιαγραφές
 
* **Μορφή σφαλμάτων:** όλα τα σφάλματα επιστρέφονται ως `{"error": "μήνυμα στα ελληνικά"}`. Στα `400` της φόρμας προστίθεται και `"fields": {"email": "Μη έγκυρο email."}`, ώστε η σελίδα να δείχνει το μήνυμα δίπλα στο συγκεκριμένο πεδίο.
* **Επικύρωση στον server** (στο `POST` και στο `PUT` κράτησης): `checkin` όχι στο παρελθόν, `checkout > checkin`, `guests` όχι πάνω από τη χωρητικότητα του δωματίου, το δωμάτιο υπάρχει.
* **Επικάλυψη ημερομηνιών (`409 Conflict`):** ένα δωμάτιο θεωρείται κατειλημμένο αν υπάρχει ήδη κράτηση όπου `existing.checkin < new.checkout` **και** `existing.checkout > new.checkin`.
* **Απόρρητο δεδομένων:** δεν υπάρχει δημόσιο `GET /api/bookings` που να εκθέτει προσωπικά στοιχεία επισκεπτών. Κάθε χρήστης βλέπει μόνο τις δικές του κρατήσεις μέσω `GET /api/my-bookings`. Την αλλαγή ή την ακύρωση μιας κράτησης την κάνει μόνο ο κάτοχός της (`403` σε άλλον χρήστη).
* **Ασφάλεια:**
  * Οι κωδικοί αποθηκεύονται αποκλειστικά ως hash (`generate_password_hash` / `check_password_hash`).
  * Όλα τα ερωτήματα SQLite εκτελούνται παραμετρικά (`?`), για προστασία από SQL injection.
  * Ο server σερβίρει αποκλειστικά τα αρχεία που ορίζονται στη λίστα `PUBLIC_FILES`.
  * Ό,τι έρχεται από τον server μπαίνει στις σελίδες με `textContent`, όχι με `innerHTML`.
 
---
 
## Αρχεία frontend (`PUBLIC_FILES`)
 
* `index.html` – Αρχική σελίδα και γρήγορη αναζήτηση διαθεσιμότητας
* `rooms.html` – Παρουσίαση δωματίων, παροχών και τιμών ανά διανυκτέρευση
* `booking.html` – Φόρμα νέας κράτησης
* `my-bookings.html` – Προβολή, τροποποίηση ημερομηνιών και ακύρωση κρατήσεων του χρήστη
* `contact.html` – Στοιχεία επικοινωνίας και οδηγίες άφιξης, με χάρτη που έχει εναλλακτική χωρίς JavaScript
* `login.html`, `register.html` – Σελίδες σύνδεσης και εγγραφής
* `style.css`, `app.js`, `account.js` – Στυλ και λογική επικοινωνίας με το API
 
---
 
## Αντιστοίχιση με τις εργασίες χρήστη
 
| Εργασία | Σελίδες | API |
| :--- | :--- | :--- |
| 1. Πληροφορίες και τιμή δωματίου | `rooms.html` | `GET /api/rooms` |
| 2. Αίτημα κράτησης | `booking.html`, `login.html`, `register.html`, `my-bookings.html` | `POST /api/register`, `POST /api/login`, `POST /api/bookings`, `PUT` και `DELETE /api/bookings/<code>` |
| 3. Επικοινωνία και πρόσβαση | `contact.html` | – (στατικό περιεχόμενο) |
 
---
 
## Παραδοτέα και δηλώσεις
 
* Η χρήση εργαλείων ΑΙ δηλώνεται στο `prompts.md`.
* Το αρχείο της βάσης (`bookings.db`) δεν ανεβαίνει στο repository.
 
