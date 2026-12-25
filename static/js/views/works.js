// ① Works list screen

import { byId, createElement, ICONS } from "../dom.js";
import { navigate } from "../navigation.js";
import { renderHeader, showToast } from "../shell.js";
import { refreshWorks, store } from "../store.js";

const el = {
  countLabel: byId("works-count-label"),
  refreshBtn: byId("works-refresh-btn"),
  grid: byId("works-grid"),
  empty: byId("works-empty"),
};

function createThumbnail(work) {
  if (!work.thumbnail) {
    return createElement("div", {
      className: "work-thumb-placeholder",
      textContent: "No Image",
    });
  }
  return createElement("img", {
    className: "work-thumb",
    alt: work.title,
    loading: "lazy",
    decoding: "async",
    src: work.thumbnail,
  });
}

function createEditButton(work) {
  return createElement("button", {
    type: "button",
    className: "work-edit-shortcut",
    title: "画像を編集",
    innerHTML: ICONS.edit,
    attrs: { "aria-label": `${work.title} の画像を編集` },
    on: {
      click: (ev) => {
        ev.stopPropagation();
        navigate("editor", work.id);
      },
    },
  });
}

function createWorkCard(work) {
  const openViewer = () => navigate("viewer", work.id);

  return createElement(
    "article",
    {
      className: "work-card",
      tabIndex: 0,
      attrs: {
        role: "button",
        "aria-label": `${work.title} (${work.count}ページ) を開く`,
      },
      on: {
        click: openViewer,
        keydown: (ev) => {
          if (ev.key === "Enter" || ev.key === " ") {
            ev.preventDefault();
            openViewer();
          }
        },
      },
    },
    [
      createElement("div", { className: "work-thumb-wrap" }, [
        createThumbnail(work),
        createElement("span", {
          className: "work-count-badge",
          textContent: `${work.count} P`,
        }),
      ]),
      createElement("div", { className: "work-card-body" }, [
        createElement("h2", { className: "work-card-title", textContent: work.title }),
        createEditButton(work),
      ]),
    ]
  );
}

function renderWorks() {
  const count = store.works.length;
  el.countLabel.textContent = `${count} 作品`;
  el.empty.hidden = count > 0;
  el.grid.replaceChildren(...store.works.map(createWorkCard));
}

export async function showWorks({ signal } = {}) {
  renderHeader("作品一覧");
  await refreshWorks({ signal });
  if (signal?.aborted) return;
  renderWorks();
}

export function initWorksView() {
  el.refreshBtn.addEventListener("click", async () => {
    el.refreshBtn.disabled = true;
    try {
      const ok = await refreshWorks();
      if (ok) {
        renderWorks();
        showToast("作品一覧を更新しました");
      }
    } finally {
      el.refreshBtn.disabled = false;
    }
  });
}
