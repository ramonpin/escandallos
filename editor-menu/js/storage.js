(function (root) {
  "use strict";

  const STORAGE_KEY = "escandallos.menuSemanal.v1";

  function getModel() {
    return root.MenuSuite && root.MenuSuite.Model;
  }

  function loadWeek() {
    const Model = getModel();
    try {
      const raw = root.localStorage.getItem(STORAGE_KEY);
      if (!raw) return Model.createEmptyWeek();
      const parsed = JSON.parse(raw);
      const normalized = Model.normalizeWeek(parsed);
      return normalized.ok ? normalized.data : Model.createEmptyWeek();
    } catch (_err) {
      return Model.createEmptyWeek();
    }
  }

  function saveWeek(week) {
    try {
      root.localStorage.setItem(STORAGE_KEY, JSON.stringify(week));
      return true;
    } catch (_err) {
      return false;
    }
  }

  function exportJSON(week) {
    const Model = getModel();
    const filename = Model.buildExportFilename(week);
    const payload = JSON.stringify(week, null, 2);
    const blob = new Blob([payload], { type: "application/json;charset=utf-8" });
    const url = URL.createObjectURL(blob);

    const anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = filename;
    document.body.appendChild(anchor);
    anchor.click();
    anchor.remove();

    setTimeout(() => URL.revokeObjectURL(url), 1000);
    return filename;
  }

  async function readJSONFile(file) {
    const Model = getModel();
    if (!file) {
      return { ok: false, error: "No se seleccionó ningún archivo." };
    }
    try {
      const text = await file.text();
      const parsed = JSON.parse(text);
      return Model.normalizeWeek(parsed);
    } catch (_err) {
      return {
        ok: false,
        error: "El archivo no contiene un JSON sintácticamente válido.",
      };
    }
  }

  root.MenuSuite = root.MenuSuite || {};
  root.MenuSuite.Storage = {
    STORAGE_KEY,
    loadWeek,
    saveWeek,
    exportJSON,
    readJSONFile,
  };
})(typeof globalThis !== "undefined" ? globalThis : this);
