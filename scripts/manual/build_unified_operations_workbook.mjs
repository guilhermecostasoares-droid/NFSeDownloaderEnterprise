import fs from "node:fs/promises";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const payloadPath = "outputs/unified_operations_payload.json";
const outputPath = "outputs/expedire_bases_operacionais_unificadas.xlsx";
const payload = JSON.parse(await fs.readFile(payloadPath, "utf8"));
const workbook = Workbook.create();

const widths = {
  Transportes: [18, 16, 18, 18, 18, 18, 16, 18, 18, 16, 24, 20],
  Coletas: [18, 16, 18, 28, 14, 20, 20, 22, 22, 20, 16],
  Veiculos: [18, 16, 16, 18, 22, 18, 18, 14, 14, 14, 14, 14],
  "Notas Fiscais Transporte": [18, 18, 46, 14, 10, 10, 28, 20, 20, 28],
};

for (const [sheetName, rows] of Object.entries(payload)) {
  const sheet = workbook.worksheets.add(sheetName);
  const headers = rows.length ? Object.keys(rows[0]) : [];
  if (!headers.length) continue;
  const matrix = [headers, ...rows.map((row) => headers.map((header) => row[header] ?? ""))];
  const range = sheet.getRangeByIndexes(0, 0, matrix.length, headers.length);
  range.values = matrix;
  sheet.freezePanes.freezeRows(1);
  sheet.showGridLines = true;
  const header = sheet.getRangeByIndexes(0, 0, 1, headers.length);
  header.format = {
    fill: "#E5E7EB",
    font: { bold: true, color: "#111827" },
    wrapText: true,
    rowHeight: 30,
    borders: { preset: "outside", style: "thin", color: "#CBD5E1" },
  };
  const table = sheet.tables.add(range, true, `${sheetName.replace(/[^A-Za-z0-9]/g, "")}Table`);
  table.showFilterButton = true;
  table.showBandedRows = false;
  const preferred = widths[sheetName] || [];
  for (let index = 0; index < headers.length; index += 1) {
    const column = sheet.getRangeByIndexes(0, index, matrix.length, 1);
    column.format.columnWidth = preferred[index] || (headers[index].includes("XML") ? 40 : 18);
  }
}

const summary = workbook.worksheets.add("Leia-me");
summary.getRange("A1:B7").values = [
  ["Expedire - Bases Operacionais Unificadas", ""],
  ["Tabela", "Finalidade"],
  ["Transportes", "Agenda unica de descarga e carregamento"],
  ["Coletas", "Eventos de entrada, saida e movimentacao de lotes"],
  ["Veiculos", "Cadastro unico de cavalos e carretas, incluindo DUT e proprietario"],
  ["Notas Fiscais Transporte", "Notas vinculadas ao transporte e XML integral"],
  ["Migracao", "OrigemLegado e IdLegado devem ser preservados ate a homologacao"],
];
summary.getRange("A1:B1").merge();
summary.getRange("A1:B1").format = { font: { bold: true, fontSize: 15 }, fill: "#E5E7EB" };
summary.getRange("A2:B2").format = { font: { bold: true }, fill: "#F3F4F6" };
summary.getRange("A1:B7").format.wrapText = true;
summary.getRange("A1:A7").format.columnWidth = 28;
summary.getRange("B1:B7").format.columnWidth = 72;
summary.freezePanes.freezeRows(2);

await fs.mkdir("outputs", { recursive: true });
const exported = await SpreadsheetFile.exportXlsx(workbook);
await exported.save(outputPath);

const inspection = await workbook.inspect({
  kind: "sheet,table",
  maxChars: 3000,
  tableMaxRows: 3,
  tableMaxCols: 8,
});
console.log(inspection.ndjson);

const preview = await workbook.render({
  sheetName: "Leia-me",
  range: "A1:B7",
  scale: 1.5,
  format: "png",
});
await fs.writeFile("outputs/expedire_bases_operacionais_unificadas_preview.png", new Uint8Array(await preview.arrayBuffer()));
console.log(outputPath);
