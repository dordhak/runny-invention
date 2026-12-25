// The "Checked In" badge. The server only sends it once, straight after a check-in.
(function () {
  const region = document.querySelector("[data-toast-region]");
  const template = document.querySelector("template[data-toast]");
  if (!region || !template) return;

  const toast = template.content.firstElementChild.cloneNode(true);
  let timer;

  function close() {
    clearTimeout(timer);
    toast.classList.add("toast--leaving");
    setTimeout(function () { toast.remove(); }, 160);
  }
  function startTimer() {
    clearTimeout(timer);
    timer = setTimeout(close, 4000);
  }
  function holdTimer() { clearTimeout(timer); }

  toast.querySelector(".toast-close").addEventListener("click", close);
  // Don't take it away while someone is reading it or is on the close button
  toast.addEventListener("mouseenter", holdTimer);
  toast.addEventListener("mouseleave", startTimer);
  toast.addEventListener("focusin", holdTimer);
  toast.addEventListener("focusout", startTimer);

  // Screen readers only announce what is added after the live region is on the page
  setTimeout(function () {
    region.append(toast);
    startTimer();
  }, 100);
})();
