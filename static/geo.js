// Location helper for check-in, finish and the venue form.
// The server makes every decision. This file only collects the location and sends it.

function getLocation(done) {
  let answered = false;
  function answer(coords) {
    if (answered) return;
    answered = true;
    done(coords);
  }
  // Location is missing on old browsers and on pages that aren't HTTPS
  if (!navigator.geolocation) return answer(null);
  // The browser's own timeout doesn't run while the permission box is open, so keep a longer one too
  setTimeout(function () { answer(null); }, 25000);
  navigator.geolocation.getCurrentPosition(
    function (position) { answer(position.coords); },
    function () { answer(null); },
    { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 }
  );
}

// Check-in and finish: get the location, then send the form even if there isn't one
document.querySelectorAll("form[data-geo]").forEach(function (form) {
  const button = form.querySelector("button[type=submit]");
  const status = form.querySelector("[data-geo-status]");
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (button.disabled) return;
    button.disabled = true;
    status.textContent = "Checking your location...";
    getLocation(function (coords) {
      form.elements.lat.value = coords ? coords.latitude : "";
      form.elements.lng.value = coords ? coords.longitude : "";
      form.submit();
    });
  });
  // The Back button can restore the page with the button still disabled
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      button.disabled = false;
      status.textContent = "";
    }
  });
});

// Admin venue form: fill in the boxes, but don't send anything
document.querySelectorAll("[data-geo-fill]").forEach(function (button) {
  const form = button.form;
  const status = form.querySelector("[data-geo-status]");
  button.addEventListener("click", function () {
    button.disabled = true;
    status.textContent = "Checking your location...";
    getLocation(function (coords) {
      button.disabled = false;
      if (!coords) {
        status.textContent = "Location isn't available. Type the coordinates instead.";
        return;
      }
      form.elements.lat.value = coords.latitude.toFixed(6);
      form.elements.lng.value = coords.longitude.toFixed(6);
      status.textContent = "Location added, accurate to about " + Math.round(coords.accuracy) + " m. Save to use it.";
    });
  });
});

// Finish page clock. For display only: the server works out the real time.
document.querySelectorAll("[data-elapsed]").forEach(function (clock) {
  const startSeconds = Number(clock.dataset.elapsed);
  const loadedAt = Date.now();
  setInterval(function () {
    const total = startSeconds + Math.floor((Date.now() - loadedAt) / 1000);
    clock.textContent = Math.floor(total / 60) + ":" + String(total % 60).padStart(2, "0");
    // The glass in front of the photo opens one rib every two minutes
    document.querySelectorAll(".counting .shut").forEach(function (rib) {
      if (Number(rib.style.getPropertyValue("--i")) < Math.floor(total / 120)) rib.classList.remove("shut");
    });
  }, 1000);
});
