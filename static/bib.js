// The race number on the profile pages follows the form while you type. For show only: nothing is saved here.
(function () {
  const bib = document.querySelector("[data-bib]");
  const form = document.querySelector("form[action='/profile'], form[action='/onboarding']");
  if (!bib || !form) return;

  function update() {
    const fields = form.elements;
    const pace = fields.default_pace_group.value;
    bib.querySelector("[data-bib-name]").textContent = fields.display_name.value;
    // The TP number is locked after the first check-in, and then it has no box
    if (fields.tp_id) bib.querySelector("[data-bib-number]").textContent = fields.tp_id.value.replace(/\D/g, "").slice(0, 6) || "000000";
    bib.querySelector("[data-bib-pace]").textContent = pace;
    bib.classList.remove("pace-fast", "pace-medium", "pace-slow");
    if (pace) bib.classList.add("pace-" + pace.toLowerCase());
  }

  form.addEventListener("input", update);
  update(); // the browser may have put back what was typed before a refresh
})();
