/* Small, dependency-free UX helpers (v8). Everything degrades gracefully without JS. */
document.addEventListener("DOMContentLoaded", () => {
  const t = document.getElementById("today");
  if (t) t.textContent = new Date().toLocaleDateString("en-GB", { weekday: "long", day: "numeric", month: "long", year: "numeric" });

  // 1. Flash messages: success fades out, all can be closed.
  document.querySelectorAll(".alert").forEach((el) => {
    const x = document.createElement("button");
    x.type = "button"; x.className = "close"; x.setAttribute("aria-label", "Dismiss"); x.textContent = "\u00d7";
    x.onclick = () => el.remove();
    el.appendChild(x);
    if (el.classList.contains("alert-success")) setTimeout(() => el.remove(), 6000);
  });

  // 1a. Phone menu: the ☰ button opens and closes the sidebar links.
  const toggle = document.querySelector(".nav-toggle");
  const sidebar = document.querySelector(".sidebar");
  if (toggle && sidebar) {
    const setOpen = (open) => {
      sidebar.classList.toggle("is-open", open);
      toggle.setAttribute("aria-expanded", String(open));
      toggle.setAttribute("aria-label", open ? "Close menu" : "Open menu");
    };
    toggle.addEventListener("click", () => setOpen(!sidebar.classList.contains("is-open")));
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") setOpen(false); });
  }

  // 1b. Top-right profile menu: close when clicking elsewhere or pressing Escape.
  const menu = document.querySelector(".me-menu");
  if (menu) {
    document.addEventListener("click", (e) => { if (!menu.contains(e.target)) menu.removeAttribute("open"); });
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") menu.removeAttribute("open"); });
  }

  // 2. Prevent double submits (e.g. sending a message twice).
  document.querySelectorAll("form").forEach((f) => f.addEventListener("submit", () => {
    const b = f.querySelector("button[type=submit]");
    if (b && f.checkValidity()) setTimeout(() => { b.disabled = true; b.classList.add("is-loading"); }, 0);
  }));

  // 3. Live character counters on textareas / limited inputs.
  document.querySelectorAll(".field textarea, .field input[maxlength]").forEach((el) => {
    const max = +el.getAttribute("maxlength"), min = +el.getAttribute("minlength") || 0;
    if (!max) return;
    const c = document.createElement("span"); c.className = "counter";
    el.insertAdjacentElement("afterend", c);
    const upd = () => {
      const n = el.value.length;
      c.textContent = n + " / " + max + (min && n < min ? " (min " + min + ")" : "");
      c.classList.toggle("short", min > 0 && n > 0 && n < min);
    };
    el.addEventListener("input", upd); upd();
  });

  // 4. Client-side search + risk filter for any table marked data-filterable.
  document.querySelectorAll("[data-filterable]").forEach((table) => {
    const box = document.querySelector("[data-filter-input]");
    const sel = document.querySelector("[data-filter-risk]");
    const empty = document.querySelector(".no-results");
    const rows = [...table.querySelectorAll("tbody tr[data-search]")];
    const run = () => {
      const q = (box?.value || "").toLowerCase().trim(), r = sel?.value || "";
      let shown = 0;
      rows.forEach((row) => {
        const ok = row.dataset.search.includes(q) && (!r || row.dataset.risk === r);
        row.hidden = !ok; if (ok) shown++;
      });
      if (empty) empty.style.display = shown ? "none" : "block";
    };
    box?.addEventListener("input", run); sel?.addEventListener("change", run);
  });

  // 5. Dashboard bubbles: click a circle to show its details panel, click again (or the x) to close.
  const bubbles = document.querySelectorAll(".bubble");
  if (bubbles.length) {
    const panels = document.querySelectorAll(".detail");
    const closeAll = () => {
      panels.forEach((p) => (p.hidden = true));
      bubbles.forEach((b) => { b.setAttribute("aria-expanded", "false"); b.classList.remove("is-open"); });
    };
    closeAll();
    bubbles.forEach((b) => b.addEventListener("click", () => {
      const open = b.getAttribute("aria-expanded") === "true";
      closeAll();
      if (!open) {
        const p = document.getElementById(b.dataset.panel);
        p.hidden = false; b.setAttribute("aria-expanded", "true"); b.classList.add("is-open");
        p.scrollIntoView({ behavior: "smooth", block: "nearest" });
      }
    }));
    panels.forEach((p) => p.querySelector(".detail-close")?.addEventListener("click", closeAll));
    document.addEventListener("keydown", (e) => { if (e.key === "Escape") closeAll(); });
  }

  // 4. What-if form: show the slider value live and apply it when the slider is released.
  document.querySelectorAll("form[data-autosubmit]").forEach((f) => {
    f.querySelectorAll("input[data-bind]").forEach((el) => {
      const out = f.querySelector('[data-out="' + el.dataset.bind + '"]');
      const show = () => { if (out) out.textContent = el.value + (el.dataset.bind.startsWith("score") ? "%" : ""); };
      el.addEventListener("input", show);
      el.addEventListener("change", () => f.requestSubmit());
    });
  });
});

/* Marks form: the weight limit follows the chosen part of the grade (Prefinal / Final). */
document.addEventListener("DOMContentLoaded", () => {
  document.querySelectorAll("[data-period]").forEach((sel) => {
    const form = sel.closest("form");
    const weight = form && form.querySelector("input[name=weight_pct]");
    const out = form && form.querySelector("[data-free-out]");
    if (!weight || !out) return;
    const update = () => {
      const free = parseFloat(sel.selectedOptions[0].dataset.free) || 0;
      out.textContent = free;
      weight.max = Math.max(free, 0.01);
    };
    sel.addEventListener("change", update);
    update();
  });
});

/* In-app confirmation box (replaces the browser's confirm pop-up).
   Any form with data-confirm asks first: data-confirm-title, data-confirm, data-confirm-label. */
(function () {
  let dialog;
  function build() {
    dialog = document.createElement("dialog");
    dialog.className = "confirm-dialog";
    dialog.setAttribute("aria-labelledby", "confirm-title");
    dialog.innerHTML = '<h2 id="confirm-title"></h2><p class="confirm-text"></p>' +
      '<div class="confirm-actions"><button type="button" class="button button-ghost" data-no>Cancel</button>' +
      '<button type="button" class="button button-danger" data-yes></button></div>';
    document.body.appendChild(dialog);
    dialog.addEventListener("click", (e) => { if (e.target === dialog) dialog.close(); });   // click outside
    dialog.querySelector("[data-no]").addEventListener("click", () => dialog.close());
  }
  document.addEventListener("submit", (e) => {
    const form = e.target;
    if (!form.matches || !form.matches("form[data-confirm]") || !window.HTMLDialogElement) return;
    e.preventDefault();
    e.stopImmediatePropagation();           // also skips the "disable the button" helper
    if (!dialog) build();
    dialog.querySelector("h2").textContent = form.dataset.confirmTitle || "Are you sure?";
    dialog.querySelector(".confirm-text").textContent = form.dataset.confirm;
    const yes = dialog.querySelector("[data-yes]");
    yes.textContent = form.dataset.confirmLabel || "Confirm";
    yes.onclick = () => { dialog.close(); form.submit(); };
    dialog.showModal();
    dialog.querySelector("[data-no]").focus();
  }, true);
})();
