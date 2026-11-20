/*
 * Bendras eiliškumo keitimas: native HTML5 drag & drop + ↑↓ mygtukai + htmx.
 *
 * Naudojimas:
 *   <div id="x" data-sortable-scope> ...                 – sritis, kuri gauna .reorder-mode
 *     <ul class="sortable-list" hx-post="..." hx-trigger="end" hx-swap="none" hx-include="this"
 *         hx-disinherit="hx-swap hx-include">   ← būtina, kitaip mygtukai sąraše paveldi hx-swap="none"
 *       <li class="sortable-item"><input type="hidden" name="order" value="ID"> ...
 *         <span class="drag-handle">⠿</span>
 *         <span class="reorder-controls"><button data-move="up">↑</button><button data-move="down">↓</button></span>
 *   <button data-sortable-toggle="#x"><span class="when-normal">↕ Keisti</span><span class="when-reorder">✓ Baigti</span></button>
 *
 * Režime .reorder-mode elementai su .reorder-hide paslepiami (CSS).
 * Nuolatinis režimas: <div data-sortable-scope data-sortable-always class="reorder-mode"> –
 *   be perjungimo mygtuko; eilutės turi draggable="true", Esc režimo neišjungia.
 * Tempiama tik to paties sąrašo ribose. Pakeitus tvarką, sąrašui iššaukiamas „end“ įvykis -> htmx POST.
 */
(function () {
  function togglesFor(scope) {
    return scope.id ? document.querySelectorAll(`[data-sortable-toggle="#${scope.id}"]`) : [];
  }

  function setMode(scope, on) {
    if (!scope) return;
    if (!on && scope.hasAttribute("data-sortable-always")) return;
    scope.classList.toggle("reorder-mode", on);
    scope.querySelectorAll(".sortable-item").forEach((li) => (li.draggable = on));
    togglesFor(scope).forEach((btn) => btn.classList.toggle("reorder-on", on));
  }

  const scopeOf = (el) => el.closest("[data-sortable-scope]");
  const inReorder = (el) => scopeOf(el)?.classList.contains("reorder-mode");
  const orderOf = (list) =>
    Array.from(list.querySelectorAll(":scope > .sortable-item")).map((li) => li.id).join(",");
  const save = (list) => htmx.trigger(list, "end");

  function itemAfter(list, y) {
    for (const li of list.querySelectorAll(":scope > .sortable-item:not(.dragging)")) {
      const r = li.getBoundingClientRect();
      if (y < r.top + r.height / 2) return li;
    }
    return null;
  }

  // Režimo perjungimas
  document.addEventListener("click", (e) => {
    const btn = e.target.closest?.("[data-sortable-toggle]");
    if (!btn) return;
    const scope = document.querySelector(btn.dataset.sortableToggle);
    if (scope) setMode(scope, !scope.classList.contains("reorder-mode"));
  });

  // Drag & drop
  let dragged = null;
  let startOrder = null;

  document.addEventListener("dragstart", (e) => {
    const li = e.target.closest?.(".sortable-item");
    if (!li || !inReorder(li)) return;
    dragged = li;
    startOrder = orderOf(li.parentElement);
    li.classList.add("dragging");
    e.dataTransfer.effectAllowed = "move";
    e.dataTransfer.setData("text/plain", li.id); // Firefox reikalauja
  });

  document.addEventListener("dragover", (e) => {
    if (!dragged) return;
    const list = e.target.closest?.(".sortable-list");
    if (!list || list !== dragged.parentElement) return;
    e.preventDefault();
    e.dataTransfer.dropEffect = "move";
    const after = itemAfter(list, e.clientY);
    if (after === null) list.appendChild(dragged);
    else if (after !== dragged.nextElementSibling) list.insertBefore(dragged, after);
  });

  document.addEventListener("drop", (e) => {
    if (dragged) e.preventDefault();
  });

  document.addEventListener("dragend", () => {
    if (!dragged) return;
    const list = dragged.parentElement;
    dragged.classList.remove("dragging");
    if (orderOf(list) !== startOrder) save(list);
    dragged = null;
  });

  // ↑ ↓ mygtukai (telefonams / klaviatūrai)
  document.addEventListener("click", (e) => {
    const btn = e.target.closest?.("[data-move]");
    if (!btn || !inReorder(btn)) return;
    const li = btn.closest(".sortable-item");
    const list = li.parentElement;
    if (btn.dataset.move === "up" && li.previousElementSibling) {
      list.insertBefore(li, li.previousElementSibling);
      save(list);
    } else if (btn.dataset.move === "down" && li.nextElementSibling) {
      list.insertBefore(li.nextElementSibling, li);
      save(list);
    }
    btn.focus();
  });

  // Perpiešus sritį – išeinam iš režimo
  document.addEventListener("htmx:afterSwap", (e) => {
    const target = e.detail.target;
    if (target?.matches?.("[data-sortable-scope]")) setMode(target, false);
  });

  document.addEventListener("keydown", (e) => {
    if (e.key === "Escape") {
      document.querySelectorAll("[data-sortable-scope].reorder-mode").forEach((s) => setMode(s, false));
    }
  });

  // Nepavyko išsaugoti – raudonas rėmelis
  document.addEventListener("htmx:responseError", (e) => {
    if (e.detail.elt?.classList?.contains("sortable-list")) {
      e.detail.elt.style.outlineColor = "var(--bs-danger)";
    }
  });
})();
