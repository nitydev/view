(() => {
  "use strict";

  const state = {
    route: "works",
    works: [],
    currentWorkId: null,
    viewerWork: null,
    editorWork: null,
    editorOrder: [],
    editorOriginalOrder: [],
    editorOriginalTitle: "",
    editorDirty: false,
    lazyObserver: null,
    progressObserver: null,
    toastTimer: null,
    dragIndex: null,
  };

  // DOM References
  const el = {
    headerTitle: document.getElementById("header-title"),
    headerSubtitle: document.getElementById("header-subtitle"),
    headerActions: document.getElementById("header-actions"),
    menuToggleBtn: document.getElementById("menu-toggle-btn"),
    menuCloseBtn: document.getElementById("menu-close-btn"),
    drawer: document.getElementById("nav-drawer"),
    drawerBackdrop: document.getElementById("drawer-backdrop"),
    drawerNavItems: document.querySelectorAll(".drawer-nav-item"),

    viewWorks: document.getElementById("view-works"),
    worksCountLabel: document.getElementById("works-count-label"),
    worksRefreshBtn: document.getElementById("works-refresh-btn"),
    worksGrid: document.getElementById("works-grid"),
    worksEmpty: document.getElementById("works-empty"),

    viewViewer: document.getElementById("view-viewer"),
    viewerCanvas: document.getElementById("viewer-canvas"),
    viewerEmpty: document.getElementById("viewer-empty"),
    viewerEmptyEditBtn: document.getElementById("viewer-empty-edit-btn"),
    viewerHud: document.getElementById("viewer-hud"),
    viewerProgress: document.getElementById("viewer-progress"),
    viewerToWorksBtn: document.getElementById("viewer-to-works-btn"),
    viewerToTopBtn: document.getElementById("viewer-to-top-btn"),
    viewerToEditorBtn: document.getElementById("viewer-to-editor-btn"),

    viewEditor: document.getElementById("view-editor"),
    editorWorkSelect: document.getElementById("editor-work-select"),
    editorTitleInput: document.getElementById("editor-title-input"),
    editorUploadInput: document.getElementById("editor-upload-input"),
    editorUploadStatus: document.getElementById("editor-upload-status"),
    editorDirtyBadge: document.getElementById("editor-dirty-badge"),
    editorImageList: document.getElementById("editor-image-list"),
    editorEmpty: document.getElementById("editor-empty"),
    editorResetBtn: document.getElementById("editor-reset-btn"),
    editorSaveBtn: document.getElementById("editor-save-btn"),

    toast: document.getElementById("toast"),
  };

  // --- API Helpers ---
  async function apiRequest(url, options = {}) {
    const res = await fetch(url, options);
    let data = null;
    try {
      data = await res.json();
    } catch {
      data = null;
    }
    if (!res.ok) {
      const detail = data && data.detail ? data.detail : `HTTP ${res.status}`;
      throw new Error(detail);
    }
    return data;
  }

  function showToast(message, type = "info") {
    el.toast.textContent = message;
    el.toast.className = "toast";
    if (type === "success") el.toast.classList.add("is-success");
    if (type === "error") el.toast.classList.add("is-error");
    el.toast.hidden = false;

    if (state.toastTimer) clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => {
      el.toast.hidden = true;
    }, 2800);
  }

  // --- Drawer Navigation ---
  function openDrawer() {
    el.drawer.classList.add("is-open");
    el.drawer.setAttribute("aria-hidden", "false");
    el.menuToggleBtn.setAttribute("aria-expanded", "true");
    el.drawerBackdrop.hidden = false;
  }

  function closeDrawer() {
    el.drawer.classList.remove("is-open");
    el.drawer.setAttribute("aria-hidden", "true");
    el.menuToggleBtn.setAttribute("aria-expanded", "false");
    el.drawerBackdrop.hidden = true;
  }

  function setActiveNav(route) {
    el.drawerNavItems.forEach((btn) => {
      btn.classList.toggle("is-active", btn.dataset.route === route);
    });
  }

  // --- Hash Routing ---
  function navigate(route, workId = null) {
    closeDrawer();
    const targetWork = workId || state.currentWorkId || (state.works[0] ? state.works[0].id : null);
    if (route === "works") {
      window.location.hash = "#/works";
    } else if (route === "viewer" && targetWork) {
      window.location.hash = `#/viewer/${encodeURIComponent(targetWork)}`;
    } else if (route === "editor" && targetWork) {
      window.location.hash = `#/editor/${encodeURIComponent(targetWork)}`;
    } else {
      window.location.hash = "#/works";
      showToast("先に作品フォルダを用意してください", "error");
    }
  }

  function parseHash() {
    const raw = window.location.hash.replace(/^#\/?/, "");
    const parts = raw.split("/").filter(Boolean);
    const route = parts[0] || "works";
    const workId = parts[1] ? decodeURIComponent(parts[1]) : null;
    if (route === "viewer" || route === "editor") {
      return { route, workId };
    }
    return { route: "works", workId: null };
  }

  async function handleRouteChange() {
    document.body.classList.remove("immersive-mode");
    const { route, workId } = parseHash();
    state.route = route;
    setActiveNav(route);

    el.viewWorks.hidden = route !== "works";
    el.viewViewer.hidden = route !== "viewer";
    el.viewEditor.hidden = route !== "editor";

    if (route !== "viewer") {
      disconnectViewerObservers();
    }

    if (state.works.length === 0) {
      await fetchWorksList();
    }

    if (route === "works") {
      renderHeader("作品一覧", "", null);
      await fetchWorksList();
      renderWorksGrid();
    } else if (route === "viewer") {
      const targetId = workId || state.currentWorkId || (state.works[0] ? state.works[0].id : null);
      if (!targetId) {
        navigate("works");
        return;
      }
      state.currentWorkId = targetId;
      await loadViewer(targetId);
    } else if (route === "editor") {
      const targetId = workId || state.currentWorkId || (state.works[0] ? state.works[0].id : null);
      if (!targetId) {
        navigate("works");
        return;
      }
      state.currentWorkId = targetId;
      await loadEditor(targetId);
    }
  }

  function renderHeader(title, subtitle, actionButtonConfig) {
    el.headerTitle.textContent = title;
    el.headerSubtitle.textContent = subtitle || "";
    el.headerSubtitle.hidden = !subtitle;
    el.headerActions.innerHTML = "";

    if (actionButtonConfig) {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "btn btn-secondary btn-sm";
      btn.textContent = actionButtonConfig.label;
      btn.addEventListener("click", actionButtonConfig.onClick);
      el.headerActions.appendChild(btn);
    }
  }

  // --- ① Works List View ---
  async function fetchWorksList() {
    try {
      const data = await apiRequest("/api/works");
      state.works = Array.isArray(data.works) ? data.works : [];
    } catch (err) {
      showToast(`作品一覧の取得に失敗: ${err.message}`, "error");
    }
  }

  function renderWorksGrid() {
    el.worksGrid.innerHTML = "";
    const count = state.works.length;
    el.worksCountLabel.textContent = `${count} 作品`;
    el.worksEmpty.hidden = count > 0;

    state.works.forEach((work) => {
      const card = document.createElement("article");
      card.className = "work-card";
      card.tabIndex = 0;
      card.setAttribute("role", "button");
      card.setAttribute("aria-label", `${work.title} (${work.count}ページ) を開く`);

      const thumbWrap = document.createElement("div");
      thumbWrap.className = "work-thumb-wrap";

      if (work.thumbnail) {
        const img = document.createElement("img");
        img.className = "work-thumb";
        img.src = work.thumbnail;
        img.alt = work.title;
        img.loading = "lazy";
        img.decoding = "async";
        thumbWrap.appendChild(img);
      } else {
        const placeholder = document.createElement("div");
        placeholder.className = "work-thumb-placeholder";
        placeholder.textContent = "No Image";
        thumbWrap.appendChild(placeholder);
      }

      const badge = document.createElement("span");
      badge.className = "work-count-badge";
      badge.textContent = `${work.count} P`;
      thumbWrap.appendChild(badge);

      const body = document.createElement("div");
      body.className = "work-card-body";

      const title = document.createElement("h2");
      title.className = "work-card-title";
      title.textContent = work.title;

      const editBtn = document.createElement("button");
      editBtn.type = "button";
      editBtn.className = "work-edit-shortcut";
      editBtn.title = "画像を編集";
      editBtn.setAttribute("aria-label", `${work.title} の画像を編集`);
      editBtn.innerHTML = `
        <svg viewBox="0 0 24 24" width="16" height="16" aria-hidden="true">
          <path d="M4 20h4l10.5-10.5a2.1 2.1 0 0 0-3-3L5 17v3z" fill="none" stroke="currentColor" stroke-width="2" stroke-linejoin="round"/>
        </svg>
      `;
      editBtn.addEventListener("click", (ev) => {
        ev.stopPropagation();
        navigate("editor", work.id);
      });

      body.appendChild(title);
      body.appendChild(editBtn);

      card.appendChild(thumbWrap);
      card.appendChild(body);

      const openViewer = () => navigate("viewer", work.id);
      card.addEventListener("click", openViewer);
      card.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter" || ev.key === " ") {
          ev.preventDefault();
          openViewer();
        }
      });

      el.worksGrid.appendChild(card);
    });
  }

  // --- ② Vertical Scroll Viewer ---
  function disconnectViewerObservers() {
    if (state.lazyObserver) {
      state.lazyObserver.disconnect();
      state.lazyObserver = null;
    }
    if (state.progressObserver) {
      state.progressObserver.disconnect();
      state.progressObserver = null;
    }
  }

  async function loadViewer(workId) {
    disconnectViewerObservers();
    el.viewerCanvas.innerHTML = "";
    el.viewerEmpty.hidden = true;
    el.viewerProgress.textContent = "読み込み中...";

    try {
      const work = await apiRequest(`/api/works/${encodeURIComponent(workId)}`);
      state.viewerWork = work;

      renderHeader(work.title, `${work.count} ページ`, {
        label: "編集",
        onClick: () => navigate("editor", work.id),
      });

      const images = Array.isArray(work.images) ? work.images : [];
      if (images.length === 0) {
        el.viewerEmpty.hidden = false;
        el.viewerProgress.textContent = "0 / 0";
        return;
      }

      el.viewerProgress.textContent = `1 / ${images.length}`;
      const fragment = document.createDocumentFragment();

      images.forEach((item, index) => {
        const page = document.createElement("div");
        page.className = "viewer-page";
        page.dataset.pageIndex = String(index + 1);

        const placeholder = document.createElement("div");
        placeholder.className = "viewer-page-placeholder";
        placeholder.textContent = `${index + 1} / ${images.length}`;

        const img = document.createElement("img");
        img.className = "viewer-img";
        img.alt = `${work.title} - ${index + 1}ページ (${item.filename})`;
        img.loading = "lazy";
        img.decoding = "async";

        img.addEventListener("load", () => {
          page.classList.add("is-loaded");
        });
        img.addEventListener("error", () => {
          placeholder.textContent = `読み込み失敗: ${item.filename}`;
        });

        // Load first 3 pages immediately for snappy initial paint; hydrate the rest on scroll
        if (index < 3) {
          img.src = item.url;
        } else {
          img.dataset.src = item.url;
        }

        page.appendChild(placeholder);
        page.appendChild(img);
        fragment.appendChild(page);
      });

      el.viewerCanvas.appendChild(fragment);
      window.scrollTo({ top: 0, behavior: "instant" });

      setupViewerObservers(images.length);
    } catch (err) {
      showToast(`作品の読み込みに失敗: ${err.message}`, "error");
      navigate("works");
    }
  }

  function setupViewerObservers(totalPages) {
    const pages = el.viewerCanvas.querySelectorAll(".viewer-page");

    if ("IntersectionObserver" in window) {
      // Lazy-hydration observer with generous lookahead
      state.lazyObserver = new IntersectionObserver(
        (entries, observer) => {
          entries.forEach((entry) => {
            if (!entry.isIntersecting) return;
            const img = entry.target.querySelector("img[data-src]");
            if (img && img.dataset.src) {
              img.src = img.dataset.src;
              delete img.dataset.src;
            }
            observer.unobserve(entry.target);
          });
        },
        { rootMargin: "900px 0px" }
      );

      // Current reading position observer
      const visibleRatios = new Map();
      state.progressObserver = new IntersectionObserver(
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
            let bestPage = 1;
            let bestRatio = -1;
            visibleRatios.forEach((ratio, pageNum) => {
              if (ratio > bestRatio || (ratio === bestRatio && pageNum < bestPage)) {
                bestRatio = ratio;
                bestPage = pageNum;
              }
            });
            el.viewerProgress.textContent = `${bestPage} / ${totalPages}`;
          }
        },
        { threshold: [0.05, 0.25, 0.5, 0.75] }
      );

      pages.forEach((page) => {
        if (page.querySelector("img[data-src]")) {
          state.lazyObserver.observe(page);
        }
        state.progressObserver.observe(page);
      });
    } else {
      // Fallback for older browsers without IntersectionObserver
      pages.forEach((page) => {
        const img = page.querySelector("img[data-src]");
        if (img && img.dataset.src) {
          img.src = img.dataset.src;
          delete img.dataset.src;
        }
      });
    }
  }

  // --- ③ Image Editor View ---
  function populateEditorWorkSelect(selectedWorkId) {
    el.editorWorkSelect.innerHTML = "";
    state.works.forEach((work) => {
      const opt = document.createElement("option");
      opt.value = work.id;
      opt.textContent = `${work.title} (${work.count}枚)`;
      opt.selected = work.id === selectedWorkId;
      el.editorWorkSelect.appendChild(opt);
    });
  }

  function updateEditorDirtyState() {
    const orderChanged =
      state.editorOrder.length !== state.editorOriginalOrder.length ||
      state.editorOrder.some((item, idx) => item.filename !== state.editorOriginalOrder[idx].filename);
    const titleChanged = el.editorTitleInput.value.trim() !== state.editorOriginalTitle;
    state.editorDirty = orderChanged || titleChanged;

    el.editorDirtyBadge.hidden = !state.editorDirty;
    el.editorSaveBtn.disabled = !state.editorDirty;
    el.editorResetBtn.disabled = !state.editorDirty;
  }

  async function loadEditor(workId) {
    await fetchWorksList();
    populateEditorWorkSelect(workId);
    el.editorUploadStatus.hidden = true;

    try {
      const work = await apiRequest(`/api/works/${encodeURIComponent(workId)}`);
      state.editorWork = work;
      state.editorOrder = work.images.map((item) => ({ ...item }));
      state.editorOriginalOrder = work.images.map((item) => ({ ...item }));
      state.editorOriginalTitle = work.title;
      el.editorTitleInput.value = work.title;

      renderHeader("画像編集", work.title, {
        label: "閲覧",
        onClick: () => navigate("viewer", work.id),
      });

      renderEditorList();
      updateEditorDirtyState();
    } catch (err) {
      showToast(`編集データの取得に失敗: ${err.message}`, "error");
      navigate("works");
    }
  }

  function moveEditorItem(fromIndex, toIndex) {
    if (
      fromIndex === toIndex ||
      fromIndex < 0 ||
      toIndex < 0 ||
      fromIndex >= state.editorOrder.length ||
      toIndex >= state.editorOrder.length
    ) {
      return;
    }
    const [moved] = state.editorOrder.splice(fromIndex, 1);
    state.editorOrder.splice(toIndex, 0, moved);
    renderEditorList();
    updateEditorDirtyState();
  }

  function renderEditorList() {
    el.editorImageList.innerHTML = "";
    const total = state.editorOrder.length;
    el.editorEmpty.hidden = total > 0;

    state.editorOrder.forEach((item, index) => {
      const li = document.createElement("li");
      li.className = "editor-item";
      li.draggable = true;
      li.dataset.index = String(index);

      // HTML5 Drag & Drop (desktop)
      li.addEventListener("dragstart", (ev) => {
        state.dragIndex = index;
        li.classList.add("is-dragging");
        ev.dataTransfer.effectAllowed = "move";
        ev.dataTransfer.setData("text/plain", String(index));
      });
      li.addEventListener("dragend", () => {
        state.dragIndex = null;
        li.classList.remove("is-dragging");
        el.editorImageList.querySelectorAll(".is-drag-over").forEach((node) => {
          node.classList.remove("is-drag-over");
        });
      });
      li.addEventListener("dragover", (ev) => {
        ev.preventDefault();
        ev.dataTransfer.dropEffect = "move";
        if (state.dragIndex !== null && state.dragIndex !== index) {
          li.classList.add("is-drag-over");
        }
      });
      li.addEventListener("dragleave", () => {
        li.classList.remove("is-drag-over");
      });
      li.addEventListener("drop", (ev) => {
        ev.preventDefault();
        li.classList.remove("is-drag-over");
        if (state.dragIndex !== null && state.dragIndex !== index) {
          moveEditorItem(state.dragIndex, index);
        }
      });

      const handle = document.createElement("div");
      handle.className = "drag-handle";
      handle.title = "ドラッグして並び替え";
      handle.setAttribute("aria-hidden", "true");
      handle.innerHTML = `
        <svg viewBox="0 0 24 24" width="20" height="20">
          <circle cx="9" cy="6" r="1.5" fill="currentColor"/>
          <circle cx="15" cy="6" r="1.5" fill="currentColor"/>
          <circle cx="9" cy="12" r="1.5" fill="currentColor"/>
          <circle cx="15" cy="12" r="1.5" fill="currentColor"/>
          <circle cx="9" cy="18" r="1.5" fill="currentColor"/>
          <circle cx="15" cy="18" r="1.5" fill="currentColor"/>
        </svg>
      `;

      // Touch drag support on handle for mobile/tablet
      bindTouchReorder(handle, index);

      const indexBadge = document.createElement("span");
      indexBadge.className = "editor-index";
      indexBadge.textContent = String(index + 1);

      const thumb = document.createElement("img");
      thumb.className = "editor-thumb";
      thumb.src = item.url;
      thumb.alt = item.filename;
      thumb.loading = "lazy";

      const meta = document.createElement("div");
      meta.className = "editor-meta";
      const nameEl = document.createElement("p");
      nameEl.className = "editor-filename";
      nameEl.textContent = item.filename;
      meta.appendChild(nameEl);

      const controls = document.createElement("div");
      controls.className = "editor-order-controls";

      const upBtn = document.createElement("button");
      upBtn.type = "button";
      upBtn.className = "order-btn";
      upBtn.textContent = "↑";
      upBtn.disabled = index === 0;
      upBtn.setAttribute("aria-label", `${item.filename} を上へ移動`);
      upBtn.addEventListener("click", () => moveEditorItem(index, index - 1));

      const downBtn = document.createElement("button");
      downBtn.type = "button";
      downBtn.className = "order-btn";
      downBtn.textContent = "↓";
      downBtn.disabled = index === total - 1;
      downBtn.setAttribute("aria-label", `${item.filename} を下へ移動`);
      downBtn.addEventListener("click", () => moveEditorItem(index, index + 1));

      controls.appendChild(upBtn);
      controls.appendChild(downBtn);

      li.appendChild(handle);
      li.appendChild(indexBadge);
      li.appendChild(thumb);
      li.appendChild(meta);
      li.appendChild(controls);

      el.editorImageList.appendChild(li);
    });
  }

  function bindTouchReorder(handleEl, startIndex) {
    let activeTargetIndex = null;

    handleEl.addEventListener(
      "touchstart",
      (ev) => {
        if (ev.touches.length !== 1) return;
        activeTargetIndex = startIndex;
        const itemEl = handleEl.closest(".editor-item");
        if (itemEl) itemEl.classList.add("is-dragging");
      },
      { passive: true }
    );

    handleEl.addEventListener(
      "touchmove",
      (ev) => {
        if (activeTargetIndex === null) return;
        ev.preventDefault();
        const touch = ev.touches[0];
        const target = document.elementFromPoint(touch.clientX, touch.clientY);
        const targetItem = target ? target.closest(".editor-item") : null;

        el.editorImageList.querySelectorAll(".is-drag-over").forEach((node) => {
          node.classList.remove("is-drag-over");
        });

        if (targetItem && targetItem.dataset.index !== undefined) {
          const idx = Number(targetItem.dataset.index);
          activeTargetIndex = idx;
          if (idx !== startIndex) {
            targetItem.classList.add("is-drag-over");
          }
        }
      },
      { passive: false }
    );

    const finishTouch = () => {
      const fromIndex = startIndex;
      const toIndex = activeTargetIndex;
      activeTargetIndex = null;
      el.editorImageList.querySelectorAll(".editor-item").forEach((node) => {
        node.classList.remove("is-dragging", "is-drag-over");
      });
      if (toIndex !== null && toIndex !== fromIndex) {
        moveEditorItem(fromIndex, toIndex);
      }
    };

    handleEl.addEventListener("touchend", finishTouch);
    handleEl.addEventListener("touchcancel", finishTouch);
  }

  async function saveEditorChanges() {
    if (!state.editorWork) return;

    el.editorSaveBtn.disabled = true;
    el.editorSaveBtn.textContent = "保存中...";

    try {
      const payload = {
        order: state.editorOrder.map((item) => item.filename),
        title: el.editorTitleInput.value.trim() || state.editorWork.id,
      };

      const updated = await apiRequest(
        `/api/works/${encodeURIComponent(state.editorWork.id)}/order`,
        {
          method: "PUT",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      );

      state.editorWork = updated;
      state.editorOrder = updated.images.map((item) => ({ ...item }));
      state.editorOriginalOrder = updated.images.map((item) => ({ ...item }));
      state.editorOriginalTitle = updated.title;
      el.editorTitleInput.value = updated.title;

      await fetchWorksList();
      populateEditorWorkSelect(updated.id);
      renderHeader("画像編集", updated.title, {
        label: "閲覧",
        onClick: () => navigate("viewer", updated.id),
      });
      renderEditorList();
      updateEditorDirtyState();
      showToast("変更を保存しました", "success");
    } catch (err) {
      showToast(`保存に失敗: ${err.message}`, "error");
    } finally {
      el.editorSaveBtn.textContent = "変更を保存";
      updateEditorDirtyState();
    }
  }

  async function handleFileUpload(fileList) {
    if (!state.editorWork || !fileList || fileList.length === 0) return;

    const formData = new FormData();
    Array.from(fileList).forEach((file) => {
      formData.append("files", file);
    });

    el.editorUploadStatus.hidden = false;
    el.editorUploadStatus.textContent = `${fileList.length} 件の画像をアップロード中...`;

    try {
      const result = await apiRequest(
        `/api/works/${encodeURIComponent(state.editorWork.id)}/upload`,
        {
          method: "POST",
          body: formData,
        }
      );

      const added = Array.isArray(result.added) ? result.added : [];
      // Preserve unsaved local order if user was editing, appending newly uploaded files at the end
      const existingNames = new Set(state.editorOrder.map((item) => item.filename));
      added.forEach((item) => {
        if (!existingNames.has(item.filename)) {
          state.editorOrder.push(item);
        }
      });
      state.editorOriginalOrder = result.work.images.map((item) => ({ ...item }));
      state.editorWork = result.work;

      await fetchWorksList();
      populateEditorWorkSelect(state.editorWork.id);
      renderEditorList();
      updateEditorDirtyState();

      el.editorUploadStatus.textContent = `${added.length} 件の画像を追加しました。`;
      showToast(`${added.length} 件の画像を追加しました`, "success");
    } catch (err) {
      el.editorUploadStatus.textContent = `アップロード失敗: ${err.message}`;
      showToast(`アップロード失敗: ${err.message}`, "error");
    } finally {
      el.editorUploadInput.value = "";
    }
  }

  // --- Event Listeners ---
  el.menuToggleBtn.addEventListener("click", openDrawer);
  el.menuCloseBtn.addEventListener("click", closeDrawer);
  el.drawerBackdrop.addEventListener("click", closeDrawer);

  document.addEventListener("keydown", (ev) => {
    if (ev.key === "Escape") closeDrawer();
  });

  el.drawerNavItems.forEach((btn) => {
    btn.addEventListener("click", () => {
      navigate(btn.dataset.route);
    });
  });

  el.worksRefreshBtn.addEventListener("click", async () => {
    await fetchWorksList();
    renderWorksGrid();
    showToast("作品一覧を更新しました");
  });

  el.viewerCanvas.addEventListener("click", () => {
    document.body.classList.toggle("immersive-mode");
  });

  el.viewerToWorksBtn.addEventListener("click", () => navigate("works"));
  el.viewerToTopBtn.addEventListener("click", () => {
    window.scrollTo({ top: 0, behavior: "smooth" });
  });
  el.viewerToEditorBtn.addEventListener("click", () => {
    navigate("editor", state.currentWorkId);
  });
  el.viewerEmptyEditBtn.addEventListener("click", () => {
    navigate("editor", state.currentWorkId);
  });

  el.editorWorkSelect.addEventListener("change", () => {
    const selectedId = el.editorWorkSelect.value;
    if (selectedId) {
      navigate("editor", selectedId);
    }
  });

  el.editorTitleInput.addEventListener("input", updateEditorDirtyState);

  el.editorResetBtn.addEventListener("click", () => {
    state.editorOrder = state.editorOriginalOrder.map((item) => ({ ...item }));
    el.editorTitleInput.value = state.editorOriginalTitle;
    renderEditorList();
    updateEditorDirtyState();
    showToast("変更を元に戻しました");
  });

  el.editorSaveBtn.addEventListener("click", saveEditorChanges);

  el.editorUploadInput.addEventListener("change", (ev) => {
    handleFileUpload(ev.target.files);
  });

  window.addEventListener("hashchange", handleRouteChange);

  // Initial Boot
  handleRouteChange();
})();
