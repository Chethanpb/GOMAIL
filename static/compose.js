"use strict";

const editor = document.querySelector("#composer");
const files = document.querySelector("#files");
const statusLine = document.querySelector("#save-status");
const version = document.querySelector("#id_version");
const copyFields = document.querySelector("#copy-fields");
const toggle = document.querySelector("#copy-toggle");

function setupCopyFields() {
  toggle.hidden = false;
  const hasCc = document.querySelector("#id_cc").value;
  const hasBcc = document.querySelector("#id_bcc").value;
  copyFields.hidden = !hasCc && !hasBcc;
  toggle.setAttribute("aria-expanded", String(!copyFields.hidden));
  toggle.addEventListener("click", () => {
    copyFields.hidden = !copyFields.hidden;
    toggle.setAttribute("aria-expanded", String(!copyFields.hidden));
  });
}

function showFilenames() {
  const names = document.querySelector("#filenames");
  names.replaceChildren();
  for (const file of files.files) {
    const row = document.createElement("li");
    row.textContent = file.name;
    names.append(row);
  }
}

function hasFileChanges() {
  const removed = editor.querySelector('input[name="remove"]:checked');
  return files.files.length > 0 || Boolean(removed);
}

// A revision counter lets edits made during a request trigger one more save.
let revision = 0;
let savedRevision = 0;
let timer;
let saving = null;
let submitting = false;

async function saveText() {
  const current = revision;
  const data = new FormData(editor);
  data.set("action", "autosave");
  // Only explicit Save and Send requests change attachments.
  data.delete("files");
  data.delete("remove");
  statusLine.textContent = "Saving…";
  try {
    // The two action buttons shadow the native form.action property.
    const url = editor.getAttribute("action");
    const result = await fetch(url, { method: "POST", body: data });
    if (!result.ok || result.redirected) {
      throw new Error("Draft not saved");
    }
    const draft = await result.json();
    version.value = draft.version;
    window.history.replaceState(null, "", draft.url);
    savedRevision = current;
    statusLine.textContent = "Draft saved";
    if (hasFileChanges()) {
      statusLine.textContent = "Text saved. Save draft to keep file changes.";
    }
  } catch {
    statusLine.textContent = "Autosave failed. Save your draft before leaving.";
  } finally {
    saving = null;
    if (!submitting && revision > current) scheduleSave();
  }
}

function scheduleSave() {
  clearTimeout(timer);
  if (saving || submitting) return;
  timer = setTimeout(() => {
    saving = saveText();
  }, 1000);
}

function textChanged() {
  revision += 1;
  statusLine.textContent = "Unsaved changes";
  scheduleSave();
}

editor.addEventListener("input", event => {
  if (event.target.type === "file" || event.target.type === "checkbox") {
    showFilenames();
    statusLine.textContent = "Save draft to keep file changes.";
    return;
  }
  textChanged();
});

editor.addEventListener("submit", async event => {
  event.preventDefault();
  if (submitting) return;
  submitting = true;
  clearTimeout(timer);
  const action = event.submitter?.value || "save";
  for (const button of editor.querySelectorAll("button[name=action]")) {
    button.disabled = true;
  }
  if (saving) await saving;

  // Reuse the latest version, including an autosave that just finished.
  const field = document.createElement("input");
  field.type = "hidden";
  field.name = "action";
  field.value = action;
  editor.append(field);
  editor.submit();
});

window.addEventListener("beforeunload", event => {
  if (!submitting && (revision !== savedRevision || hasFileChanges())) {
    event.preventDefault();
    event.returnValue = true;
  }
});

window.addEventListener("pageshow", event => {
  if (event.persisted && submitting) window.location.reload();
});

setupCopyFields();

// An autofill or fast typist can change a field before this deferred script loads.
const textFields = editor.querySelectorAll('input[type="text"], textarea');
for (const field of textFields) {
  if (field.value !== field.defaultValue) {
    textChanged();
    break;
  }
}
