import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = path.resolve("app/resources/templates");
const previewDir = path.resolve(".tmp/template-preview");
await fs.mkdir(outputDir, { recursive: true });
await fs.mkdir(previewDir, { recursive: true });

const workbook = Workbook.create();
const notes = workbook.worksheets.add("Notas");
const instructions = workbook.worksheets.add("Instruções");

notes.showGridLines = false;
notes.getRange("A1:E1").merge();
notes.getRange("A1").values = [["PLANILHA PARA DOWNLOAD DE NFS-e"]];
notes.getRange("A1:E1").format = {
  fill: "#17365D",
  font: { bold: true, color: "#FFFFFF", size: 16 },
  horizontalAlignment: "center",
  verticalAlignment: "center",
};
notes.getRange("A1:E1").format.rowHeight = 30;
notes.getRange("A2:E2").merge();
notes.getRange("A2").values = [["Preencha uma nota por linha. Número e data de emissão são obrigatórios."]];
notes.getRange("A2:E2").format = {
  fill: "#D9EAF7",
  font: { color: "#17365D", italic: true },
  horizontalAlignment: "left",
};
notes.getRange("A3:E3").values = [[
  "Número NFS-e",
  "Data de emissão",
  "Chave de acesso (opcional)",
  "Município (opcional)",
  "Observações",
]];
notes.getRange("A3:E3").format = {
  fill: "#2E75B6",
  font: { bold: true, color: "#FFFFFF" },
  horizontalAlignment: "center",
  verticalAlignment: "center",
  borders: { preset: "outside", style: "thin", color: "#9EADBA" },
};
notes.getRange("A4:E103").format = {
  fill: "#FFFFFF",
  borders: { preset: "inside", style: "thin", color: "#E2E8F0" },
};
notes.getRange("A4:A103").format.numberFormat = "@";
notes.getRange("B4:B103").format.numberFormat = "dd/mm/yyyy";
notes.getRange("C4:C103").format.numberFormat = "@";
notes.getRange("A1:A103").format.columnWidth = 20;
notes.getRange("B1:B103").format.columnWidth = 20;
notes.getRange("C1:C103").format.columnWidth = 48;
notes.getRange("D1:D103").format.columnWidth = 28;
notes.getRange("E1:E103").format.columnWidth = 36;
notes.freezePanes.freezeRows(3);

instructions.showGridLines = false;
instructions.getRange("A1:F1").merge();
instructions.getRange("A1").values = [["Como usar"]];
instructions.getRange("A1:F1").format = {
  fill: "#17365D",
  font: { bold: true, color: "#FFFFFF", size: 16 },
  horizontalAlignment: "center",
};
instructions.getRange("A3:F8").merge(true);
instructions.getRange("A3:A8").values = [
  ["1. Na aba Notas, informe um Número NFS-e por linha."],
  ["2. Informe a data de emissão como uma data real do Excel."],
  ["3. Mantenha números com zeros à esquerda como texto."],
  ["4. Salve o arquivo e importe-o na tela Downloads do programa."],
  ["5. Entre no Portal Nacional quando o navegador abrir."],
  ["6. Aguarde a fila terminar e confira a tela Histórico."],
];
instructions.getRange("A3:F8").format = {
  fill: "#F7FAFC",
  font: { color: "#243B53", size: 12 },
  wrapText: true,
  verticalAlignment: "center",
};
instructions.getRange("A1:F10").format.columnWidth = 18;
instructions.getRange("A3:F8").format.rowHeight = 28;

const notesPreview = await workbook.render({
  sheetName: "Notas",
  range: "A1:E16",
  scale: 1.5,
  format: "png",
});
await fs.writeFile(
  path.join(previewDir, "notas.png"),
  new Uint8Array(await notesPreview.arrayBuffer()),
);
const instructionsPreview = await workbook.render({
  sheetName: "Instruções",
  range: "A1:F9",
  scale: 1.5,
  format: "png",
});
await fs.writeFile(
  path.join(previewDir, "instrucoes.png"),
  new Uint8Array(await instructionsPreview.arrayBuffer()),
);

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(outputDir, "modelo_importacao_nfse.xlsx"));

notes.getRange("A4:D4").values = [["000123", new Date("2026-06-15T12:00:00Z"), "CHAVE123", "Salvador"]];
notes.getRange("B4").format.numberFormat = "dd/mm/yyyy";
const testOutput = await SpreadsheetFile.exportXlsx(workbook);
await testOutput.save(path.resolve(".tmp/test_import_nfse.xlsx"));

const check = await workbook.inspect({
  kind: "table",
  range: "Notas!A1:E8",
  include: "values,formulas",
  tableMaxRows: 8,
  tableMaxCols: 5,
});
console.log(check.ndjson);
const errors = await workbook.inspect({
  kind: "match",
  searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
  options: { useRegex: true, maxResults: 50 },
  summary: "formula errors",
});
console.log(errors.ndjson);
