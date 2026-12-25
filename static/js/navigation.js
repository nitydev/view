// Hash URLs: #/works, #/viewer/{workId}, #/editor/{workId}

import { closeDrawer, showToast } from "./shell.js";
import { resolveWorkId } from "./store.js";

const WORK_ROUTES = ["viewer", "editor"];

function decodeSegment(raw) {
  try {
    return decodeURIComponent(raw);
  } catch {
    return null;
  }
}

// Asked before leaving the current screen; returns false to stay on it
let leaveGuard = () => true;

export const setLeaveGuard = (guard) => {
  leaveGuard = guard;
};

export const canLeave = () => leaveGuard();

function changeHash(hash) {
  if (hash === window.location.hash) return true;
  if (!canLeave()) return false;
  window.location.hash = hash;
  return true;
}

/** Move to a screen; return false if the user chose to stay on the current one. */
export function navigate(route, workId = null) {
  closeDrawer();
  const targetId = resolveWorkId(workId);

  if (WORK_ROUTES.includes(route) && targetId) {
    return changeHash(`#/${route}/${encodeURIComponent(targetId)}`);
  }
  if (route !== "works") {
    showToast("先に作品フォルダを用意してください", "error");
  }
  return changeHash("#/works");
}

export function parseHash() {
  const [route, workId] = window.location.hash
    .replace(/^#\/?/, "")
    .split("/")
    .filter(Boolean);
  const decodedId = workId ? decodeSegment(workId) : null;
  if (WORK_ROUTES.includes(route) && (!workId || decodedId)) {
    return { route, workId: decodedId };
  }
  return { route: "works", workId: null };
}
