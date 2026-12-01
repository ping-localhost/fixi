class FixiReportsCard extends HTMLElement {
  static getConfigElement() {
    return document.createElement("fixi-reports-card-editor");
  }

  static getStubConfig() {
    return {
      title: "Nearby Fixi reports",
      max_reports: 30,
      show_attachments: true,
    };
  }

  setConfig(config) {
    if (!config || typeof config !== "object") {
      throw new Error("A Fixi reports card configuration is required");
    }
    if (config.entities !== undefined && !Array.isArray(config.entities)) {
      throw new Error("The Fixi reports card entities option must be a list");
    }

    this.config = {
      title: "Fixi reports",
      max_reports: 50,
      show_attachments: true,
      show_unavailable: false,
      ...config,
    };

    if (!Number.isInteger(this.config.max_reports) || this.config.max_reports < 1) {
      throw new Error("The Fixi reports card max_reports option must be a positive integer");
    }
    this._renderKey = this._hass ? this._getRenderKey(this._hass) : undefined;
    this.render();
  }

  set hass(hass) {
    const renderKey = this._getRenderKey(hass);
    const shouldRender = renderKey !== this._renderKey;
    this._hass = hass;
    if (shouldRender) {
      this._renderKey = renderKey;
      this.render();
    }
  }

  getCardSize() {
    return 4;
  }

  _getRenderKey(hass) {
    const reports = this._getReports(hass);
    const visibleReports = reports.slice(
      0,
      this.config?.max_reports || reports.length,
    );
    const updateSensor = Object.values(hass.states || {}).find(
      (state) => state.attributes?.fixiLastUpdatedSensor,
    );
    const fallbackUpdateTime = reports.find(
      (state) => state.attributes?.fixiLastUpdated,
    )?.attributes.fixiLastUpdated;

    return JSON.stringify([
      hass.locale?.language,
      hass.language,
      reports.length,
      updateSensor?.state || fallbackUpdateTime,
      visibleReports.map((state) => this._getReportRenderKey(state, hass)),
    ]);
  }

  _getReportRenderKey(state, hass = this._hass) {
    const attributes = state.attributes || {};
    return JSON.stringify([
      state.entity_id,
      hass?.locale?.language,
      hass?.language,
      state.state,
      attributes.publicID,
      attributes.categoryName,
      attributes.address,
      attributes.addressDetails,
      attributes.description,
      attributes.created,
      attributes.likeCount,
      attributes.hasComments,
      this.config?.show_attachments ? attributes.attachments : null,
    ]);
  }

  getGridOptions() {
    return { columns: "full", rows: "auto" };
  }

  render() {
    if (!this.config || !this._hass) {
      return;
    }

    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
    }

    let style = this.shadowRoot.querySelector("style");
    if (!style) {
      style = document.createElement("style");
      style.textContent = `
      :host { display: block; }
      ha-card { overflow: hidden; width: 100%; }
      .card-header { align-items: center; display: flex; gap: 12px; justify-content: space-between; padding: 20px 20px 16px; }
      h1 { font-size: 1.25rem; line-height: 1.3; margin: 0; }
      .header-meta { align-items: flex-end; display: flex; flex-direction: column; gap: 3px; }
      .count { color: var(--secondary-text-color); font-size: 0.85rem; white-space: nowrap; }
      .updated { color: var(--secondary-text-color); font-size: 0.75rem; white-space: nowrap; }
      .reports { display: grid; gap: 12px; grid-template-columns: minmax(0, 1fr); padding: 0 16px 16px; }
      .report { background: var(--ha-card-background, var(--card-background-color)); border: 1px solid var(--divider-color); border-inline-start: 3px solid var(--divider-color); border-radius: 10px; display: flex; flex-direction: column; gap: 12px; min-width: 0; padding: 16px; }
      .report--reported { border-inline-start-color: var(--success-color, #4caf50); }
      .report--in-progress { border-inline-start-color: var(--warning-color, #ff9800); }
      .report--resolved, .report--closed { border-inline-start-color: var(--primary-color, #03a9f4); }
      .report-header { align-items: flex-start; display: flex; gap: 12px; justify-content: space-between; }
      .identity { min-width: 0; }
      .report-id { color: var(--secondary-text-color); font-size: 0.75rem; letter-spacing: 0.02em; }
      h2 { font-size: 1rem; line-height: 1.4; margin: 3px 0 0; overflow-wrap: anywhere; }
      .status { background: var(--secondary-background-color); border-radius: 999px; color: var(--secondary-text-color); flex: 0 0 auto; font-size: 0.75rem; font-weight: 600; line-height: 1.2; padding: 6px 10px; white-space: nowrap; }
      .status--reported { background: rgba(76, 175, 80, 0.14); color: var(--success-color, #4caf50); }
      .status--in-progress { background: rgba(255, 152, 0, 0.15); color: var(--warning-color, #ff9800); }
      .status--resolved, .status--closed { background: rgba(3, 169, 244, 0.14); color: var(--primary-color, #03a9f4); }
      .address { align-items: flex-start; color: var(--primary-text-color); display: flex; font-size: 0.9rem; font-weight: 500; gap: 7px; line-height: 1.4; }
      .address ha-icon { color: var(--secondary-text-color); flex: 0 0 auto; --mdc-icon-size: 17px; }
      .description { color: var(--primary-text-color); font-size: 0.9rem; line-height: 1.55; margin: 0; overflow-wrap: anywhere; white-space: pre-wrap; }
      .description--clamped { -webkit-box-orient: vertical; -webkit-line-clamp: 4; display: -webkit-box; max-height: 6.2em; overflow: hidden; }
      .expand { align-self: flex-start; background: none; border: 0; color: var(--primary-color); cursor: pointer; font: inherit; font-size: 0.82rem; padding: 0; }
      .expand:hover { text-decoration: underline; }
      .meta { border-top: 1px solid var(--divider-color); display: flex; flex-wrap: wrap; gap: 8px 16px; padding-top: 10px; }
      .meta-item { align-items: center; color: var(--secondary-text-color); display: inline-flex; font-size: 0.8rem; gap: 5px; }
      .meta-item ha-icon { --mdc-icon-size: 15px; }
      .attachments { display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(88px, 128px)); }
      .attachments button { appearance: none; aspect-ratio: 4 / 3; background: none; border: 0; border-radius: 8px; cursor: zoom-in; display: block; overflow: hidden; padding: 0; }
      .attachments button:focus-visible { outline: 2px solid var(--primary-color); outline-offset: 2px; }
      .attachments img { height: 100%; object-fit: cover; transition: transform 160ms ease; width: 100%; }
      .attachments button:hover img { transform: scale(1.04); }
      .empty { align-items: center; color: var(--secondary-text-color); display: flex; flex-direction: column; gap: 8px; grid-column: 1 / -1; padding: 36px 16px; text-align: center; }
      .empty ha-icon { --mdc-icon-size: 30px; }
      @media (max-width: 600px) {
        .card-header { padding: 16px 16px 12px; }
        .reports { padding: 0 12px 12px; }
        .report { padding: 14px; }
      }
    `;
      this.shadowRoot.append(style);
    }

    let content = this.shadowRoot.querySelector(".card-content");
    if (!content) {
      content = document.createElement("div");
      content.className = "card-content";
      this.shadowRoot.append(content);
    }
    if (
      !this._cardElements ||
      this._cardElements.card.getRootNode() !== this.shadowRoot
    ) {
      this._cardElements = this._createCardElements(content);
    }

    const { title, headerMeta, list } = this._cardElements;
    if (title.textContent !== this.config.title) {
      title.textContent = this.config.title;
    }
    const reports = this._getReports();
    const visibleReports = reports.slice(0, this.config.max_reports);
    this._expandedDescriptions ??= new Set();
    const visibleReportIds = new Set(
      visibleReports.map((report) =>
        String(report.attributes?.publicID || report.entity_id),
      ),
    );
    this._expandedDescriptions = new Set(
      [...this._expandedDescriptions].filter((id) => visibleReportIds.has(id)),
    );
    const count =
      reports.length > visibleReports.length
        ? `Showing ${visibleReports.length} of ${reports.length}`
        : `${reports.length} ${reports.length === 1 ? "report" : "reports"}`;
    this._setHeaderMeta(headerMeta, "count", count, "count");
    const lastRefresh = this._getLastUpdated(reports);
    this._setHeaderMeta(
      headerMeta,
      "refresh",
      lastRefresh ? `Last refresh ${this._formatDate(lastRefresh)}` : null,
      "updated",
    );
    const latestReportDate = this._getLatestReportDate(reports);
    this._setHeaderMeta(
      headerMeta,
      "latest-report",
      latestReportDate
        ? `Latest report ${this._formatDate(latestReportDate)}`
        : null,
      "updated",
    );
    this._reconcileReports(list, visibleReports);
  }

  _createCardElements(content) {
    const card = document.createElement("ha-card");
    const header = document.createElement("div");
    header.className = "card-header";
    const title = document.createElement("h1");
    const headerMeta = this._text("div", "header-meta", "");
    header.append(title, headerMeta);
    const list = document.createElement("div");
    list.className = "reports";
    card.append(header, list);
    content.append(card);
    return { card, title, headerMeta, list };
  }

  _setHeaderMeta(container, key, value, className) {
    let element = container.querySelector(`[data-meta="${key}"]`);
    if (value === null) {
      element?.remove();
      return;
    }
    if (!element) {
      element = this._text("span", className, value);
      element.dataset.meta = key;
      container.append(element);
    } else if (element.textContent !== value) {
      element.textContent = value;
    }
  }

  _reconcileReports(list, reports) {
    if (!reports.length) {
      this._reportRenderKeys = new Map();
      if (
        list.childElementCount === 1 &&
        list.firstElementChild.classList.contains("empty")
      ) {
        return;
      }
      const empty = document.createElement("div");
      empty.className = "empty";
      const icon = document.createElement("ha-icon");
      icon.setAttribute("icon", "mdi:clipboard-text-search-outline");
      icon.setAttribute("aria-hidden", "true");
      empty.append(icon, this._text("span", "", "No Fixi reports found."));
      list.replaceChildren(empty);
      return;
    }

    const existing = new Map(
      [...list.children]
        .filter((element) => element.matches("article.report"))
        .map((element) => [element.dataset.entityId, element]),
    );
    const previousKeys = this._reportRenderKeys || new Map();
    const nextKeys = new Map();
    const articles = reports.map((report) => {
      const entityId = report.entity_id;
      const renderKey = this._getReportRenderKey(report);
      let article = existing.get(entityId);
      if (!article || previousKeys.get(entityId) !== renderKey) {
        article = this._renderReport(report);
        article.dataset.entityId = entityId;
      }
      nextKeys.set(entityId, renderKey);
      return article;
    });

    articles.forEach((article, index) => {
      const current = list.children[index];
      if (current !== article) {
        list.insertBefore(article, current || null);
      }
    });
    while (list.childElementCount > articles.length) {
      list.lastElementChild.remove();
    }
    this._reportRenderKeys = nextKeys;
  }

  _getReports(hass = this._hass) {
    if (!this.config || !hass) {
      return [];
    }

    const states = hass.states || {};
    const registry = hass.entities || {};
    const allowedEntities = this.config.entities?.length
      ? new Set(this.config.entities)
      : null;

    return Object.values(states)
      .filter((state) => !state.attributes?.fixiLastUpdatedSensor)
      .filter((state) => {
        if (allowedEntities) {
          return allowedEntities.has(state.entity_id);
        }
        return (
          registry[state.entity_id]?.platform === "fixi" ||
          state.attributes?.publicID !== undefined
        );
      })
      .filter(
        (state) =>
          this.config.show_unavailable || state.state !== "unavailable",
      )
      .sort((left, right) => {
        const leftCreated = Date.parse(left.attributes?.created || "") || 0;
        const rightCreated = Date.parse(right.attributes?.created || "") || 0;
        return rightCreated - leftCreated;
      });
  }

  _getLastUpdated(reports) {
    const updateSensor = Object.values(this._hass.states || {}).find(
      (state) => state.attributes?.fixiLastUpdatedSensor,
    );
    const value =
      updateSensor?.state ||
      reports.find((state) => state.attributes?.fixiLastUpdated)?.attributes
        ?.fixiLastUpdated;
    const timestamp = Date.parse(value || "");
    return Number.isNaN(timestamp) ? null : new Date(timestamp).toISOString();
  }

  _getLatestReportDate(reports) {
    let latest = null;
    reports.forEach((state) => {
      const timestamp = Date.parse(state.attributes?.created || "");
      if (!Number.isNaN(timestamp) && (latest === null || timestamp > latest)) {
        latest = timestamp;
      }
    });
    return latest === null ? null : new Date(latest).toISOString();
  }

  _renderReport(state) {
    const attributes = state.attributes || {};
    const reportId = String(attributes.publicID || state.entity_id);
    const statusSlug = this._statusSlug(state.state);
    const article = document.createElement("article");
    article.className = `report report--${statusSlug}`;

    const heading = document.createElement("div");
    heading.className = "report-header";
    const identity = document.createElement("div");
    identity.className = "identity";
    identity.append(this._text("div", "report-id", `Report #${reportId}`));
    const name = document.createElement("h2");
    name.textContent = attributes.categoryName || "Fixi report";
    const status = document.createElement("span");
    status.className = `status status--${statusSlug}`;
    status.textContent = this._statusLabel(state.state);
    identity.append(name);
    heading.append(identity, status);
    article.append(heading);

    const address = [attributes.address, attributes.addressDetails]
      .filter(Boolean)
      .join(" ");
    if (address) {
      const addressElement = this._text("div", "address", address);
      const locationIcon = document.createElement("ha-icon");
      locationIcon.setAttribute("icon", "mdi:map-marker-outline");
      locationIcon.setAttribute("aria-hidden", "true");
      addressElement.prepend(locationIcon);
      article.append(addressElement);
    }
    if (attributes.description) {
      const description = this._text(
        "p",
        "description",
        attributes.description,
      );
      article.append(description);
      if (attributes.description.length > 240) {
        const expanded = this._expandedDescriptions.has(reportId);
        if (!expanded) {
          description.classList.add("description--clamped");
        }
        const expand = document.createElement("button");
        expand.className = "expand";
        expand.type = "button";
        expand.textContent = expanded ? "Show less" : "Show more";
        expand.addEventListener("click", () => {
          if (this._expandedDescriptions.has(reportId)) {
            this._expandedDescriptions.delete(reportId);
            description.classList.add("description--clamped");
            expand.textContent = "Show more";
          } else {
            this._expandedDescriptions.add(reportId);
            description.classList.remove("description--clamped");
            expand.textContent = "Show less";
          }
        });
        article.append(expand);
      }
    }

    const meta = document.createElement("div");
    meta.className = "meta";
    if (attributes.created) {
      meta.append(
        this._metaItem(
          "mdi:clock-outline",
          `Reported ${this._formatDate(attributes.created)}`,
        ),
      );
    }
    if (attributes.likeCount !== undefined) {
      meta.append(
        this._metaItem(
          "mdi:heart-outline",
          `${attributes.likeCount} likes`,
        ),
      );
    }
    if (attributes.hasComments) {
      meta.append(this._metaItem("mdi:comment-outline", "Comments"));
    }
    if (meta.childElementCount) {
      article.append(meta);
    }

    if (this.config.show_attachments && Array.isArray(attributes.attachments)) {
      const attachments = document.createElement("div");
      attachments.className = "attachments";
      attributes.attachments.forEach((value) => {
        const url = this._safeUrl(value);
        if (!url) {
          return;
        }
        const button = document.createElement("button");
        button.type = "button";
        button.setAttribute("aria-label", `Open attachment for report ${reportId}`);
        const image = document.createElement("img");
        image.src = url;
        image.alt = `Attachment for Fixi report ${reportId}`;
        image.loading = "lazy";
        button.addEventListener("click", () => {
          this._showAttachment(url, image.alt);
        });
        button.append(image);
        attachments.append(button);
      });
      if (attachments.childElementCount) {
        article.append(attachments);
      }
    }

    return article;
  }

  _showAttachment(url, alt) {
    this._attachmentDialog?.close();

    const viewer = document.createElement("div");
    const viewerRoot = viewer.attachShadow({ mode: "open" });
    const cardStyle = window.getComputedStyle(this);
    for (const property of [
      "--ha-card-background",
      "--card-background-color",
      "--primary-text-color",
      "--primary-color",
    ]) {
      const value = cardStyle.getPropertyValue(property).trim();
      if (value) {
        viewer.style.setProperty(property, value);
      }
    }
    viewer.style.color = cardStyle.color;
    viewer.style.fontFamily = cardStyle.fontFamily;

    const style = document.createElement("style");
    style.textContent = `
      dialog { background: var(--ha-card-background, var(--card-background-color)); border: 0; border-radius: 12px; color: var(--primary-text-color); max-height: 90vh; max-width: min(94vw, 1200px); overflow: auto; padding: 12px; }
      dialog::backdrop { background: rgba(0, 0, 0, 0.78); }
      img { display: block; max-height: calc(90vh - 56px); max-width: 100%; object-fit: contain; }
      button { background: none; border: 0; color: inherit; cursor: pointer; display: block; font: inherit; margin: 0 0 8px auto; padding: 4px 8px; }
    `;
    const dialog = document.createElement("dialog");
    dialog.setAttribute("aria-label", alt);
    const close = this._text("button", "", "Close");
    close.type = "button";
    close.addEventListener("click", () => dialog.close());
    const image = document.createElement("img");
    image.src = url;
    image.alt = alt;
    dialog.append(close, image);
    dialog.addEventListener("click", (event) => {
      const bounds = dialog.getBoundingClientRect();
      if (
        event.target === dialog &&
        (event.clientX < bounds.left ||
          event.clientX > bounds.right ||
          event.clientY < bounds.top ||
          event.clientY > bounds.bottom)
      ) {
        dialog.close();
      }
    });
    const closeOnNavigation = () => dialog.close();
    window.addEventListener("location-changed", closeOnNavigation);
    dialog.addEventListener(
      "close",
      () => {
        window.removeEventListener("location-changed", closeOnNavigation);
        viewer.remove();
        if (this._attachmentDialog === dialog) {
          this._attachmentDialog = null;
        }
      },
      { once: true },
    );
    viewerRoot.append(style, dialog);
    document.body.append(viewer);
    this._attachmentDialog = dialog;
    dialog.showModal();
  }

  _metaItem(iconName, label) {
    const item = document.createElement("span");
    item.className = "meta-item";
    const icon = document.createElement("ha-icon");
    icon.setAttribute("icon", iconName);
    icon.setAttribute("aria-hidden", "true");
    item.append(icon, this._text("span", "", label));
    return item;
  }

  _formatDate(value) {
    const date = new Date(value);
    if (Number.isNaN(date.getTime())) {
      return String(value);
    }
    return new Intl.DateTimeFormat(this._hass.locale?.language, {
      dateStyle: "medium",
      timeStyle: "short",
    }).format(date);
  }

  _statusLabel(value) {
    return String(value)
      .replace(/([a-z])([A-Z])/g, "$1 $2")
      .replace(/[_-]+/g, " ")
      .trim()
      .replace(/\b\w/g, (letter) => letter.toUpperCase());
  }

  _statusSlug(value) {
    return String(value)
      .replace(/([a-z0-9])([A-Z])/g, "$1-$2")
      .replace(/[^a-zA-Z0-9]+/g, "-")
      .replace(/^-|-$/g, "")
      .toLowerCase();
  }

  _text(tag, className, value) {
    const element = document.createElement(tag);
    if (className) {
      element.className = className;
    }
    element.textContent = String(value);
    return element;
  }

  _safeUrl(value) {
    if (typeof value !== "string") {
      return null;
    }
    try {
      const url = new URL(value, window.location.origin);
      return url.protocol === "https:" || url.protocol === "http:"
        ? url.href
        : null;
    } catch {
      return null;
    }
  }
}

