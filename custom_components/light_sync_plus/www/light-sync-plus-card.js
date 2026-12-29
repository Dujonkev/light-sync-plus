/* Light Sync Plus - Custom Lovelace Ambiance & Sync Card */

const BUILTIN_AMBIANCES = [
  { key: "cinema", en: "Cinema", fr: "Cinéma", icon: "mdi:movie-open", colors: ["#ff9329", "#3b1d0a"] },
  { key: "gaming", en: "Gaming", fr: "Gaming", icon: "mdi:gamepad-variant", colors: ["#ff00c8", "#00c8ff", "#8c00ff"] },
  { key: "neon", en: "Neon", fr: "Néon", icon: "mdi:led-strip-variant", colors: ["#ff00ff", "#00ffff"] },
  { key: "aurore", en: "Aurora", fr: "Aurore", icon: "mdi:aurora", colors: ["#00ff96", "#0078ff", "#7800ff"] },
  { key: "musique", en: "Music", fr: "Musique", icon: "mdi:music", colors: ["#ff0078", "#00a0ff", "#ffc800"] },
  { key: "fete", en: "Party", fr: "Soirée", icon: "mdi:party-popper", colors: ["#ff3c00", "#ff005a", "#b400ff"] },
  { key: "detente", en: "Relax", fr: "Détente", icon: "mdi:candle", colors: ["#ffaa5a", "#ff7733"] },
  { key: "lecture", en: "Reading", fr: "Lecture", icon: "mdi:book-open-variant", colors: ["#fff1d6", "#e0e8ff"] },
  { key: "nuit", en: "Night", fr: "Nuit", icon: "mdi:weather-night", colors: ["#ff5000", "#1a0b04"] },
  { key: "coucher_soleil", en: "Sunset", fr: "Coucher de soleil", icon: "mdi:weather-sunset", colors: ["#ff5a14", "#ff285a", "#ff963c"] },
  { key: "ocean", en: "Ocean", fr: "Océan", icon: "mdi:waves", colors: ["#005aff", "#00c8dc", "#00ffb4"] },
  { key: "noel", en: "Christmas", fr: "Noël", icon: "mdi:pine-tree", colors: ["#e01414", "#00a83a"] },
  { key: "eteint", en: "All off", fr: "Éteindre", icon: "mdi:lightbulb-off", colors: ["#424242", "#1c1c1c"] },
];

const BUILTIN_KEYS = new Set(["aucune", ...BUILTIN_AMBIANCES.map((a) => a.key)]);
const HEX_COLOR_RE = /^#[0-9a-f]{6}$/i;

const I18N = {
  en: {
    title: "Light Sync Plus",
    sync: "Screen sync",
    circadian: "Circadian",
    brightness: "Sync brightness",
    ambiances: "Ambiances",
    custom: "Saved ambiances",
    saveToggle: "Save current ambiance",
    savePlaceholder: "Ambiance name…",
    saveBtn: "Save",
    flash: "Flash alert",
    wakeStart: "Wake-up",
    fade: "Fade out",
    noFadeLights: "No light is on to fade out.",
    fading: "The lights will fade out over {n} minutes.",
    wakeStop: "Stop wake-up",
    wakeRunning: "Wake-up in progress",
    noWakeLights: "Configure wake_lights in card YAML to start wake-up directly.",
    noEntities: "No Light Sync Plus entities found.",
  },
  fr: {
    title: "Light Sync Plus",
    sync: "Synchro écran",
    circadian: "Selon l'heure",
    brightness: "Luminosité synchro",
    ambiances: "Ambiances",
    custom: "Ambiances enregistrées",
    saveToggle: "Enregistrer l'ambiance",
    savePlaceholder: "Nom de l'ambiance…",
    saveBtn: "Enregistrer",
    flash: "Alerte flash",
    wakeStart: "Réveil",
    fade: "Extinction douce",
    noFadeLights: "Aucune lumière allumée à éteindre.",
    fading: "Les lumières vont s'éteindre en {n} minutes.",
    wakeStop: "Arrêter le réveil",
    wakeRunning: "Réveil en cours",
    noWakeLights: "Configurez wake_lights dans le YAML de la carte pour lancer un réveil.",
    noEntities: "Aucune entité Light Sync Plus détectée.",
  },
};

