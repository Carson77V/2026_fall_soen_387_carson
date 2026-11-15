/** Browser-side API client and booking page interactions. */

let token = localStorage.getItem("token") || "";

/** Display a status or error message to the user. */
const msg = (text) => {
  document.getElementById("message").textContent = text;
};

/** Send a JSON request to the API, attaching the active access token. */
async function api(path, options = {}) {
  options.headers = {
    ...(options.headers || {}),
    "Content-Type": "application/json",
  };
  if (token) {
    options.headers.Authorization = `Bearer ${token}`;
  }

  const response = await fetch(path, options);
  if (response.status === 204) {
    return null;
  }

  const data = await response.json();
  if (!response.ok) {
    throw new Error(data.message || "Request failed");
  }
  return data;
}

/** Register an account using the values in the account form. */
async function register() {
  try {
    // Resolve form fields explicitly instead of relying on browser-created
    // globals for elements whose IDs happen to match their names.
    const nameInput = document.getElementById("name");
    const emailInput = document.getElementById("email");
    const passwordInput = document.getElementById("password");

    await api("/auth/register", {
      method: "POST",
      body: JSON.stringify({
        name: nameInput.value,
        email: emailInput.value,
        password: passwordInput.value,
      }),
    });
    msg("Account created. Log in next.");
  } catch (error) {
    msg(error.message);
  }
}

/** Log in and keep the returned JWT in local storage for later requests. */
async function login() {
  try {
    const emailInput = document.getElementById("email");
    const passwordInput = document.getElementById("password");
    const result = await api("/auth/login", {
      method: "POST",
      body: JSON.stringify({ email: emailInput.value, password: passwordInput.value }),
    });
    token = result.token;
    localStorage.setItem("token", token);
    msg(`Logged in as ${result.role}.`);
  } catch (error) {
    msg(error.message);
  }
}

/** Fetch and render available tee times for the selected date. */
async function loadTeeTimes() {
  try {
    const rows = await api(`/tee-times?date=${date.value}`);
    teeTimes.innerHTML = rows.map((teeTime) => `
      <div class="item">
        ${new Date(teeTime.dateTime).toLocaleString()} | ${teeTime.spotsRemaining} spots
        <input id="p${teeTime.id}" type="number" min="1" max="4" value="1" aria-label="Players">
        <button onclick="book(${teeTime.id})">Book</button>
      </div>
    `).join("") || "No tee times.";
  } catch (error) {
    msg(error.message);
  }
}

/** Submit a booking with a fresh idempotency key, then refresh both lists. */
async function book(id) {
  try {
    await api("/reservations", {
      method: "POST",
      headers: { "Idempotency-Key": crypto.randomUUID() },
      body: JSON.stringify({
        teeTimeId: id,
        players: Number(document.getElementById(`p${id}`).value),
      }),
    });
    msg("Reservation confirmed.");
    loadTeeTimes();
    loadReservations();
  } catch (error) {
    msg(error.message);
  }
}

/** Fetch and render the reservations visible to the logged-in account. */
async function loadReservations() {
  try {
    const rows = await api("/reservations");
    reservations.innerHTML = rows.map((reservation) => `
      <div class="item">
        ${new Date(reservation.dateTime).toLocaleString()} | ${reservation.players} player(s)
        <button class="danger" onclick="cancelReservation(${reservation.reservationId})">Cancel</button>
      </div>
    `).join("") || "No reservations.";
  } catch (error) {
    msg(error.message);
  }
}

/** Cancel a reservation and refresh the visible reservation list. */
async function cancelReservation(id) {
  try {
    await api(`/reservations/${id}`, { method: "DELETE" });
    msg("Reservation cancelled.");
    loadReservations();
  } catch (error) {
    msg(error.message);
  }
}
