/* app.js – δωμάτια, αναζήτηση, κράτηση και «Οι κρατήσεις μου».
   Χρησιμοποιεί τις συναρτήσεις του account.js. */

const params = new URLSearchParams(location.search);

const euro = (value) => value.toLocaleString("el-GR") + " €";
const greekDate = (iso) => iso.split("-").reverse().join("/"); // 2027-07-15 -> 15/07/2027
const nightsText = (n) => (n === 1 ? "1 διανυκτέρευση" : n + " διανυκτερεύσεις");
const nightsBetween = (a, b) => Math.round((new Date(b) - new Date(a)) / 86400000);

function todayISO() {
  const d = new Date();
  d.setMinutes(d.getMinutes() - d.getTimezoneOffset()); // τοπική ημερομηνία
  return d.toISOString().slice(0, 10);
}

// Στο ημερολόγιο δεν επιλέγεται παρελθόν, ούτε αναχώρηση πριν από την άφιξη.
function limitDates(checkin, checkout) {
  checkin.min = todayISO();
  const update = () => {
    const day = new Date(checkin.value || todayISO());
    day.setDate(day.getDate() + 1);
    checkout.min = day.toISOString().slice(0, 10);
  };
  checkin.addEventListener("change", update);
  update();
}

// Συμπληρώνει τη φόρμα από τις παραμέτρους της διεύθυνσης.
function fillFromParams(form) {
  ["checkin", "checkout", "guests"].forEach((name) => {
    if (params.get(name)) form.elements[name].value = params.get(name);
  });
}

// ---------- αρχική και δωμάτια ----------

if ($("#quick-search")) {
  const form = $("#quick-search");
  limitDates(form.elements.checkin, form.elements.checkout);
}

function roomCard(room, search) {
  const card = el("li", undefined, "card");
  const img = el("img");
  img.src = room.image;
  img.alt = room.image_alt;

  const body = el("div", undefined, "card-body");
  body.append(
    el("h2", room.name),
    el("p", `${room.type} · έως ${room.capacity} άτομα`),
    el("p", `${euro(room.price_per_night)} τη βραδιά`, "price"),
    el("p", "Παροχές: " + room.amenities.join(", "))
  );
  if (room.total_price !== null) {
    const nights = nightsBetween(search.get("checkin"), search.get("checkout"));
    body.append(el("p", `Σύνολο για ${nightsText(nights)}: ${euro(room.total_price)}`, "price"));
  }

  if (room.available) {
    const query = new URLSearchParams(search);
    query.set("room", room.id);
    const link = el("a", "Κράτηση", "button");
    link.href = "booking.html?" + query;
    link.setAttribute("aria-label", "Κράτηση: " + room.name);
    body.append(link);
  } else {
    const tooSmall = Number(search.get("guests")) > room.capacity;
    body.append(el("p", tooSmall ? "Δεν χωράει τόσα άτομα." : "Μη διαθέσιμο σε αυτές τις ημερομηνίες.", "field-error"));
  }
  card.append(img, body);
  return card;
}

async function loadRooms() {
  const form = $("#room-search");
  fillFromParams(form);
  limitDates(form.elements.checkin, form.elements.checkout);

  const search = new URLSearchParams();
  ["checkin", "checkout", "guests"].forEach((name) => {
    if (params.get(name)) search.set(name, params.get(name));
  });

  let result = await api("GET", "/api/rooms?" + search);
  if (result.status === 400) {
    showErrors(form, result.data);
    $("#status").textContent = result.data.error;
    return;
  }
  if (!result.ok) {
    $("#status").textContent = result.data.error;
    return;
  }
  $("#rooms").replaceChildren(...result.data.map((room) => roomCard(room, search)));
  const free = result.data.filter((room) => room.available).length;
  $("#status").textContent = search.toString()
    ? `Διαθέσιμα δωμάτια για την αναζήτησή σας: ${free} από ${result.data.length}.`
    : `${result.data.length} δωμάτια. Συμπληρώστε ημερομηνίες για να δείτε το συνολικό κόστος.`;
}

if ($("#room-search")) loadRooms();

// ---------- νέα κράτηση ----------

