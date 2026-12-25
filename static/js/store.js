// State shared between screens. Screen-specific state lives in each view module.

import { fetchWorks, isAbortError } from "./api.js";
import { showToast } from "./shell.js";

export const store = {
  works: [],
  currentWorkId: null,
};

/** Reload the works list; return true on success, false on failure or abort. */
export async function refreshWorks({ signal } = {}) {
  try {
    store.works = await fetchWorks({ signal });
    return true;
  } catch (err) {
    if (isAbortError(err)) return false;
    showToast(`作品一覧の取得に失敗: ${err.message}`, "error");
    return false;
  }
}

/** Pick the requested work, else the last opened one, else the first one. */
export const resolveWorkId = (workId) =>
  workId || store.currentWorkId || store.works[0]?.id || null;
