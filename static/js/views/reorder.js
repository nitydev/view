// Delegated drag reordering for the editor list: HTML5 drag & drop on desktop, touch on mobile.

const DRAGGING = "is-dragging";
const DRAG_OVER = "is-drag-over";
const ITEM_SELECTOR = ".editor-item";
const HANDLE_SELECTOR = ".drag-handle";

function clearClass(listEl, className) {
  listEl.querySelectorAll(`.${className}`).forEach((node) => {
    node.classList.remove(className);
  });
}

function getItemIndex(itemEl) {
  const raw = itemEl?.dataset.index;
  if (raw === undefined || raw === "") return null;
  const parsed = Number(raw);
  return Number.isInteger(parsed) ? parsed : null;
}

/** Attach delegated mouse and touch reordering handlers once to listEl. */
export function initListReorder(listEl, onMove) {
  let dragIndex = null;
  let touchSourceIndex = null;
  let touchTargetIndex = null;

  const findListItem = (target) => {
    const itemEl = target?.closest?.(ITEM_SELECTOR);
    return itemEl && listEl.contains(itemEl) ? itemEl : null;
  };

  const resetMouseDrag = () => {
    dragIndex = null;
    clearClass(listEl, DRAGGING);
    clearClass(listEl, DRAG_OVER);
  };

  const resetTouchDrag = () => {
    touchSourceIndex = null;
    touchTargetIndex = null;
    clearClass(listEl, DRAGGING);
    clearClass(listEl, DRAG_OVER);
  };

  // Desktop: HTML5 drag & drop on list items
  listEl.addEventListener("dragstart", (ev) => {
    const itemEl = findListItem(ev.target);
    const index = getItemIndex(itemEl);
    if (index === null) return;
    dragIndex = index;
    itemEl.classList.add(DRAGGING);
    ev.dataTransfer.effectAllowed = "move";
    ev.dataTransfer.setData("text/plain", String(index));
  });

  listEl.addEventListener("dragend", resetMouseDrag);

  listEl.addEventListener("dragover", (ev) => {
    if (dragIndex === null) return;
    const itemEl = findListItem(ev.target);
    if (!itemEl) return;
    ev.preventDefault();
    ev.dataTransfer.dropEffect = "move";
    const overIndex = getItemIndex(itemEl);
    if (overIndex !== null && overIndex !== dragIndex) {
      itemEl.classList.add(DRAG_OVER);
    }
  });

  listEl.addEventListener("dragleave", (ev) => {
    const itemEl = findListItem(ev.target);
    if (itemEl && !itemEl.contains(ev.relatedTarget)) {
      itemEl.classList.remove(DRAG_OVER);
    }
  });

  listEl.addEventListener("drop", (ev) => {
    if (dragIndex === null) return;
    const itemEl = findListItem(ev.target);
    if (!itemEl) return;
    ev.preventDefault();
    const fromIndex = dragIndex;
    const toIndex = getItemIndex(itemEl);
    resetMouseDrag();
    if (toIndex !== null && toIndex !== fromIndex) {
      onMove(fromIndex, toIndex);
    }
  });

  // Mobile/tablet: touch dragging starts from the handle so the list stays scrollable
  listEl.addEventListener(
    "touchstart",
    (ev) => {
      if (ev.touches.length !== 1) return;
      const handleEl = ev.target?.closest?.(HANDLE_SELECTOR);
      if (!handleEl || !listEl.contains(handleEl)) return;
      const itemEl = findListItem(handleEl);
      const index = getItemIndex(itemEl);
      if (index === null) return;
      touchSourceIndex = index;
      touchTargetIndex = index;
      itemEl.classList.add(DRAGGING);
    },
    { passive: true }
  );

  listEl.addEventListener(
    "touchmove",
    (ev) => {
      if (touchSourceIndex === null) return;
      ev.preventDefault();
      clearClass(listEl, DRAG_OVER);

      const { clientX, clientY } = ev.touches[0];
      const targetItem = findListItem(document.elementFromPoint(clientX, clientY));
      if (!targetItem) return;

      const overIndex = getItemIndex(targetItem);
      if (overIndex === null) return;
      touchTargetIndex = overIndex;
      if (overIndex !== touchSourceIndex) {
        targetItem.classList.add(DRAG_OVER);
      }
    },
    { passive: false }
  );

  const finishTouch = () => {
    if (touchSourceIndex === null) return;
    const fromIndex = touchSourceIndex;
    const toIndex = touchTargetIndex;
    resetTouchDrag();
    if (toIndex !== null && toIndex !== fromIndex) {
      onMove(fromIndex, toIndex);
    }
  };

  listEl.addEventListener("touchend", finishTouch);
  listEl.addEventListener("touchcancel", finishTouch);
}
