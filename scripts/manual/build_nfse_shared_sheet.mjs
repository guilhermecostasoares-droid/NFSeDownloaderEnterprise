import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = path.resolve("outputs/nfse_shared_sheets");
await fs.mkdir(outputDir, { recursive: true });

const headers = [
  "SyncKey",
  "CustomerInvoice",
  "TransportCode",
  "CustomerDocument",
  "CustomerName",
  "MunicipalService",
  "NationalService",
  "ServiceValue",
  "Description",
  "NfseNumber",
  "NfseAccessKey",
  "VerificationCode",
  "IssueDate",
  "CustomerInvoiceIssueDate",
  "Competence",
  "ProviderDocument",
  "ProviderName",
  "IssueStatus",
  "IssueDetails",
  "NetValue",
  "IssValue",
  "Center",
  "VehiclePlate",
  "Model",
  "ManagementGroup",
  "ManagementTag",
  "SourceKind",
  "SourceFile",
  "SourceRow",
  "XmlPath",
  "PdfPath",
  "UploadStatus",
  "PaymentStatus",
  "CreatedAt",
  "UpdatedAt",
  "LastSyncAt",
];

const workbook = Workbook.create();
workbook.comments.setSelf({ displayName: "Codex" });

function addTableSheet(name, sheetHeaders, rows = [], tableName = `${name.replace(/[^A-Za-z0-9]/g, "")}Table`) {
  const sheet = workbook.worksheets.add(name);
  sheet.showGridLines = false;
  const data = [sheetHeaders, ...rows];
  while (data.length < 2) data.push(Array(sheetHeaders.length).fill(""));
  const range = sheet.getRangeByIndexes(0, 0, data.length, sheetHeaders.length);
  range.values = data;
  sheet.freezePanes.freezeRows(1);
  sheet.getRangeByIndexes(0, 0, 1, sheetHeaders.length).format = {
    fill: "#1F4E79",
    font: { bold: true, color: "#FFFFFF" },
    wrapText: true,
  };
  sheet.getRangeByIndexes(0, 0, data.length, sheetHeaders.length).format.borders = {
    preset: "all",
    style: "thin",
    color: "#D9E2F3",
  };
  sheet.getRangeByIndexes(0, 0, data.length, sheetHeaders.length).format.autofitColumns();
  sheet.getRangeByIndexes(0, 0, data.length, sheetHeaders.length).format.autofitRows();
  sheet.tables.add(sheet.getRangeByIndexes(0, 0, 2000, sheetHeaders.length), true, tableName);
  return sheet;
}

const nfse = addTableSheet("NFS-e", headers, [], "NfseCompartilhadaTable");
nfse.getRange("H2:H2000").format.numberFormat = "#,##0.00";
nfse.getRange("T2:U2000").format.numberFormat = "#,##0.00";
nfse.getRange("M2:N2000").format.numberFormat = "yyyy-mm-dd";
nfse.getRange("AH2:AJ2000").format.numberFormat = "yyyy-mm-dd hh:mm:ss";
nfse.getRange("R2:R2000").dataValidation = {
  rule: { type: "list", values: ["Pendente", "Emissão Pendente", "Emitida", "Sem custo SAP", "Erro"] },
};
nfse.getRange("AG2:AG2000").dataValidation = {
  rule: { type: "list", values: ["", "Pendente", "Pago"] },
};

addTableSheet(
  "Sync_Log",
  ["DataHora", "Usuario", "Origem", "Acao", "SyncKey", "Status", "Mensagem"],
  [],
  "NfseSyncLogTable",
);

addTableSheet(
  "Listas",
  ["Categoria", "Valor"],
  [
    ["IssueStatus", "Pendente"],
    ["IssueStatus", "Emissão Pendente"],
    ["IssueStatus", "Emitida"],
    ["IssueStatus", "Sem custo SAP"],
    ["IssueStatus", "Erro"],
    ["PaymentStatus", "Pendente"],
    ["PaymentStatus", "Pago"],
    ["UploadStatus", "Pendente"],
    ["UploadStatus", "Concluido"],
  ],
  "NfseListasTable",
);

const inspect = await workbook.inspect({
  kind: "sheet,table",
  tableMaxRows: 3,
  tableMaxCols: 8,
  maxChars: 5000,
});
console.log(inspect.ndjson);

const preview = await workbook.render({
  sheetName: "NFS-e",
  range: "A1:J5",
  scale: 1,
  format: "png",
});
await fs.writeFile(path.join(outputDir, "preview_nfse.png"), new Uint8Array(await preview.arrayBuffer()));

const outputPath = path.join(outputDir, "base_compartilhada_nfse_expedire.xlsx");
const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(outputPath);
