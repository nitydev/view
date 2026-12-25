// Entry point: wires up the screens and switches between them on hash changes.

import { byId } from "./dom.js";
import { canLeave, navigate, parseHash } from "./navigation.js";
import { initDrawer, setActiveNav } from "./shell.js";
import { refreshWorks, resolveWorkId, store } from "./store.js";
import { initEditorView, showEditor } from "./views/editor.js";
import { initViewerView, leaveViewer, showViewer } from "./views/viewer.js";
import { initWorksView, showWorks } from "./views/works.js";

const sections = {
  works: byId("view-works"),
  viewer: byId("view-viewer"),
  editor: byId("view-editor"),
};

let activeRouteController = null;

async function handleRouteChange(ev) {
  // Browser back/forward has already changed the URL, so put it back when staying
  if (ev && !canLeave()) {
    window.history.pushState(null, "", ev.oldURL);
    return;
  }

  activeRouteController?.abort();
  const controller = new AbortController();
  activeRouteController = controller;
  const { signal } = controller;

  document.body.classList.remove("immersive-mode");
  const { route, workId } = parseHash();
  setActiveNav(route);
  Object.entries(sections).forEach(([name, section]) => {
    section.hidden = name !== route;
  });

  if (route !== "viewer") leaveViewer();

  if (route === "works") {
    await showWorks({ signal });
    return;
  }

  let prefetchedWorks = false;
  if (!workId && !store.currentWorkId && store.works.length === 0) {
    prefetchedWorks = await refreshWorks({ signal });
    if (signal.aborted) return;
  }

  const targetId = resolveWorkId(workId);
  if (!targetId) {
    navigate("works");
    return;
  }
  store.currentWorkId = targetId;
  if (route === "viewer") {
    await showViewer(targetId, { signal });
  } else {
    await showEditor(targetId, { signal, skipListRefresh: prefetchedWorks });
  }
}

initDrawer(navigate);
initWorksView();
initViewerView();
initEditorView();
window.addEventListener("hashchange", handleRouteChange);
handleRouteChange();
