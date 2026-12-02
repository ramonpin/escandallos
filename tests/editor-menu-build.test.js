const { describe, it } = require("node:test");
const assert = require("node:assert/strict");
const { execFileSync } = require("node:child_process");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const vm = require("node:vm");

const ROOT_DIR = path.resolve(__dirname, "..");

describe("Ensamblado autónomo de editor-menu.html", () => {
  it("incrusta CSS y los 4 scripts inline antes de </body> en el orden esperado", () => {
    const tmpDir = fs.mkdtempSync(path.join(os.tmpdir(), "editor-menu-build-"));
    const tmpOutput = path.join(tmpDir, "editor-menu.html");

    try {
      execFileSync(
        "python3",
        ["-B", "-c", "import build, sys; build.assemble_menu_editor(sys.argv[1])", tmpOutput],
        { cwd: ROOT_DIR, stdio: "pipe" },
      );

      assert.ok(fs.existsSync(tmpOutput), "Debe generar el archivo HTML de salida");
      const html = fs.readFileSync(tmpOutput, "utf8");
      assert.ok(html.length > 0, "El HTML ensamblado no debe estar vacío");

      assert.ok(
        !html.includes('<link rel="stylesheet" href="styles.css">'),
        "No debe quedar enlace externo a styles.css",
      );
      assert.ok(
        !/<script\s+[^>]*src="js\//i.test(html),
        "No debe quedar ningún script externo apuntando a js/",
      );

      const styleMatch = html.match(/<style>([\s\S]*?)<\/style>/);
      assert.ok(styleMatch, "Debe incluir el bloque <style> incrustado");
      assert.ok(
        styleMatch[1].includes(".app-header"),
        "El CSS incrustado debe incluir reglas de editor-menu/styles.css (.app-header)",
      );
      assert.ok(
        styleMatch[1].includes("@media print"),
        "El CSS incrustado debe incluir las reglas @media print",
      );

      const pdfRootIdx = html.indexOf('<div id="pdfPrintRoot"');
      const bodyCloseIdx = html.lastIndexOf("</body>");
      assert.ok(pdfRootIdx !== -1, "Debe conservar <div id=\"pdfPrintRoot\">");
      assert.ok(bodyCloseIdx !== -1, "Debe conservar </body>");
      assert.ok(pdfRootIdx < bodyCloseIdx, "pdfPrintRoot debe ir antes de </body>");

      const scriptMatches = [...html.matchAll(/<script>([\s\S]*?)<\/script>/g)];
      assert.equal(
        scriptMatches.length,
        4,
        "Debe contener exactamente 4 bloques <script> inline",
      );

      for (const match of scriptMatches) {
        assert.ok(
          match.index > pdfRootIdx && match.index < bodyCloseIdx,
          "Cada bloque <script> inline debe ubicarse después de pdfPrintRoot y antes de </body>",
        );
        assert.doesNotThrow(() => {
          new vm.Script(match[1]);
        }, "Cada bloque <script> inline debe ser JavaScript sintácticamente válido");
      }

      const expectedMarkers = [
        "MenuSuite.Model",
        "MenuSuite.Storage",
        "MenuSuite.Pdf",
        "DOMContentLoaded",
      ];
      expectedMarkers.forEach((marker, idx) => {
        assert.ok(
          scriptMatches[idx][1].includes(marker),
          `El bloque <script> #${idx + 1} debe corresponder a ${marker}`,
        );
      });
    } finally {
      fs.rmSync(tmpDir, { recursive: true, force: true });
    }
  });
});
