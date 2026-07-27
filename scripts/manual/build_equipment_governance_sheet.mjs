import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = path.resolve("outputs/governanca_equipamentos");
await fs.mkdir(outputDir, { recursive: true });

const workbook = Workbook.create();
workbook.comments.setSelf({ displayName: "Codex" });

const sheets = [
  {
    name: "Equipamentos",
    headers: [
      "EquipamentoId",
      "Tipo",
      "Codigo",
      "Descricao",
      "Fabricante",
      "Modelo",
      "Serie",
      "Ano",
      "CapacidadeKg",
      "CentroCusto",
      "LocalizacaoAtual",
      "Responsavel",
      "Status",
      "Criticidade",
      "HorimetroAtual",
      "DataCadastro",
      "UltimaInspecao",
      "ProximaPreventiva",
      "Observacoes",
    ],
    rows: [
      [
        "EQP-EMP-001",
        "Empilhadeira",
        "EMP-001",
        "Empilhadeira principal patio",
        "",
        "",
        "",
        "",
        "",
        "Terminal",
        "Patio",
        "",
        "Ativo",
        "Alta",
        "",
        new Date(),
        "",
        "",
        "Registro inicial criado para governanca Expedire.",
      ],
    ],
  },
  {
    name: "Manutencoes",
    headers: [
      "ManutencaoId",
      "EquipamentoId",
      "TipoManutencao",
      "DataAbertura",
      "DataConclusao",
      "Horimetro",
      "Fornecedor",
      "Responsavel",
      "Status",
      "Custo",
      "DescricaoServico",
      "ProximaAcao",
    ],
    rows: [],
  },
  {
    name: "Inspecoes",
    headers: [
      "InspecaoId",
      "EquipamentoId",
      "DataInspecao",
      "Operador",
      "Horimetro",
      "ChecklistOk",
      "Status",
      "NaoConformidades",
      "AcaoRecomendada",
      "PrazoAcao",
    ],
    rows: [],
  },
  {
    name: "Operadores",
    headers: [
      "OperadorId",
      "Nome",
      "CPF",
      "CNH",
      "Certificacao",
      "ValidadeCertificacao",
      "Status",
      "Observacoes",
    ],
    rows: [],
  },
  {
    name: "Documentos",
    headers: [
      "DocumentoId",
      "EquipamentoId",
      "TipoDocumento",
      "Descricao",
      "Arquivo",
      "DataEmissao",
      "DataValidade",
      "Status",
    ],
    rows: [],
  },
  {
    name: "Movimentacoes",
    headers: [
      "MovimentacaoId",
      "EquipamentoId",
      "DataHora",
      "Origem",
      "Destino",
      "Operador",
      "Motivo",
      "Status",
      "Observacoes",
    ],
    rows: [],
  },
  {
    name: "Listas",
    headers: ["Categoria", "Valor"],
    rows: [
      ["TipoEquipamento", "Empilhadeira"],
      ["TipoEquipamento", "Ponte Rolante"],
      ["TipoEquipamento", "Paleteira"],
      ["TipoEquipamento", "Carregador"],
      ["StatusEquipamento", "Ativo"],
      ["StatusEquipamento", "Inativo"],
      ["StatusEquipamento", "Em manutencao"],
      ["StatusEquipamento", "Interditado"],
      ["Criticidade", "Baixa"],
      ["Criticidade", "Media"],
      ["Criticidade", "Alta"],
      ["TipoManutencao", "Preventiva"],
      ["TipoManutencao", "Corretiva"],
      ["TipoManutencao", "Inspecao"],
      ["StatusEvento", "Aberto"],
      ["StatusEvento", "Em andamento"],
      ["StatusEvento", "Concluido"],
      ["StatusEvento", "Cancelado"],
    ],
  },
];

