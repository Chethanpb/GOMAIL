"use strict";

function setupSelection() {
  const all = document.querySelector("#select-all");
  if (!all) return;

  const boxes = Array.from(document.querySelectorAll('input[form="bulk"]'));
  const counter = document.querySelector("#selection");
  const buttons = document.querySelectorAll(".bulk-actions button");

  function refresh() {
    const count = boxes.filter(box => box.checked).length;
    all.checked = count === boxes.length;
    all.indeterminate = count > 0 && count < boxes.length;
    counter.textContent = count ? count + " selected" : "Select";
    for (const button of buttons) {
      button.disabled = count === 0;
    }
  }

  all.addEventListener("change", () => {
    for (const box of boxes) {
      box.checked = all.checked;
    }
    refresh();
  });
  for (const box of boxes) {
    box.addEventListener("change", refresh);
  }
  window.addEventListener("pageshow", refresh);
  refresh();
}

function setupShortcuts() {
  document.addEventListener("keydown", event => {
    if (event.key === "Escape") {
      document.querySelector("#nav-toggle").checked = false;
    }
    if (event.ctrlKey || event.altKey || event.metaKey) return;
    if (event.target.matches("input, textarea, select, [contenteditable]")) return;
    if (event.key === "/") {
      event.preventDefault();
      document.querySelector(".search input[type=search]").focus();
    }
    if (event.key === "c" && !document.querySelector("#composer")) {
      document.querySelector(".compose-link").click();
    }
  });
}

for (const button of document.querySelectorAll("[data-confirm]")) {
  button.addEventListener("click", event => {
    if (!window.confirm(button.dataset.confirm)) {
      event.preventDefault();
    }
  });
}

setupSelection();
setupShortcuts();
