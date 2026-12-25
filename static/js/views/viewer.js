// ② Vertical scroll viewer screen

import { fetchWork, isAbortError } from "../api.js";
import { byId, createElement } from "../dom.js";
import { navigate } from "../navigation.js";
import { renderHeader, showToast } from "../shell.js";
import { store } from "../store.js";

// Load the first pages immediately for a snappy initial paint; the rest on scroll
const EAGER_PAGE_COUNT = 3;
const LAZY_LOAD_MARGIN = "900px 0px";
const PROGRESS_THRESHOLDS = [0.05, 0.25, 0.5, 0.75];

const el = {
  canvas: byId("viewer-canvas"),
  empty: byId("viewer-empty"),
  emptyEditBtn: byId("viewer-empty-edit-btn"),
  progress: byId("viewer-progress"),
  toWorksBtn: byId("viewer-to-works-btn"),
  toTopBtn: byId("viewer-to-top-btn"),
  toEditorBtn: byId("viewer-to-editor-btn"),
};

let observers = [];

function disconnectObservers() {
  observers.forEach((observer) => observer.disconnect());
  observers = [];
}

function createPage(work, item, index, total) {
  const pageNum = index + 1;
  const placeholder = createElement("div", {
    className: "viewer-page-placeholder",
    textContent: `${pageNum} / ${total}`,
  });
  const img = createElement("img", {
    className: "viewer-img",
    alt: `${work.title} - ${pageNum}ページ (${item.filename})`,
    loading: index < EAGER_PAGE_COUNT ? "eager" : "lazy",
    decoding: "async",
  });
  const page = createElement(
    "div",
    { className: "viewer-page", dataset: { pageIndex: pageNum } },
    [placeholder, img]
  );

  img.addEventListener("load", () => page.classList.add("is-loaded"));
  img.addEventListener("error", () => {
    page.classList.add("is-error");
    placeholder.textContent = `読み込み失敗: ${item.filename}`;
  });

  if (index < EAGER_PAGE_COUNT) {
    img.src = item.url;
  } else {
    img.dataset.src = item.url;
  }
  return page;
}

const findDeferredImage = (page) => page.querySelector("img[data-src]");

function loadDeferredImage(page) {
  const img = findDeferredImage(page);
  if (!img) return;
  img.src = img.dataset.src;
  delete img.dataset.src;
}

function observeLazyLoading(pages) {
  const observer = new IntersectionObserver(
    (entries) => {
      entries
        .filter((entry) => entry.isIntersecting)
        .forEach((entry) => {
          loadDeferredImage(entry.target);
          observer.unobserve(entry.target);
        });
    },
    { rootMargin: LAZY_LOAD_MARGIN }
  );
  pages.filter(findDeferredImage).forEach((page) => observer.observe(page));
  observers.push(observer);
}

/** Return the page with the highest visible ratio; ties go to the earlier page. */
function findMostVisiblePage(visibleRatios) {
  let bestPage = null;
  let bestRatio = -1;
  for (const [pageNum, ratio] of visibleRatios) {
    if (ratio > bestRatio || (ratio === bestRatio && pageNum < bestPage)) {
      bestPage = pageNum;
      bestRatio = ratio;
    }
  }
  return bestPage;
}

function observeProgress(pages) {
  const visibleRatios = new Map();
  const observer = new IntersectionObserver(
    (entries) => {
      entries.forEach((entry) => {
        const pageNum = Number(entry.target.dataset.pageIndex);
        if (entry.isIntersecting) {
          visibleRatios.set(pageNum, entry.intersectionRatio);
        } else {
          visibleRatios.delete(pageNum);
        }
      });
      if (visibleRatios.size > 0) {
        el.progress.textContent = `${findMostVisiblePage(visibleRatios)} / ${pages.length}`;
      }
    },
    { threshold: PROGRESS_THRESHOLDS }
  );
  pages.forEach((page) => observer.observe(page));
  observers.push(observer);
}

function renderPages(work, images) {
  const pages = images.map((item, index) => createPage(work, item, index, images.length));
  el.progress.textContent = `1 / ${pages.length}`;
  el.canvas.append(...pages);
  window.scrollTo(0, 0);

  if ("IntersectionObserver" in window) {
    observeLazyLoading(pages);
    observeProgress(pages);
  } else {
    pages.forEach(loadDeferredImage);
  }
}

export async function showViewer(workId, { signal } = {}) {
  disconnectObservers();
  el.canvas.replaceChildren();
  el.empty.hidden = true;
  el.progress.textContent = "読み込み中...";

  try {
    const work = await fetchWork(workId, { signal });
    if (signal?.aborted) return;

    renderHeader(work.title, `${work.count} ページ`, {
      label: "編集",
      onClick: () => navigate("editor", work.id),
    });

    const images = Array.isArray(work.images) ? work.images : [];
    if (images.length === 0) {
      el.empty.hidden = false;
      el.progress.textContent = "0 / 0";
      return;
    }
    renderPages(work, images);
  } catch (err) {
    if (isAbortError(err) || signal?.aborted) return;
    showToast(`作品の読み込みに失敗: ${err.message}`, "error");
    navigate("works");
  }
}

export const leaveViewer = disconnectObservers;

export function initViewerView() {
  const openEditor = () => navigate("editor", store.currentWorkId);

  el.canvas.addEventListener("click", () => {
    if (el.canvas.childElementCount > 0) {
      document.body.classList.toggle("immersive-mode");
    }
  });
  el.toWorksBtn.addEventListener("click", () => navigate("works"));
  el.toTopBtn.addEventListener("click", () => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
  el.toEditorBtn.addEventListener("click", openEditor);
  el.emptyEditBtn.addEventListener("click", openEditor);
}