async function setupBooking() {
  const form = $("#booking-form");
  const select = form.elements.room_id;
  const button = form.querySelector("button");
  fillFromParams(form);
  limitDates(form.elements.checkin, form.elements.checkout);

  const rooms = await api("GET", "/api/rooms");
  if (!rooms.ok) {
    form.querySelector(".form-error").textContent = rooms.data.error;
    return;
  }
  select.append(new Option("— Επιλέξτε δωμάτιο —", ""));
  rooms.data.forEach((r) =>
    select.append(new Option(`${r.name} (έως ${r.capacity} άτομα, ${euro(r.price_per_night)}/βραδιά)`, r.id))
  );
  select.value = params.get("room") || "";
  if (select.selectedIndex < 0) select.value = "";

  // Τιμή και διαθεσιμότητα πριν πατηθεί «Αποστολή»
  let latest = 0;
  async function updatePrice() {
    const request = ++latest;
    const { checkin, checkout } = form.elements;
    let text = "";
    if (select.value && checkin.value && checkout.value > checkin.value) {
      const query = new URLSearchParams({ checkin: checkin.value, checkout: checkout.value });
      const result = await api("GET", "/api/rooms?" + query);
      if (request !== latest) return; // ήρθε καθυστερημένη απάντηση
      const room = result.ok && result.data.find((r) => String(r.id) === select.value);
      if (room) {
        const nights = nightsBetween(checkin.value, checkout.value);
        text = `Σύνολο: ${nightsText(nights)} × ${euro(room.price_per_night)} = ${euro(room.total_price)}. ` +
          (room.available ? "Το δωμάτιο είναι διαθέσιμο." : "Το δωμάτιο ΔΕΝ είναι διαθέσιμο σε αυτές τις ημερομηνίες.");
      }
    }
    $("#price").textContent = text;
  }
  ["room_id", "checkin", "checkout"].forEach((n) => form.elements[n].addEventListener("change", updatePrice));
  updatePrice();

  // next = αυτή η σελίδα μαζί με όσα έχει ήδη διαλέξει ο χρήστης
  function askLogin() {
    const link = el("a", "Σύνδεση ή εγγραφή");
    const setHref = () => {
      const query = new URLSearchParams({ room: select.value });
      ["checkin", "checkout", "guests"].forEach((n) => query.set(n, form.elements[n].value));
      link.href = "login.html?next=" + encodeURIComponent("booking.html?" + query);
    };
    setHref();
    form.addEventListener("change", setHref);
    $("#who").replaceChildren("Για να κάνετε κράτηση χρειάζεται λογαριασμός: ", link);
    button.disabled = true;
  }

  const user = await currentUser;
  if (user) {
    $("#who").textContent = `Η κράτηση γίνεται στο όνομα: ${user.name} (${user.email}, ${user.phone}).`;
    button.disabled = false;
  } else {
    askLogin();
  }

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors(form);
    if (!select.value) {
      showErrors(form, { error: "Ελέγξτε τα στοιχεία της κράτησης.", fields: { room_id: "Επιλέξτε δωμάτιο." } });
      return;
    }
    const body = {
      room_id: Number(select.value),
      checkin: form.elements.checkin.value,
      checkout: form.elements.checkout.value,
      guests: form.elements.guests.value,
      notes: form.elements.notes.value,
    };
    button.disabled = true;
    const result = await api("POST", "/api/bookings", body);
    button.disabled = false;
    if (result.status === 401) { askLogin(); return; }
    if (!result.ok) { showErrors(form, result.data); return; }

    // Σελίδα επιβεβαίωσης με σύνοψη και αριθμό κράτησης
    $("#confirm-code").textContent = result.data.code;
    const summary = [
      ["Δωμάτιο", rooms.data.find((r) => r.id === body.room_id).name],
      ["Άφιξη", greekDate(body.checkin)],
      ["Αναχώρηση", greekDate(body.checkout)],
      ["Άτομα", body.guests],
      ["Συνολικό κόστος", euro(result.data.total_price)],
    ];
    $("#confirm-details").replaceChildren(...summary.flatMap(([k, v]) => [el("dt", k), el("dd", v)]));
    $("#booking-area").hidden = true;
    $("#confirmation").hidden = false;
    $("#confirm-title").focus();
  });
}

if ($("#booking-form")) setupBooking();