function escapeHtml(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

function rgbToCss(rgb) {
  if (!Array.isArray(rgb) || rgb.length !== 3) return null;
  const clamp = (v) => {
    const n = Number(v);
    return Number.isFinite(n) ? Math.min(255, Math.max(0, Math.round(n))) : 0;
  };
  return `rgb(${clamp(rgb[0])}, ${clamp(rgb[1])}, ${clamp(rgb[2])})`;
}

class LightSyncPlusCard extends HTMLElement {
  constructor() {
    super();
    this.attachShadow({ mode: "open" });
    this._config = {};
    this._hass = null;
    this._showSaveForm = false;
    this._statusMessage = "";
    this._sliderBusy = false;
  }

  static getStubConfig() {
    return {
      title: "Light Sync Plus",
    };
  }

  static getConfigForm() {
    return {
      schema: [
        { name: "title", selector: { text: {} } },
      ],
    };
  }

  getGridOptions() {
    return { columns: 12, min_columns: 6, rows: "auto" };
  }

  setConfig(config) {
    this._config = { ...(config || {}) };
    this._render();
  }

  getCardSize() {
    return 6;
  }

  set hass(hass) {
    this._hass = hass;
    if (!this._sliderBusy) {
      this._render();
    }
  }

  _lang() {
    const lang = (this._hass && this._hass.language) || "en";
    return lang.toLowerCase().startsWith("fr") ? "fr" : "en";
  }

  _t(key) {
    return (I18N[this._lang()] || I18N.en)[key] || key;
  }

  _findEntity(configuredKey, domain, suffixHints, attrHint) {
    if (this._config[configuredKey]) {
      return this._config[configuredKey];
    }
    if (!this._hass || !this._hass.states) return null;
    const states = Object.values(this._hass.states);
    for (const hint of suffixHints) {
      const match = states.find(
        (s) => s.entity_id.startsWith(`${domain}.`) && s.entity_id.includes(hint)
      );
      if (match) return match.entity_id;
    }
    if (attrHint) {
      const match = states.find(
        (s) => s.entity_id.startsWith(`${domain}.`) && attrHint in (s.attributes || {})
      );
      if (match) return match.entity_id;
    }
    return null;
  }

  _resolveEntities() {
    return {
      syncSwitch: this._findEntity(
        "sync_switch",
        "switch",
        ["synchro_ecran", "screen_sync"],
        "lumieres_mode_natif"
      ),
      circadianSwitch: this._findEntity(
        "circadian_switch",
        "switch",
        ["lumiere_selon_heure", "light_by_time_of_day"],
        "temperature_kelvin"
      ),
      ambianceSelect: this._findEntity("ambiance_select", "select", ["ambiance"], null),
      brightnessNumber: this._findEntity(
        "brightness_number",
        "number",
        ["luminosite_synchro", "sync_brightness"],
        null
      ),
      colorSensor: this._findEntity(
        "color_sensor",
        "sensor",
        ["couleur_actuelle", "couleur_synchro", "sync_color"],
        "nombre_lumieres"
      ),
      circadianSensor: this._findEntity(
        "circadian_sensor",
        "sensor",
        ["temperature_circadienne", "circadian_color_temperature"],
        null
      ),
      wakeProgressSensor: this._findEntity(
        "wake_progress_sensor",
        "sensor",
        ["progression_reveil", "wake_up_progress"],
        null
      ),
      wakeActiveBinary: this._findEntity(
        "wake_active_sensor",
        "binary_sensor",
        ["reveil_actif", "wake_up_active"],
        null
      ),
      stopWakeButton: this._findEntity(
        "stop_wake_button",
        "button",
        ["arreter_reveil", "stop_wake_up"],
        null
      ),
    };
  }

  _serviceData(extra = {}) {
    const data = { ...extra };
    if (this._config.config_entry_id) {
      data.config_entry_id = this._config.config_entry_id;
    }
    return data;
  }

  _callService(domain, service, data) {
    if (!this._hass) return;
    this._hass.callService(domain, service, data);
  }

  _render() {
    if (!this.shadowRoot) return;
    const hass = this._hass;
    const lang = this._lang();
    const title = this._config.title || this._t("title");

    if (!hass) {
      this.shadowRoot.innerHTML = `<ha-card><div style="padding:16px">${escapeHtml(title)}</div></ha-card>`;
      return;
    }

    const ents = this._resolveEntities();
    const syncState = ents.syncSwitch ? hass.states[ents.syncSwitch] : null;
    const circState = ents.circadianSwitch ? hass.states[ents.circadianSwitch] : null;
    const ambState = ents.ambianceSelect ? hass.states[ents.ambianceSelect] : null;
    const brightState = ents.brightnessNumber ? hass.states[ents.brightnessNumber] : null;
    const colorState = ents.colorSensor ? hass.states[ents.colorSensor] : null;
    const circSensorState = ents.circadianSensor ? hass.states[ents.circadianSensor] : null;
    const wakeActiveState = ents.wakeActiveBinary ? hass.states[ents.wakeActiveBinary] : null;
    const wakeProgressState = ents.wakeProgressSensor ? hass.states[ents.wakeProgressSensor] : null;

    const anyFound = Boolean(syncState || circState || ambState || brightState || colorState);

    const syncOn = syncState?.state === "on";
    const circOn = circState?.state === "on";
    const activeAmbiance = ambState?.state || "aucune";
    const allOptions = Array.isArray(ambState?.attributes?.options) ? ambState.attributes.options : [];
    const customAmbiances = allOptions.filter((opt) => !BUILTIN_KEYS.has(opt));

    const brightnessVal = brightState && !Number.isNaN(Number(brightState.state))
      ? Math.round(Number(brightState.state))
      : 60;

    const hexColor =
      colorState && typeof colorState.state === "string" && HEX_COLOR_RE.test(colorState.state)
        ? colorState.state
        : null;
    const paletteAttr = Array.isArray(colorState?.attributes?.palette)
      ? colorState.attributes.palette.map(rgbToCss).filter(Boolean)
      : [];
    const glowCss =
      paletteAttr.length > 1
        ? `linear-gradient(90deg, ${paletteAttr.join(", ")})`
        : hexColor || "var(--primary-color)";
    const glowShadow = hexColor ? `0 0 18px ${hexColor}66` : "none";

    const kelvinRaw =
      (circSensorState && circSensorState.state !== "unknown" && circSensorState.state !== "unavailable"
        ? circSensorState.state
        : circState?.attributes?.temperature_kelvin) || null;
    const kelvinLabel = kelvinRaw ? `${kelvinRaw} K` : "";

    const wakeActive = wakeActiveState?.state === "on";
    const wakeProgress =
      wakeProgressState && !Number.isNaN(Number(wakeProgressState.state))
        ? Math.min(100, Math.max(0, Math.round(Number(wakeProgressState.state))))
        : 0;

    const swatchesHtml = BUILTIN_AMBIANCES.map((amb) => {
      const active = activeAmbiance === amb.key;
      const bg =
        amb.colors.length > 1
          ? `linear-gradient(135deg, ${amb.colors.join(", ")})`
          : amb.colors[0];
      const label = lang === "fr" ? amb.fr : amb.en;
      return `
        <button
          class="swatch ${active ? "active" : ""}"
          data-ambiance="${escapeHtml(amb.key)}"
          aria-pressed="${active ? "true" : "false"}"
          title="${escapeHtml(label)}"
        >
          <span class="swatch-dot" style="background:${bg}">
            <ha-icon icon="${escapeHtml(amb.icon)}"></ha-icon>
          </span>
          <span class="swatch-label">${escapeHtml(label)}</span>
        </button>
      `;
    }).join("");

    const customHtml = customAmbiances.length
      ? `
        <div class="section-label">${escapeHtml(this._t("custom"))}</div>
        <div class="custom-list">
          ${customAmbiances
            .map((name) => {
              const active = activeAmbiance === name;
              return `
                <button
                  class="chip ${active ? "active" : ""}"
                  data-ambiance="${escapeHtml(name)}"
                  aria-pressed="${active ? "true" : "false"}"
                >
                  <ha-icon icon="mdi:star-four-points"></ha-icon>
                  <span>${escapeHtml(name)}</span>
                </button>
              `;
            })
            .join("")}
        </div>
      `
      : "";

    const saveFormHtml = this._showSaveForm
      ? `
        <div class="save-form">
          <input
            type="text"
            id="save-name-input"
            placeholder="${escapeHtml(this._t("savePlaceholder"))}"
            maxlength="60"
            aria-label="${escapeHtml(this._t("savePlaceholder"))}"
          />
          <button class="btn-primary" id="save-confirm-btn">${escapeHtml(this._t("saveBtn"))}</button>
        </div>
      `
      : "";

    const wakeBannerHtml = wakeActive
      ? `
        <div class="wake-banner">
          <div class="wake-meta">
            <ha-icon icon="mdi:weather-sunset-up"></ha-icon>
            <span>${escapeHtml(this._t("wakeRunning"))} (${wakeProgress}%)</span>
          </div>
          <div class="wake-bar">
            <div class="wake-bar-fill" style="width:${wakeProgress}%"></div>
          </div>
        </div>
      `
      : "";

    const statusHtml = this._statusMessage
      ? `<div class="status-note">${escapeHtml(this._statusMessage)}</div>`
      : "";

    this.shadowRoot.innerHTML = `
      <style>
        :host {
          display: block;
        }
        ha-card {
          overflow: hidden;
          position: relative;
        }
        .body {
          padding: 16px;
          display: flex;
          flex-direction: column;
          gap: 14px;
        }
        .header {
          margin: -16px -16px 2px;
          padding: 18px;
          background: ${paletteAttr.length > 1 ? glowCss : hexColor ? `linear-gradient(135deg, ${hexColor}, #1b1464)` : "linear-gradient(135deg, #5f3dc4, #c2255c)"};
          transition: background 0.4s ease;
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 12px;
        }
        .title-wrap {
          display: flex;
          align-items: center;
          gap: 10px;
          min-width: 0;
        }
        .rgb-orb {
          width: 30px;
          height: 30px;
          border-radius: 50%;
          background: ${glowCss};
          box-shadow: ${glowShadow};
          border: 3px solid rgba(255,255,255,0.75);
          flex-shrink: 0;
          transition: background 0.3s ease, box-shadow 0.3s ease;
        }
        .title {
          font-size: 1.25rem;
          font-weight: 700;
          color: #fff;
          text-shadow: 0 1px 3px rgba(0,0,0,0.55);
          white-space: nowrap;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .hex-badge {
          font-family: monospace;
          font-size: 0.78rem;
          padding: 3px 8px;
          border-radius: 999px;
          background: rgba(0,0,0,0.45);
          color: #fff;
        }
        .toggles {
          display: grid;
          grid-template-columns: repeat(2, minmax(0, 1fr));
          gap: 10px;
        }
        .toggle-btn {
          display: flex;
          align-items: center;
          justify-content: space-between;
          gap: 8px;
          padding: 10px 12px;
          border-radius: 12px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.25));
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
          color: var(--primary-text-color);
          cursor: pointer;
          font: inherit;
          font-size: 0.88rem;
          font-weight: 500;
          transition: background 0.2s, border-color 0.2s, transform 0.1s;
        }
        .toggle-btn:active {
          transform: scale(0.98);
        }
        .toggle-btn.on {
          border-color: var(--primary-color);
          background: color-mix(in srgb, var(--primary-color) 18%, transparent);
        }
        .toggle-left {
          display: flex;
          align-items: center;
          gap: 8px;
          min-width: 0;
        }
        .toggle-meta {
          font-size: 0.75rem;
          color: var(--secondary-text-color);
          white-space: nowrap;
        }
        .slider-row {
          display: flex;
          flex-direction: column;
          gap: 6px;
        }
        .slider-head {
          display: flex;
          justify-content: space-between;
          font-size: 0.82rem;
          color: var(--secondary-text-color);
        }
        input[type="range"] {
          width: 100%;
          accent-color: var(--primary-color);
          cursor: pointer;
        }
        .section-label {
          font-size: 0.78rem;
          font-weight: 600;
          color: var(--primary-text-color);
          font-size: 0.95rem;
        }
        .swatch-grid {
          display: grid;
          grid-template-columns: repeat(auto-fill, minmax(84px, 1fr));
          gap: 8px;
        }
        .swatch {
          display: flex;
          flex-direction: column;
          align-items: center;
          gap: 5px;
          padding: 6px 6px 9px;
          border-radius: 16px;
          border: 1px solid transparent;
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
          color: var(--primary-text-color);
          cursor: pointer;
          font: inherit;
          transition: border-color 0.2s, transform 0.1s;
        }
        .swatch:hover {
          border-color: var(--divider-color, rgba(127,127,127,0.4));
        }
        .swatch.active {
          border-color: var(--primary-color);
          box-shadow: 0 0 0 1px var(--primary-color);
        }
        .swatch[data-ambiance="eteint"] {
          grid-column: 1 / -1;
          flex-direction: row;
          justify-content: center;
          padding: 10px 14px;
        }
        .swatch-dot {
          width: 100%;
          height: 46px;
          border-radius: 12px;
          display: flex;
          align-items: center;
          justify-content: center;
          color: #ffffff;
          --mdc-icon-size: 24px;
          filter: saturate(1.05);
          text-shadow: 0 1px 2px rgba(0,0,0,0.5);
        }
        .swatch-label {
          font-size: 0.8rem;
          text-align: center;
          line-height: 1.3;
          max-width: 100%;
          overflow: hidden;
          text-overflow: ellipsis;
        }
        .custom-list {
          display: flex;
          flex-wrap: wrap;
          gap: 6px;
        }
        .chip {
          display: inline-flex;
          align-items: center;
          gap: 6px;
          padding: 6px 10px;
          border-radius: 999px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.3));
          background: var(--secondary-background-color, rgba(127,127,127,0.1));
          color: var(--primary-text-color);
          cursor: pointer;
          font: inherit;
          font-size: 0.8rem;
          --mdc-icon-size: 15px;
        }
        .chip.active {
          border-color: var(--primary-color);
          background: color-mix(in srgb, var(--primary-color) 18%, transparent);
        }
        .actions {
          display: flex;
          flex-wrap: wrap;
          gap: 8px;
        }
        .action-btn {
          flex: 1 1 auto;
          display: inline-flex;
          align-items: center;
          justify-content: center;
          gap: 6px;
          padding: 8px 10px;
          border-radius: 10px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.28));
          background: var(--secondary-background-color, rgba(127,127,127,0.08));
          color: var(--primary-text-color);
          cursor: pointer;
          font: inherit;
          font-size: 0.82rem;
          font-weight: 500;
          --mdc-icon-size: 17px;
        }
        .action-btn.danger {
          border-color: var(--error-color, #db4437);
          color: var(--error-color, #db4437);
        }
        .save-form {
          display: flex;
          gap: 8px;
        }
        .save-form input {
          flex: 1;
          padding: 8px 10px;
          border-radius: 8px;
          border: 1px solid var(--divider-color, rgba(127,127,127,0.35));
          background: var(--card-background-color, transparent);
          color: var(--primary-text-color);
          font: inherit;
          font-size: 0.86rem;
        }
        .btn-primary {
          padding: 8px 14px;
          border-radius: 8px;
          border: none;
          background: var(--primary-color);
          color: var(--text-primary-color, #fff);
          font: inherit;
          font-weight: 600;
          cursor: pointer;
        }
        .wake-banner {
          display: flex;
          flex-direction: column;
          gap: 6px;
          padding: 10px 12px;
          border-radius: 10px;
          background: color-mix(in srgb, var(--warning-color, #ffa600) 16%, transparent);
        }
        .wake-meta {
          display: flex;
          align-items: center;
          gap: 8px;
          font-size: 0.84rem;
          font-weight: 500;
          --mdc-icon-size: 18px;
        }
        .wake-bar {
          height: 6px;
          border-radius: 999px;
          background: rgba(127,127,127,0.25);
          overflow: hidden;
        }
        .wake-bar-fill {
          height: 100%;
          background: linear-gradient(90deg, #ff7b00, #ffd54f);
          transition: width 0.3s ease;
        }
        .status-note {
          font-size: 0.78rem;
          color: var(--secondary-text-color);
        }
        .empty {
          padding: 16px;
          color: var(--secondary-text-color);
          font-size: 0.9rem;
        }
      </style>
      <ha-card>
        ${
          !anyFound
            ? `<div class="empty">${escapeHtml(this._t("noEntities"))}</div>`
            : `
          <div class="body">
            <div class="header">
              <div class="title-wrap">
                <div class="rgb-orb" aria-hidden="true"></div>
                <div class="title">${escapeHtml(title)}</div>
              </div>
              ${hexColor ? `<span class="hex-badge">${escapeHtml(hexColor)}</span>` : ""}
            </div>

            <div class="toggles">
              ${
                ents.syncSwitch
                  ? `
                <button class="toggle-btn ${syncOn ? "on" : ""}" id="btn-sync" aria-pressed="${syncOn}">
                  <span class="toggle-left">
                    <ha-icon icon="${syncOn ? "mdi:television-ambient-light" : "mdi:television-off"}"></ha-icon>
                    <span>${escapeHtml(this._t("sync"))}</span>
                  </span>
                </button>`
                  : ""
              }
              ${
                ents.circadianSwitch
                  ? `
                <button class="toggle-btn ${circOn ? "on" : ""}" id="btn-circadian" aria-pressed="${circOn}">
                  <span class="toggle-left">
                    <ha-icon icon="${circOn ? "mdi:theme-light-dark" : "mdi:white-balance-sunny"}"></ha-icon>
                    <span>${escapeHtml(this._t("circadian"))}</span>
                  </span>
                  ${kelvinLabel ? `<span class="toggle-meta">${escapeHtml(kelvinLabel)}</span>` : ""}
                </button>`
                  : ""
              }
            </div>

            ${
              ents.brightnessNumber
                ? `
              <div class="slider-row">
                <div class="slider-head">
                  <span>${escapeHtml(this._t("brightness"))}</span>
                  <span id="brightness-val">${brightnessVal}%</span>
                </div>
                <input
                  id="brightness-slider"
                  type="range"
                  min="1"
                  max="100"
                  step="1"
                  value="${brightnessVal}"
                  aria-label="${escapeHtml(this._t("brightness"))}"
                />
              </div>`
                : ""
            }

            ${wakeBannerHtml}

            <div class="section-label">${escapeHtml(this._t("ambiances"))}</div>
            <div class="swatch-grid">${swatchesHtml}</div>

            ${customHtml}

            <div class="actions">
              <button class="action-btn" id="btn-save-toggle">
                <ha-icon icon="mdi:content-save-outline"></ha-icon>
                <span>${escapeHtml(this._t("saveToggle"))}</span>
              </button>
              <button class="action-btn" id="btn-flash">
                <ha-icon icon="mdi:alarm-light-outline"></ha-icon>
                <span>${escapeHtml(this._t("flash"))}</span>
              </button>
              <button class="action-btn" id="btn-fade">
                <ha-icon icon="mdi:weather-sunset-down"></ha-icon>
                <span>${escapeHtml(this._t("fade"))}</span>
              </button>
              ${
                wakeActive
                  ? `
                <button class="action-btn danger" id="btn-wake-stop">
                  <ha-icon icon="mdi:alarm-off"></ha-icon>
                  <span>${escapeHtml(this._t("wakeStop"))}</span>
                </button>`
                  : `
                <button class="action-btn" id="btn-wake-start">
                  <ha-icon icon="mdi:weather-sunset-up"></ha-icon>
                  <span>${escapeHtml(this._t("wakeStart"))}</span>
                </button>`
              }
            </div>

            ${saveFormHtml}
            ${statusHtml}
          </div>
        `
        }
      </ha-card>
    `;

    this._bindEvents(ents);
  }

  _bindEvents(ents) {
    const root = this.shadowRoot;
    if (!root) return;

    const syncBtn = root.getElementById("btn-sync");
    if (syncBtn && ents.syncSwitch) {
      syncBtn.addEventListener("click", () => {
        this._callService("switch", "toggle", { entity_id: ents.syncSwitch });
      });
    }

    const circBtn = root.getElementById("btn-circadian");
    if (circBtn && ents.circadianSwitch) {
      circBtn.addEventListener("click", () => {
        this._callService("switch", "toggle", { entity_id: ents.circadianSwitch });
      });
    }

    const slider = root.getElementById("brightness-slider");
    const valEl = root.getElementById("brightness-val");
    if (slider && ents.brightnessNumber) {
      slider.addEventListener("input", () => {
        this._sliderBusy = true;
        if (valEl) valEl.textContent = `${slider.value}%`;
      });
      slider.addEventListener("change", () => {
        this._sliderBusy = false;
        this._callService("number", "set_value", {
          entity_id: ents.brightnessNumber,
          value: Number(slider.value),
        });
      });
    }

    root.querySelectorAll("[data-ambiance]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const ambiance = btn.getAttribute("data-ambiance");
        if (!ambiance) return;
        this._statusMessage = "";
        this._callService(
          "light_sync_plus",
          "appliquer_ambiance",
          this._serviceData({ ambiance })
        );
      });
    });

    const saveToggle = root.getElementById("btn-save-toggle");
    if (saveToggle) {
      saveToggle.addEventListener("click", () => {
        this._showSaveForm = !this._showSaveForm;
        this._statusMessage = "";
        this._render();
        if (this._showSaveForm) {
          const input = this.shadowRoot?.getElementById("save-name-input");
          if (input) input.focus();
        }
      });
    }

    const saveConfirm = root.getElementById("save-confirm-btn");
    const saveInput = root.getElementById("save-name-input");
    if (saveConfirm && saveInput) {
      const submit = () => {
        const name = saveInput.value.trim();
        if (!name) return;
        this._callService(
          "light_sync_plus",
          "enregistrer_ambiance",
          this._serviceData({ nom: name })
        );
        this._showSaveForm = false;
        this._statusMessage = "";
        this._render();
      };
      saveConfirm.addEventListener("click", submit);
      saveInput.addEventListener("keydown", (ev) => {
        if (ev.key === "Enter") submit();
      });
    }

    const flashBtn = root.getElementById("btn-flash");
    if (flashBtn) {
      flashBtn.addEventListener("click", () => {
        this._statusMessage = "";
        this._callService("light_sync_plus", "alerte_lumineuse", this._serviceData());
      });
    }

    const fadeBtn = root.getElementById("btn-fade");
    if (fadeBtn) {
      fadeBtn.addEventListener("click", () => {
        const minutes = Number(this._config.fade_duration) || 15;
        const chosen =
          Array.isArray(this._config.fade_lights) && this._config.fade_lights.length > 0
            ? this._config.fade_lights
            : null;
        if (chosen) {
          const lights = chosen.filter((id) => this._hass.states[id]?.state === "on");
          if (lights.length) {
            this._callService(
              "light_sync_plus",
              "extinction_douce",
              this._serviceData({ lumieres: lights, duree: minutes })
            );
          }
          this._statusMessage = lights.length
            ? this._t("fading").replace("{n}", minutes)
            : this._t("noFadeLights");
        } else {
          this._callService(
            "light_sync_plus",
            "extinction_douce",
            this._serviceData({ duree: minutes })
          );
          this._statusMessage = this._t("fading").replace("{n}", minutes);
        }
        this._render();
      });
    }

    const wakeStopBtn = root.getElementById("btn-wake-stop");
    if (wakeStopBtn) {
      wakeStopBtn.addEventListener("click", () => {
        this._statusMessage = "";
        if (ents.stopWakeButton) {
          this._callService("button", "press", { entity_id: ents.stopWakeButton });
        } else {
          this._callService("light_sync_plus", "arreter_reveil", this._serviceData());
        }
      });
    }

    const wakeStartBtn = root.getElementById("btn-wake-start");
    if (wakeStartBtn) {
      wakeStartBtn.addEventListener("click", () => {
        const wakeLights = this._config.wake_lights;
        if (Array.isArray(wakeLights) && wakeLights.length > 0) {
          this._statusMessage = "";
          this._callService(
            "light_sync_plus",
            "reveil",
            this._serviceData({
              lumieres: wakeLights,
              duree: Number(this._config.wake_duration) || 20,
              luminosite: Number(this._config.wake_brightness) || 80,
            })
          );
        } else {
          this._statusMessage = this._t("noWakeLights");
          this._render();
        }
      });
    }
  }
}

if (!customElements.get("light-sync-plus-card")) {
  customElements.define("light-sync-plus-card", LightSyncPlusCard);
}

window.customCards = window.customCards || [];
if (!window.customCards.some((card) => card.type === "light-sync-plus-card")) {
  window.customCards.push({
    type: "light-sync-plus-card",
    name: "Light Sync Plus",
    description: "Live RGB sync glow, circadian toggle, ambiance swatches, flash alert & wake-up controls.",
    preview: true,
  });
}
