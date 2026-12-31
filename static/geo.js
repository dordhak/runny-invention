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

// Turns a button's words into a spinner while it waits. The spinner only shows after 300 ms, so a quick answer
// doesn't make it flash, and then it stays for at least 500 ms. If it worked, a check shows before the words come back.
function waitingButton(button) {
  let timer;
  let shownAt = 0;
  return {
    start: function () {
      clearTimeout(timer);
      shownAt = 0;
      button.disabled = true;
      button.setAttribute("aria-busy", "true");
      button.dataset.state = "idle";
      timer = setTimeout(function () {
        button.dataset.state = "loading";
        shownAt = performance.now();
      }, 300);
    },
    stop: function (worked, done) {
      clearTimeout(timer);
      const left = shownAt ? Math.max(0, 500 - (performance.now() - shownAt)) : 0;
      timer = setTimeout(function () {
        button.disabled = false;
        button.removeAttribute("aria-busy");
        button.dataset.state = worked ? "done" : "idle";
        if (worked) timer = setTimeout(function () { button.dataset.state = "idle"; }, 1100);
        if (done) done();
      }, left);
    },
  };
}

// Check-in and finish: get the location, then send the form even if there isn't one
document.querySelectorAll("form[data-geo]").forEach(function (form) {
  const button = form.querySelector("button[type=submit]");
  const waiting = waitingButton(button);
  const status = form.querySelector("[data-geo-status]");
  form.addEventListener("submit", function (event) {
    event.preventDefault();
    if (button.disabled) return;
    waiting.start(); // it keeps turning until the next page is here
    status.textContent = "Checking your location...";
    getLocation(function (coords) {
      form.elements.lat.value = coords ? coords.latitude : "";
      form.elements.lng.value = coords ? coords.longitude : "";
      form.submit();
    });
  });
  // The Back button can restore the page with the button still waiting
  window.addEventListener("pageshow", function (event) {
    if (event.persisted) {
      waiting.stop(false);
      status.textContent = "";
    }
  });
});

// Admin venue form: fill in the boxes, but don't send anything
document.querySelectorAll("[data-geo-fill]").forEach(function (button) {
  const form = button.form;
  const waiting = waitingButton(button);
  const status = form.querySelector("[data-geo-status]");
  button.addEventListener("click", function () {
    waiting.start();
    status.textContent = "Checking your location...";
    getLocation(function (coords) {
      waiting.stop(Boolean(coords), function () {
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