// ---------- οι κρατήσεις μου ----------

function editForm(booking) {
  const form = el("form", undefined, "edit");
  form.noValidate = true;
  form.hidden = true;
  const prefix = booking.code + "-";
  const fields = [
    ["checkin", "Νέα άφιξη", "date"],
    ["checkout", "Νέα αναχώρηση", "date"],
    ["guests", "Άτομα", "number"],
  ];
  fields.forEach(([name, text, type]) => {
    const wrap = el("div", undefined, "field");
    const label = el("label", text);
    const input = el("input");
    const error = el("span", "", "field-error");
    input.id = label.htmlFor = prefix + name;
    input.name = name;
    input.type = type;
    input.value = booking[name];
    error.id = prefix + name + "-error";
    input.setAttribute("aria-describedby", error.id);
    wrap.append(label, input, error);
    form.append(wrap);
  });
  const message = el("p", "", "form-error");
  message.setAttribute("role", "alert");
  const save = el("button", "Αποθήκευση");
  form.append(message, save);
  limitDates(form.elements.checkin, form.elements.checkout);

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors(form);
    save.disabled = true;
    const result = await api("PUT", "/api/bookings/" + encodeURIComponent(booking.code), {
      checkin: form.elements.checkin.value,
      checkout: form.elements.checkout.value,
      guests: form.elements.guests.value,
    });
    save.disabled = false;
    if (!result.ok) { showErrors(form, result.data, prefix); return; }
    await loadBookings(`Η κράτηση ${booking.code} ενημερώθηκε. Νέο σύνολο: ${euro(result.data.total_price)}.`);
  });
  return form;
}

function bookingCard(booking) {
  const card = el("li", undefined, "card");
  const body = el("div", undefined, "card-body");
  const form = editForm(booking);

  const edit = el("button", "Αλλαγή", "secondary");
  edit.type = "button";
  edit.setAttribute("aria-label", "Αλλαγή κράτησης " + booking.code);
  edit.setAttribute("aria-expanded", "false");
  edit.addEventListener("click", () => {
    form.hidden = !form.hidden;
    edit.setAttribute("aria-expanded", String(!form.hidden));
    if (!form.hidden) form.elements.checkin.focus();
  });

  const cancel = el("button", "Ακύρωση", "danger");
  cancel.type = "button";
  cancel.setAttribute("aria-label", "Ακύρωση κράτησης " + booking.code);
  cancel.addEventListener("click", async () => {
    if (!confirm(`Να ακυρωθεί η κράτηση ${booking.code} (${booking.room_name});`)) return;
    const result = await api("DELETE", "/api/bookings/" + encodeURIComponent(booking.code));
    if (result.ok) await loadBookings(`Η κράτηση ${booking.code} ακυρώθηκε.`);
    else $("#status").textContent = result.data.error;
  });

  const actions = el("div", undefined, "actions");
  actions.append(edit, cancel);
  body.append(
    el("h2", booking.room_name),
    el("p", "Αριθμός κράτησης: " + booking.code),
    el("p", `${greekDate(booking.checkin)} – ${greekDate(booking.checkout)} · ${nightsText(booking.nights)} · Άτομα: ${booking.guests}`),
    el("p", "Σύνολο: " + euro(booking.total_price), "price"),
    actions,
    form
  );
  card.append(body);
  return card;
}

async function loadBookings(message) {
  const status = $("#status");
  const result = await api("GET", "/api/my-bookings");
  if (result.status === 401) {
    const link = el("a", "Σύνδεση ή εγγραφή");
    link.href = loginLink();
    status.replaceChildren("Συνδεθείτε για να δείτε τις κρατήσεις σας. ", link);
    return;
  }
  if (!result.ok) { status.textContent = result.data.error; return; }
  $("#bookings").replaceChildren(...result.data.map(bookingCard));
  status.textContent = message || (result.data.length ? `Κρατήσεις: ${result.data.length}.` : "");
  if (!result.data.length) {
    const link = el("a", "Δείτε τα δωμάτια");
    link.href = "rooms.html";
    status.append(" Δεν έχετε κρατήσεις. ", link);
  }
  if (message) { status.tabIndex = -1; status.focus(); }
}

if ($("#bookings")) loadBookings();