// UI shared by all screens: header, navigation drawer, and toast.

import { byId, createElement } from "./dom.js";

const el = {
  headerTitle: byId("header-title"),
  headerSubtitle: byId("header-subtitle"),
  headerActions: byId("header-actions"),
  menuToggleBtn: byId("menu-toggle-btn"),
  menuCloseBtn: byId("menu-close-btn"),
  drawer: byId("nav-drawer"),
  drawerBackdrop: byId("drawer-backdrop"),
  drawerNavItems: document.querySelectorAll(".drawer-nav-item"),
  toast: byId("toast"),
};

const TOAST_DURATION_MS = 2800;
let toastTimer = null;
let isDrawerOpen = false;

export function showToast(message, type = "info") {
  el.toast.textContent = message;
  el.toast.className = "toast";
  if (type !== "info") el.toast.classList.add(`is-${type}`);
  el.toast.hidden = false;

  clearTimeout(toastTimer);
  toastTimer = setTimeout(() => {
    el.toast.hidden = true;
  }, TOAST_DURATION_MS);
}

export function renderHeader(title, subtitle = "", action = null) {
  el.headerTitle.textContent = title;
  el.headerSubtitle.textContent = subtitle;
  el.headerSubtitle.hidden = !subtitle;
  el.headerActions.replaceChildren();

  if (action) {
    el.headerActions.append(
      createElement("button", {
        type: "button",
        className: "btn btn-secondary btn-sm",
        textContent: action.label,
        on: { click: action.onClick },
      })
    );
  }
}

function setDrawerOpen(isOpen) {
  if (isOpen === isDrawerOpen) return;
  isDrawerOpen = isOpen;

  el.drawer.classList.toggle("is-open", isOpen);
  el.drawer.setAttribute("aria-hidden", String(!isOpen));
  el.menuToggleBtn.setAttribute("aria-expanded", String(isOpen));
  el.drawerBackdrop.hidden = !isOpen;
  document.body.classList.toggle("drawer-open", isOpen);

  if (isOpen) {
    el.menuCloseBtn.focus();
  } else {
    el.menuToggleBtn.focus();
  }
}

export const closeDrawer = () => setDrawerOpen(false);

export function setActiveNav(route) {
  el.drawerNavItems.forEach((btn) => {
    btn.classList.toggle("is-active", btn.dataset.route === route);
  });
}

export function initDrawer(onSelectRoute) {
  el.menuToggleBtn.addEventListener("click", () => setDrawerOpen(true));
  el.menuCloseBtn.addEventListener("click", closeDrawer);
  el.drawerBackdrop.addEventListener("click", closeDrawer);
  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape" && isDrawerOpen) closeDrawer();
  });
  el.drawerNavItems.forEach((btn) => {
    btn.addEventListener("click", () => onSelectRoute(btn.dataset.route));
  });
}
