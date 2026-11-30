/*
===============================================================================
NutriSpoke
CP317 — Software Engineering
===============================================================================

Module:      password-match.js
Purpose:     Show live password confirmation feedback entirely in the browser.

Description:
    Compare unbound form inputs without sending keystrokes to the server or
    storing passwords in application state, attributes, or browser storage.

Contributors:
    Zulqarnain Ali
    Fatima Afzal
    Dezirae Asante
    Toshani Settivari
    Bassil Obeidi

===============================================================================
*/

(() => {
  const SELECTOR = "form[data-password-match]";

  /**
   * Update confirmation styling and an accessible message using current inputs.
   * @param {HTMLFormElement} form - Encryption enablement form to inspect.
   * @returns {void}
   */
  const update = (form) => {
    const password = form.querySelector('input[name="password"]');
    const confirmation = form.querySelector('input[name="confirmation"]');
    const status = form.querySelector("[data-password-match-status]");
    if (!password || !confirmation || !status) return;
    const entered = confirmation.value.length > 0;
    const matches = entered && password.value === confirmation.value;
    confirmation.classList.toggle("is-matching", matches);
    confirmation.classList.toggle("is-mismatching", entered && !matches);
    if (entered) confirmation.setAttribute("aria-invalid", String(!matches));
    else confirmation.removeAttribute("aria-invalid");
    status.dataset.state = !entered ? "empty" : matches ? "match" : "mismatch";
    const message = !entered ? "Enter the same password again."
      : matches ? "Passwords match." : "Passwords do not match yet.";
    if (status.textContent !== message) status.textContent = message;
  };

  // Delegation also covers forms mounted after client-side navigation.
  for (const name of ["input", "change", "focusin"]) {
    document.addEventListener(name, (event) => {
      const form = event.target.closest?.(SELECTOR);
      if (form) update(form);
    });
  }
  document.addEventListener("reset", (event) => {
    if (event.target.matches?.(SELECTOR)) {
      setTimeout(() => update(event.target), 0);
    }
  });
})();