class FixiReportsCardEditor extends HTMLElement {
  setConfig(config) {
    this._config = {
      title: "Fixi reports",
      max_reports: 50,
      show_attachments: true,
      show_unavailable: false,
      ...config,
    };
    this._render();
  }

  set hass(hass) {
    this._hass = hass;
    this._render();
  }

  _render() {
    if (!this._config || !this._hass) {
      return;
    }

    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
    }

    const form = document.createElement("ha-form");
    form.hass = this._hass;
    form.data = this._config;
    form.schema = [
      { name: "title", selector: { text: {} } },
      {
        name: "entities",
        selector: { entity: { multiple: true, filter: { domain: "sensor" } } },
      },
      {
        name: "max_reports",
        selector: { number: { min: 1, max: 200, step: 1, mode: "box" } },
      },
      { name: "show_attachments", selector: { boolean: {} } },
      { name: "show_unavailable", selector: { boolean: {} } },
    ];
    form.computeLabel = ({ name }) =>
      ({
        title: "Title",
        entities: "Entities (leave empty to show all Fixi reports)",
        max_reports: "Maximum reports",
        show_attachments: "Show attachments",
        show_unavailable: "Show unavailable reports",
      })[name];
    form.addEventListener("value-changed", (event) => {
      this._config = { ...this._config, ...event.detail.value };
      this.dispatchEvent(
        new CustomEvent("config-changed", {
          detail: { config: this._config },
          bubbles: true,
          composed: true,
        }),
      );
    });

    this.shadowRoot.replaceChildren(form);
  }
}

if (!customElements.get("fixi-reports-card")) {
  customElements.define("fixi-reports-card", FixiReportsCard);
}

if (!customElements.get("fixi-reports-card-editor")) {
  customElements.define("fixi-reports-card-editor", FixiReportsCardEditor);
}

window.customCards = window.customCards || [];
window.customCards.push({
  type: "fixi-reports-card",
  name: "Fixi Reports",
  description: "Displays nearby Fixi reports, their status, and attachments.",
  documentationURL: "https://github.com/ping-localhost/fixi",
});

if (!window.__fixiReportsBadgeLoaded) {
  window.__fixiReportsBadgeLoaded = true;
  console.log(
    "%c FIXI %c REPORTS ",
    "background:#111827;color:#ffffff;border-radius:6px 0 0 6px;padding:6px 9px;font-weight:800;letter-spacing:0.08em;",
    "background:#2563eb;color:#ffffff;border-radius:0 6px 6px 0;padding:6px 9px;font-weight:800;",
  );
}
