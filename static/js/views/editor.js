// ③ Image editor screen: title, order, and uploads

import { fetchWork, isAbortError, saveWork, uploadImages } from "../api.js";
import { byId, createElement, ICONS } from "../dom.js";
import { navigate, setLeaveGuard } from "../navigation.js";
import { renderHeader, showToast } from "../shell.js";
import { refreshWorks, store } from "../store.js";
import { initListReorder } from "./reorder.js";

const el = {
  workSelect: byId("editor-work-select"),
  titleInput: byId("editor-title-input"),
  uploadInput: byId("editor-upload-input"),
  uploadStatus: byId("editor-upload-status"),
  dirtyBadge: byId("editor-dirty-badge"),
  imageList: byId("editor-image-list"),
  empty: byId("editor-empty"),
  resetBtn: byId("editor-reset-btn"),
  saveBtn: byId("editor-save-btn"),
};

let savedWork = null; // Last state known to be on the server
let images = []; // Images in the order currently being edited
let isSaving = false;
let isUploading = false;

// --- Rendering ---

function renderWorkSelect(selectedId) {
  el.workSelect.replaceChildren(
    ...store.works.map((work) =>
      createElement("option", {
        value: work.id,
        textContent: `${work.title} (${work.count}枚)`,
        selected: work.id === selectedId,
      })
    )
  );
}

function hasUnsavedChanges() {
  if (!savedWork) return false;
  const saved = savedWork.images;
  return (
    el.titleInput.value.trim() !== savedWork.title ||
    images.length !== saved.length ||
    images.some((item, index) => item.filename !== saved[index].filename)
  );
}

function updateControls() {
  const isDirty = hasUnsavedChanges();
  const isBusy = isSaving || isUploading;
  el.dirtyBadge.hidden = !isDirty;
  el.saveBtn.disabled = !isDirty || isBusy;
  el.resetBtn.disabled = !isDirty || isBusy;
  el.uploadInput.disabled = isBusy || !savedWork;
  el.workSelect.disabled = isBusy;
}

function createMoveButton(item, direction, label, directionText) {
  return createElement("button", {
    type: "button",
    className: "order-btn",
    textContent: label,
    dataset: { direction },
    attrs: { "aria-label": `${item.filename} を${directionText}へ移動` },
  });
}

function createImageItem(item, index) {
  const handle = createElement("div", {
    className: "drag-handle",
    title: "ドラッグして並び替え",
    innerHTML: ICONS.dragHandle,
    attrs: { "aria-hidden": "true" },
  });

  return createElement(
    "li",
    { className: "editor-item", draggable: true, dataset: { index } },
    [
      handle,
      createElement("span", { className: "editor-index", textContent: index + 1 }),
      createElement("img", {
        className: "editor-thumb",
        alt: item.filename,
        loading: "lazy",
        src: item.url,
      }),
      createElement("div", { className: "editor-meta" }, [
        createElement("p", { className: "editor-filename", textContent: item.filename }),
      ]),
      createElement("div", { className: "editor-order-controls" }, [
        createMoveButton(item, "up", "↑", "上"),
        createMoveButton(item, "down", "↓", "下"),
      ]),
    ]
  );
}

function syncListIndices() {
  const total = images.length;
  Array.from(el.imageList.children).forEach((itemEl, index) => {
    itemEl.dataset.index = String(index);
    const indexBadge = itemEl.querySelector(".editor-index");
    if (indexBadge) indexBadge.textContent = String(index + 1);
    const upBtn = itemEl.querySelector('button[data-direction="up"]');
    const downBtn = itemEl.querySelector('button[data-direction="down"]');
    if (upBtn) upBtn.disabled = index === 0;
    if (downBtn) downBtn.disabled = index === total - 1;
  });
  el.empty.hidden = total > 0;
  updateControls();
}

function renderImages() {
  el.imageList.replaceChildren(...images.map(createImageItem));
  syncListIndices();
}

// --- State changes ---

function moveImage(fromIndex, toIndex, focusDirection = null) {
  if (!images[fromIndex] || !images[toIndex] || fromIndex === toIndex) return;
  const [moved] = images.splice(fromIndex, 1);
  images.splice(toIndex, 0, moved);

  const node = el.imageList.children[fromIndex];
  if (node) {
    node.remove();
    el.imageList.insertBefore(node, el.imageList.children[toIndex] || null);
  }
  syncListIndices();

  if (focusDirection && node) {
    const preferred = node.querySelector(`button[data-direction="${focusDirection}"]`);
    const fallbackDirection = focusDirection === "up" ? "down" : "up";
    const fallback = node.querySelector(`button[data-direction="${fallbackDirection}"]`);
    const targetBtn = preferred && !preferred.disabled ? preferred : fallback;
    targetBtn?.focus();
  }
}

