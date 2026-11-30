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
    this.render();
  }

  set hass(hass) {
    this._hass = hass;
    this.render();
  }

  getCardSize() {
    return 4;
  }

  render() {
    if (!this.config || !this._hass) {
      return;
    }

    if (!this.shadowRoot) {
      this.attachShadow({ mode: "open" });
    }
    this.shadowRoot.replaceChildren();

    const style = document.createElement("style");
    style.textContent = `
      :host { display: block; }
      ha-card { padding: 16px; }
      h1 { font-size: 1.25rem; margin: 0 0 16px; }
      .reports { display: grid; gap: 12px; }
      .report { border: 1px solid var(--divider-color); border-radius: 8px; padding: 14px; }
      .heading { align-items: baseline; display: flex; flex-wrap: wrap; gap: 8px; justify-content: space-between; }
      h2 { font-size: 1.05rem; margin: 0; }
      .muted, .meta { color: var(--secondary-text-color); }
      .address { font-weight: 500; margin: 8px 0; }
      .description { line-height: 1.45; margin: 8px 0; white-space: pre-wrap; overflow-wrap: anywhere; }
      .meta { display: flex; flex-wrap: wrap; gap: 8px 14px; font-size: 0.9rem; }
      .attachments { display: grid; gap: 8px; grid-template-columns: repeat(auto-fill, minmax(110px, 1fr)); margin-top: 12px; }
      .attachments a { display: block; }
      .attachments img { border-radius: 6px; height: 110px; object-fit: cover; width: 100%; }
      .empty { color: var(--secondary-text-color); padding: 8px 0; }
    `;

    const card = document.createElement("ha-card");
    const title = document.createElement("h1");
    title.textContent = this.config.title;
    card.append(title);

    const reports = this._getReports();
    const list = document.createElement("div");
    list.className = "reports";
    if (!reports.length) {
      const empty = document.createElement("div");
      empty.className = "empty";
      empty.textContent = "No Fixi reports found.";
      list.append(empty);
    } else {
      reports.slice(0, this.config.max_reports).forEach((report) => {
        list.append(this._renderReport(report));
      });
    }

    card.append(list);
    this.shadowRoot.append(style, card);
  }

  _getReports() {
    const states = this._hass.states || {};
    const registry = this._hass.entities || {};
    const allowedEntities = this.config.entities?.length
      ? new Set(this.config.entities)
      : null;

    return Object.values(states)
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

  _renderReport(state) {
    const attributes = state.attributes || {};
    const article = document.createElement("article");
    article.className = "report";

    const heading = document.createElement("div");
    heading.className = "heading";
    const name = document.createElement("h2");
    name.textContent =
      state.attributes?.friendly_name ||
      `${attributes.publicID || state.entity_id} - ${attributes.categoryName || "Fixi report"}`;
    const status = document.createElement("span");
    status.className = "muted";
    status.textContent = state.state;
    heading.append(name, status);
    article.append(heading);

    const address = [attributes.address, attributes.addressDetails]
      .filter(Boolean)
      .join(" ");
    if (address) {
      article.append(this._text("div", "address", address));
    }
    if (attributes.description) {
      article.append(this._text("p", "description", attributes.description));
    }

    const meta = document.createElement("div");
    meta.className = "meta";
    if (attributes.created) {
      meta.append(this._text("span", "", `Reported: ${attributes.created}`));
    }
    if (attributes.likeCount !== undefined) {
      meta.append(this._text("span", "", `Likes: ${attributes.likeCount}`));
    }
    if (attributes.hasComments) {
      meta.append(this._text("span", "", "Comments available"));
    }
    article.append(meta);

    if (this.config.show_attachments && Array.isArray(attributes.attachments)) {
      const attachments = document.createElement("div");
      attachments.className = "attachments";
      attributes.attachments.forEach((value) => {
        const url = this._safeUrl(value);
        if (!url) {
          return;
        }
        const link = document.createElement("a");
        link.href = url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        const image = document.createElement("img");
        image.src = url;
        image.alt = "Fixi report attachment";
        image.loading = "lazy";
        link.append(image);
        attachments.append(link);
      });
      if (attachments.childElementCount) {
        article.append(attachments);
      }
    }

    return article;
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
