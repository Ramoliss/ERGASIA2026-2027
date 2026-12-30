/* account.js – φορτώνεται σε όλες τις σελίδες ΠΡΙΝ από το app.js.
   Περιέχει: κοινές βοηθητικές συναρτήσεις, μενού χρήστη, σύνδεση και εγγραφή. */

const $ = (selector) => document.querySelector(selector);

// Κλήση στο API. Επιστρέφει πάντα { ok, status, data }, ακόμα κι αν πέσει το δίκτυο.
async function api(method, url, body) {
  const options = { method };
  if (body) {
    options.headers = { "Content-Type": "application/json" };
    options.body = JSON.stringify(body);
  }
  try {
    const response = await fetch(url, options);
    const data = await response.json();
    return { ok: response.ok, status: response.status, data };
  } catch (e) {
    return { ok: false, status: 0, data: { error: "Δεν υπάρχει επικοινωνία με τον server. Δοκιμάστε ξανά." } };
  }
}

// Φτιάχνει στοιχείο με κείμενο. Πάντα textContent, ποτέ innerHTML.
function el(tag, text, className) {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

// Σβήνει τα παλιά μηνύματα λάθους μιας φόρμας.
function clearErrors(form) {
  form.querySelectorAll(".field-error, .form-error").forEach((s) => (s.textContent = ""));
  form.querySelectorAll("[aria-invalid]").forEach((i) => i.removeAttribute("aria-invalid"));
}

// Δείχνει κάθε μήνυμα του server δίπλα στο πεδίο του και εστιάζει στο πρώτο λάθος.
// Το prefix χρειάζεται όταν τα id των πεδίων έχουν πρόθεμα (π.χ. "LR-1234-checkin").
function showErrors(form, data, prefix = "") {
  clearErrors(form);
  let first = null;
  for (const [name, message] of Object.entries(data.fields || {})) {
    const input = form.querySelector("#" + prefix + name);
    const box = form.querySelector("#" + prefix + name + "-error");
    if (!input || !box) continue;
    input.setAttribute("aria-invalid", "true");
    box.textContent = message;
    if (!first) first = input;
  }
  const general = form.querySelector(".form-error");
  if (general) general.textContent = data.error || "Κάτι πήγε στραβά.";
  if (first) first.focus();
}

// Η τρέχουσα σελίδα με τις παραμέτρους της, π.χ. "booking.html?room=2"
function currentPage() {
  return (location.pathname.split("/").pop() || "index.html") + location.search;
}

function loginLink() {
  return "login.html?next=" + encodeURIComponent(currentPage());
}

// Επιτρέπουμε επιστροφή μόνο σε δικές μας σελίδες, όχι σε ξένη διεύθυνση.
function nextPage() {
  const next = new URLSearchParams(location.search).get("next") || "";
  const allowed = /^(index|rooms|booking|my-bookings|contact)\.html(\?[^#]*)?$/;
  return allowed.test(next) ? next : "index.html";
}

// Ρωτάμε μία φορά ποιος είναι συνδεδεμένος (ο χρήστης ή null).
const currentUser = api("GET", "/api/me").then((r) => (r.ok ? r.data : null));

currentUser.then((user) => {
  const item = $("#account");
  if (!user) {
    const link = item.querySelector("a");
    const page = currentPage();
    if (!/^(login|register)\.html/.test(page)) link.href = loginLink();
    return;
  }
  const logout = el("button", "Αποσύνδεση");
  logout.type = "button";
  logout.addEventListener("click", async () => {
    await api("POST", "/api/logout");
    location.href = "index.html";
  });
  item.replaceChildren(el("span", user.name), logout);
});

// ---------- σύνδεση και εγγραφή ----------

function accountForm(form, url, names) {
  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    clearErrors(form);
    const body = {};
    names.forEach((n) => (body[n] = form.elements[n].value));
    const button = form.querySelector("button");
    button.disabled = true; // αποφυγή διπλής αποστολής
    const result = await api("POST", url, body);
    if (result.ok) {
      location.href = nextPage();
      return;
    }
    button.disabled = false;
    showErrors(form, result.data);
  });
}

if ($("#login-form")) {
  accountForm($("#login-form"), "/api/login", ["email", "password"]);
  $("#register-link").href = "register.html" + location.search; // κρατάμε το next
}
if ($("#register-form")) {
  accountForm($("#register-form"), "/api/register", ["name", "email", "phone", "password"]);
  $("#login-link").href = "login.html" + location.search;
}