for (const spec of sheets) {
  const sheet = workbook.worksheets.add(spec.name);
  const data = [spec.headers, ...spec.rows];
  const range = sheet.getRangeByIndexes(0, 0, Math.max(data.length, 2), spec.headers.length);
  const padded = data.map((row) => {
    const copy = [...row];
    while (copy.length < spec.headers.length) copy.push("");
    return copy;
  });
  while (padded.length < 2) padded.push(Array(spec.headers.length).fill(""));
  range.values = padded;
  sheet.freezePanes.freezeRows(1);
  sheet.getRangeByIndexes(0, 0, 1, spec.headers.length).format = {
    fill: "#E5E7EB",
    font: { bold: true, color: "#111827" },
    wrapText: true,
  };
  sheet.getRangeByIndexes(0, 0, padded.length, spec.headers.length).format.borders = {
    preset: "all",
    style: "thin",
    color: "#D1D5DB",
  };
  sheet.getRangeByIndexes(0, 0, padded.length, spec.headers.length).format.autofitColumns();
  sheet.getRangeByIndexes(0, 0, padded.length, spec.headers.length).format.autofitRows();
  const tableRange = sheet.getRangeByIndexes(0, 0, Math.max(padded.length, 50), spec.headers.length);
  sheet.tables.add(tableRange, true, `${spec.name.replace(/[^A-Za-z0-9]/g, "")}Table`);
}

const equipamentos = workbook.worksheets.getItem("Equipamentos");
equipamentos.getRange("B2:B500").dataValidation = { rule: { type: "list", values: ["Empilhadeira", "Ponte Rolante", "Paleteira", "Carregador"] } };
equipamentos.getRange("M2:M500").dataValidation = { rule: { type: "list", values: ["Ativo", "Inativo", "Em manutencao", "Interditado"] } };
equipamentos.getRange("N2:N500").dataValidation = { rule: { type: "list", values: ["Baixa", "Media", "Alta"] } };
equipamentos.getRange("H2:H500").format.numberFormat = "0";
equipamentos.getRange("I2:I500").format.numberFormat = "#,##0";
equipamentos.getRange("O2:O500").format.numberFormat = "#,##0";
equipamentos.getRange("P2:R500").format.numberFormat = "yyyy-mm-dd";

const manutencoes = workbook.worksheets.getItem("Manutencoes");
manutencoes.getRange("C2:C500").dataValidation = { rule: { type: "list", values: ["Preventiva", "Corretiva", "Inspecao"] } };
manutencoes.getRange("D2:E500").format.numberFormat = "yyyy-mm-dd";
manutencoes.getRange("F2:F500").format.numberFormat = "#,##0";
manutencoes.getRange("I2:I500").dataValidation = { rule: { type: "list", values: ["Aberto", "Em andamento", "Concluido", "Cancelado"] } };
manutencoes.getRange("J2:J500").format.numberFormat = '"R$" #,##0.00';

const inspecoes = workbook.worksheets.getItem("Inspecoes");
inspecoes.getRange("C2:C500").format.numberFormat = "yyyy-mm-dd";
inspecoes.getRange("E2:E500").format.numberFormat = "#,##0";
inspecoes.getRange("F2:F500").dataValidation = { rule: { type: "list", values: ["Sim", "Nao"] } };
inspecoes.getRange("G2:G500").dataValidation = { rule: { type: "list", values: ["Aprovada", "Com restricao", "Reprovada"] } };
inspecoes.getRange("J2:J500").format.numberFormat = "yyyy-mm-dd";

const outputPath = path.join(outputDir, "governanca_equipamentos_expedire.xlsx");
const preview = await workbook.render({ sheetName: "Equipamentos", autoCrop: "all", scale: 1, format: "png" });
await fs.writeFile(path.join(outputDir, "preview_equipamentos.png"), new Uint8Array(await preview.arrayBuffer()));

const inspect = await workbook.inspect({
  kind: "sheet,table",
  tableMaxRows: 3,
  tableMaxCols: 8,
  maxChars: 5000,
});
console.log(inspect.ndjson);

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(outputPath);
console.log(outputPath);
