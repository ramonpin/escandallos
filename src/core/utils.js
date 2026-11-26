/**
 * Utilidades compartidas entre todos los módulos de EscandalloPro.
 */
(function (root) {
  "use strict";

  const UNITS = ["kg", "g", "L", "ml", "ud", "mjo"];

  const UNIT_ALIASES = {
    kg: "kg",
    kilo: "kg",
    kilos: "kg",
    kilogramo: "kg",
    kilogramos: "kg",
    g: "g",
    gr: "g",
    grs: "g",
    gramo: "g",
    gramos: "g",
    l: "L",
    litro: "L",
    litros: "L",
    ml: "ml",
    mililitro: "ml",
    mililitros: "ml",
    cc: "ml",
    ud: "ud",
    uds: "ud",
    unidad: "ud",
    unidades: "ud",
    pieza: "ud",
    piezas: "ud",
    mjo: "mjo",
    manojo: "mjo",
    manojos: "mjo",
  };

  const MINOR_TITLE_WORDS = new Set([
    "el",
    "la",
    "los",
    "las",
    "lo",
    "un",
    "una",
    "unos",
    "unas",
    "y",
    "e",
    "o",
    "u",
    "ni",
    "que",
    "pero",
    "sino",
    "aunque",
    "como",
    "cuando",
    "donde",
    "mientras",
    "pues",
    "a",
    "al",
    "de",
    "del",
    "en",
    "con",
    "sin",
    "por",
    "para",
    "sobre",
    "entre",
    "hacia",
    "hasta",
    "desde",
    "bajo",
    "contra",
    "durante",
    "mediante",
    "según",
  ]);

  const TITLE_WORD_PATTERN = /[\p{L}\p{N}][\p{L}\p{N}'’.]*/gu;
  const TITLE_ACRONYM_PATTERN = /^(?:\p{Lu}{1,}\.)+\p{Lu}{0,}\.?$/u;

  function byId(id) {
    return typeof document !== "undefined" ? document.getElementById(id) : null;
  }

  function generateId() {
    if (
      typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
    ) {
      try {
        return crypto.randomUUID();
      } catch (_e) {
        // Fallback to timestamp + random
      }
    }
    return "id-" + Date.now().toString(36) + "-" +
      Math.random().toString(36).slice(2, 10);
  }

  function escapeYaml(str) {
    return String(str ?? "")
      .replace(/\\/g, "\\\\")
      .replace(/"/g, '\\"');
  }

  function escapeMdCell(str) {
    return String(str ?? "")
      .replace(/\|/g, "\\|")
      .trim();
  }

  function escapeHtml(str) {
    return String(str ?? "")
      .replace(/&/g, "&amp;")
      .replace(/</g, "&lt;")
      .replace(/>/g, "&gt;")
      .replace(/"/g, "&quot;");
  }

  function foldText(str) {
    return String(str ?? "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim();
  }

  function capitalizeTitleToken(token) {
    if (/\p{N}/u.test(token) || TITLE_ACRONYM_PATTERN.test(token)) return token;
    const lower = token.toLocaleLowerCase("es");
    return lower.charAt(0).toLocaleUpperCase("es") + lower.slice(1);
  }

  function formatTitleCase(value) {
    const text = String(value ?? "").trim().replace(/\s+/g, " ");
    if (!text) return "";

    let position = 0;
    return text.replace(TITLE_WORD_PATTERN, (token) => {
      const isFirst = position === 0;
      position += 1;
      if (!isFirst && MINOR_TITLE_WORDS.has(foldText(token))) {
        return token.toLocaleLowerCase("es");
      }
      return capitalizeTitleToken(token);
    });
  }

  function normalizeUnit(unit) {
    const raw = String(unit ?? "").trim();
    if (!raw) return "kg";
    const direct = UNIT_ALIASES[raw];
    if (direct) return direct;
    return UNIT_ALIASES[raw.toLowerCase()] || "kg";
  }

  function parseLocaleFloat(val) {
    if (typeof val === "number") return Number.isFinite(val) ? val : 0;
    if (val === null || val === undefined || val === "") return 0;
    let s = String(val).trim().replace(/[^0-9.,\-]/g, "");
    if (!s) return 0;
    const hasComma = s.includes(",");
    const hasDot = s.includes(".");
    if (hasComma && hasDot) {
      if (s.lastIndexOf(",") > s.lastIndexOf(".")) {
        s = s.replace(/\./g, "").replace(",", ".");
      } else {
        s = s.replace(/,/g, "");
      }
    } else if (hasComma) {
      s = s.replace(",", ".");
    }
    const num = parseFloat(s);
    return Number.isFinite(num) ? num : 0;
  }

  function roundTo(value, decimals) {
    const num = typeof value === "number" ? value : parseLocaleFloat(value);
    if (!Number.isFinite(num)) return 0;
    const factor = Math.pow(10, decimals);
    return Math.round((num + Number.EPSILON) * factor) / factor;
  }

  function formatNumber(num, decimals = 2) {
    const val = typeof num === "number" ? num : parseLocaleFloat(num);
    if (!Number.isFinite(val)) {
      return (0).toLocaleString("es-ES", {
        minimumFractionDigits: decimals,
        maximumFractionDigits: decimals,
      });
    }
    return val.toLocaleString("es-ES", {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    });
  }

  function formatCurrency(num, symbol = "€") {
    return `${formatNumber(num, 2)} ${symbol}`;
  }

  function slugifyFilename(text) {
    return String(text ?? "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .trim()
      .replace(/[^a-z0-9\s-]/g, "")
      .replace(/[\s_-]+/g, "-")
      .replace(/^-+|-+$/g, "") || "escandallo-cocina";
  }

  function downloadTextFile(content, filename, mime = "application/json") {
    const blob = new Blob([content], { type: `${mime};charset=utf-8` });
    const url = URL.createObjectURL(blob);
    const a = document.createElement("a");
    a.href = url;
    a.download = filename;
    document.body.appendChild(a);
    a.click();
    a.remove();
    setTimeout(() => URL.revokeObjectURL(url), 1000);
  }

  /**
   * Guarda un archivo usando File System Access API cuando está disponible
   * en contexto seguro y recurre a descarga estándar en caso contrario.
   */
  async function saveTextFile({
    content,
    filename,
    mime = "application/json",
    description = "Archivo",
    extensions = [".json"],
    existingHandle = null,
  }) {
    const isFileOrigin = typeof window === "undefined" ||
      window.location.protocol === "file:" ||
      !window.isSecureContext;

    if (existingHandle) {
      try {
        if (typeof existingHandle.queryPermission === "function") {
          let permission = await existingHandle.queryPermission({
            mode: "readwrite",
          });
          if (
            permission !== "granted" &&
            typeof existingHandle.requestPermission === "function"
          ) {
            permission = await existingHandle.requestPermission({
              mode: "readwrite",
            });
          }
          if (permission !== "granted") {
            throw new Error("Permiso de escritura denegado");
          }
        }
        const writable = await existingHandle.createWritable();
        await writable.write(content);
        await writable.close();
        return {
          saved: true,
          method: "overwrite",
          name: existingHandle.name,
          handle: existingHandle,
        };
      } catch (err) {
        if (err && err.name === "AbortError") {
          return { saved: false, cancelled: true, handle: existingHandle };
        }
        console.warn(
          "No se pudo sobrescribir el archivo abierto, se solicitará destino:",
          err,
        );
      }
    }

    if (
      !isFileOrigin &&
      typeof window !== "undefined" &&
      typeof window.showSaveFilePicker === "function"
    ) {
      try {
        const handle = await window.showSaveFilePicker({
          suggestedName: filename,
          types: [{ description, accept: { [mime]: extensions } }],
        });
        const writable = await handle.createWritable();
        await writable.write(content);
        await writable.close();
        return {
          saved: true,
          method: "picker",
          name: handle.name,
          handle,
        };
      } catch (err) {
        if (err && err.name === "AbortError") {
          return { saved: false, cancelled: true, handle: existingHandle };
        }
        console.warn(
          "showSaveFilePicker no disponible o denegado, usando descarga estándar:",
          err,
        );
      }
    }

    downloadTextFile(content, filename, mime);
    return {
      saved: true,
      method: "download",
      name: filename,
      handle: existingHandle,
      isFileOrigin,
    };
  }

  async function copyTextToClipboard(text) {
    if (
      typeof navigator !== "undefined" &&
      navigator.clipboard &&
      typeof navigator.clipboard.writeText === "function"
    ) {
      try {
        await navigator.clipboard.writeText(text);
        return true;
      } catch (_err) {
        // Fallback to textarea
      }
    }

    if (typeof document === "undefined") return false;
    const textarea = document.createElement("textarea");
    textarea.value = text;
    textarea.setAttribute("readonly", "");
    textarea.style.position = "fixed";
    textarea.style.left = "-9999px";
    textarea.style.top = "-9999px";
    document.body.appendChild(textarea);
    textarea.select();
    try {
      return Boolean(document.execCommand("copy"));
    } catch (_err) {
      return false;
    } finally {
      document.body.removeChild(textarea);
    }
  }

  const api = {
    UNITS,
    UNIT_ALIASES,
    byId,
    generateId,
    escapeYaml,
    escapeMdCell,
    escapeHtml,
    foldText,
    formatTitleCase,
    normalizeUnit,
    parseLocaleFloat,
    roundTo,
    formatNumber,
    formatCurrency,
    slugifyFilename,
    downloadTextFile,
    saveTextFile,
    copyTextToClipboard,
  };

  root.EP_UTILS = api;

  if (typeof module !== "undefined" && module.exports) {
    module.exports = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this);