/** Discard local edits and show the given server state. */
function resetTo(work) {
  savedWork = work;
  images = [...work.images];
  el.titleInput.value = work.title;
  renderImages();
}

/** Return true if the editor can be left, discarding edits once the user agrees. */
function confirmDiscard() {
  if (!hasUnsavedChanges()) return true;
  if (!window.confirm("未保存の変更があります。破棄して移動しますか？")) return false;
  resetTo(savedWork);
  return true;
}

function openWork(work) {
  resetTo(work);
  renderHeader("画像編集", work.title, {
    label: "閲覧",
    onClick: () => navigate("viewer", work.id),
  });
}

async function refreshWorkSelect(selectedId, { signal } = {}) {
  await refreshWorks({ signal });
  if (signal?.aborted) return;
  renderWorkSelect(selectedId);
}

async function saveChanges() {
  if (!savedWork || isSaving || isUploading) return;

  isSaving = true;
  el.saveBtn.textContent = "保存中...";
  updateControls();
  try {
    const updated = await saveWork(savedWork.id, {
      order: images.map((item) => item.filename),
      title: el.titleInput.value.trim() || savedWork.id,
    });
    openWork(updated);
    await refreshWorkSelect(updated.id);
    showToast("変更を保存しました", "success");
  } catch (err) {
    showToast(`保存に失敗: ${err.message}`, "error");
  } finally {
    isSaving = false;
    el.saveBtn.textContent = "変更を保存";
    updateControls();
  }
}

async function uploadFiles(files) {
  if (!savedWork || files.length === 0 || isUploading || isSaving) return;

  isUploading = true;
  updateControls();
  el.uploadStatus.hidden = false;
  el.uploadStatus.textContent = `${files.length} 件の画像をアップロード中...`;
  try {
    const { added, work } = await uploadImages(savedWork.id, files);

    // Keep unsaved local edits and append only the new files at the end
    const existingNames = new Set(images.map((item) => item.filename));
    images.push(...added.filter((item) => !existingNames.has(item.filename)));
    savedWork = { ...work, title: savedWork.title }; // Uploading never saves the title
    renderImages();
    await refreshWorkSelect(work.id);

    const message = `${added.length} 件の画像を追加しました`;
    el.uploadStatus.textContent = `${message}。`;
    showToast(message, "success");
  } catch (err) {
    const message = `アップロード失敗: ${err.message}`;
    el.uploadStatus.textContent = message;
    showToast(message, "error");
  } finally {
    isUploading = false;
    el.uploadInput.value = "";
    updateControls();
  }
}

// --- Public API ---

export async function showEditor(workId, { signal, skipListRefresh = false } = {}) {
  el.uploadStatus.hidden = true;
  try {
    const tasks = [fetchWork(workId, { signal })];
    if (!skipListRefresh) {
      tasks.push(refreshWorks({ signal }));
    }
    const [work] = await Promise.all(tasks);
    if (signal?.aborted) return;

    renderWorkSelect(work.id);
    openWork(work);
  } catch (err) {
    if (isAbortError(err) || signal?.aborted) return;
    showToast(`編集データの取得に失敗: ${err.message}`, "error");
    navigate("works");
  }
}

export function initEditorView() {
  setLeaveGuard(confirmDiscard);
  initListReorder(el.imageList, (fromIndex, toIndex) => moveImage(fromIndex, toIndex));

  el.imageList.addEventListener("click", (ev) => {
    const btn = ev.target.closest("button[data-direction]");
    if (!btn || btn.disabled) return;
    const itemEl = btn.closest(".editor-item");
    if (!itemEl || !el.imageList.contains(itemEl)) return;
    const index = Number(itemEl.dataset.index);
    const direction = btn.dataset.direction;
    const targetIndex = direction === "up" ? index - 1 : index + 1;
    moveImage(index, targetIndex, direction);
  });

  el.workSelect.addEventListener("change", () => {
    const nextWorkId = el.workSelect.value;
    if (!nextWorkId) return;
    const moved = navigate("editor", nextWorkId);
    if (!moved && savedWork) el.workSelect.value = savedWork.id;
  });

  el.titleInput.addEventListener("input", updateControls);
  el.resetBtn.addEventListener("click", () => {
    if (!savedWork) return;
    resetTo(savedWork);
    showToast("変更を元に戻しました");
  });
  el.saveBtn.addEventListener("click", saveChanges);
  el.uploadInput.addEventListener("change", () => uploadFiles(el.uploadInput.files));

  window.addEventListener("beforeunload", (ev) => {
    if (hasUnsavedChanges()) {
      ev.preventDefault();
    }
  });
}
