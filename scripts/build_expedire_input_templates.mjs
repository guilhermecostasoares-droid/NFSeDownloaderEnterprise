import { execFileSync } from "node:child_process";
import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const resourceDir = path.join(rootDir, "app", "resources", "templates", "inputs");
const sharedTemplateDir = path.join(rootDir, "app", "resources", "templates");
const deliveryDir = path.join(rootDir, "outputs", "input_templates");
const pythonExe = process.env.PYTHON || "python";
const renderPreviews = process.env.EXPEDIRE_RENDER_INPUT_TEMPLATES === "1";

const headerFill = "#123026";
const sectionFill = "#1F8A4C";
const noteFill = "#F4F7F5";
const borderColor = "#D9E2EA";
const inputRows = 200;

const eventTipos =
  "Entrada, Movimentacao, Localizacao, Anomalia, Avaria, Reclassificacao, Separacao, MarcacaoFisica, Devolucao, Saida";

const inputTips = {
  "Eventos do Lote": `Timeline operacional do lote. Uma linha por evento (tipos: ${eventTipos}). SapRef vazio recebe o Lote na importacao.`,
  "Lotes Operacionais":
    "Estado atual do lote fisico. Chave = Lote. TemEntrada/MaterialEmTransito: Sim/Nao.",
  TransporteMotoristas:
    "Vinculo transporte x motorista. Obrigatorios: TransporteId, MotoristaId (CPF). TransporteMotoristaId e gerado se vazio.",
  TransporteVeiculos:
    "Vinculo transporte x veiculo. Obrigatorios: TransporteId, VeiculoId. Posicao: Cavalo/Carreta. TransporteVeiculoId e gerado se vazio.",
  "Transportes do Lote":
    "Vinculo M:N lote x transporte. Obrigatorios: LoteId, TransporteId. LoteTransporteId e gerado se vazio. TipoOperacao: Descarga/Carregamento.",
  Imagens:
    "Evidencias ja registradas. Obrigatorios: Imagem (caminho/diretorio do arquivo), Lote. DataResolucao preenchida desbloqueia o lote e resolve o evento.",
};

const auxiliaryTemplates = [
  {
    id: "download_nfse",
    label: "Download de NFS-e",
    tag: "Fiscal",
    fileName: "modelo_importacao_nfse.xlsx",
    outputSubdir: "shared",
    description:
      "Fila para consultar e baixar NFS-e no portal. Numero NFS-e e Data de emissao sao obrigatorios.",
    sheets: [
      {
        name: "Notas",
        table: "Download NFS-e",
        required: ["Numero NFS-e", "Data de emissao"],
        columns: [
          "Numero NFS-e",
          "Data de emissao",
          "Chave de acesso",
          "Municipio",
          "Nota cliente",
          "Data NF cliente",
        ],
        examples: [
          ["000123", new Date("2026-06-15T00:00:00"), "", "Salvador", "NFCLI001", new Date("2026-06-27T00:00:00")],
        ],
      },
    ],
  },
  {
    id: "emissao_nfse",
    label: "Emissao de NFS-e",
    tag: "Fiscal",
    fileName: "modelo_emissao_nfse.xlsx",
    outputSubdir: "shared",
    description:
      "Planilha usada pela tela de emissao. Linhas sem CNPJ Tomador sao ignoradas.",
    sheets: [
      {
        name: "Emissao",
        table: "Emissao NFS-e",
        required: ["NF", "CNPJ Tomador", "Servico", "Vlr Custo Corrigido", "Obs", "Servico Nacional"],
        columns: [
          "NF",
          "CNPJ Tomador",
          "Servico",
          "Vlr Custo Corrigido",
          "Transporte",
          "Obs",
          "Status",
          "Servico Nacional",
          "Related NFSeNephos",
          "Leitura NF-e",
        ],
        examples: [
          [
            "1924999",
            "17.469.701/0028-97",
            "16.02",
            227.92,
            "6102277589",
            "Descricao do servico",
            "Com TR",
            "160201",
            "",
            "31250517469701000981878571153863436260081664",
          ],
        ],
      },
    ],
  },
  {
    id: "tomadores",
    label: "Tomadores",
    tag: "Cadastros",
    fileName: "modelo_tomadores.xlsx",
    outputSubdir: "shared",
    description:
      "Cadastro fiscal de tomadores. Para Excel, a aba precisa se chamar Tomadores.",
    sheets: [
      {
        name: "Tomadores",
        table: "Tomadores",
        required: ["Codigo", "CNPJ", "Razao social"],
        columns: [
          "Codigo",
          "CNPJ",
          "Inscricao municipal",
          "Razao social",
          "Endereco",
          "Numero",
          "Complemento",
          "Bairro",
          "Municipio",
          "UF",
          "CEP",
          "Codigo do municipio do tomador",
        ],
        examples: [
          [
            "9840",
            "17469701006612",
            "94102",
            "ARCELORMITTAL BRASIL S/A",
            "AV GETULIO VARGAS",
            "100",
            "",
            "CENTRO INDUSTRIAL",
            "JOAO MONLEVADE",
            "MG",
            "35930900",
            "3136207",
          ],
        ],
      },
    ],
  },
  {
    id: "pagamentos_pendentes",
    label: "Pagamentos pendentes",
    tag: "Gestao",
    fileName: "modelo_gestao_pagamentos_pendentes.xlsx",
    outputSubdir: "shared",
    description:
      "Lista de NFS-e pendentes no financeiro. A importacao usa a coluna Numero Doc. ou equivalente.",
    sheets: [
      {
        name: "Pagamentos",
        table: "Gestao NFS-e",
        required: ["Numero Doc."],
        columns: ["Numero Doc.", "Fornecedor", "Valor", "Vencimento"],
        examples: [["7601", "Transportadora A", 894.24, new Date("2026-07-31T00:00:00")]],
      },
    ],
  },
  {
    id: "upload_sap",
    label: "Upload SAP",
    tag: "Gestao",
    fileName: "modelo_gestao_upload_sap.xlsx",
    outputSubdir: "shared",
    description:
      "Exportacao SAP para atualizar numero de NFS-e, status de upload e dados de emissao.",
    sheets: [
      {
        name: "SAP",
        table: "Gestao NFS-e",
        required: ["NFe"],
        columns: ["NFe", "Transporte", "NFSe", "Emissao NFe", "Recebedor", "Vlr Custo"],
        examples: [["2051949", "6102555395", "38839", new Date("2026-05-21T00:00:00"), "9840", 894.24]],
      },
    ],
  },
  {
    id: "entradas",
    label: "Entradas",
    tag: "Gestao",
    fileName: "modelo_gestao_entradas.xlsx",
    outputSubdir: "shared",
    description:
      "Entradas de NF cliente vinculadas a descargas. Registros com Faturamento AG preenchido sao excluidos do fluxo.",
    sheets: [
      {
        name: "Entradas",
        table: "Gestao NFS-e",
        required: ["Transporte de Entrada", "NF"],
        columns: ["Transporte de Entrada", "NF", "Faturamentos AG"],
        examples: [["abc123", "1002", ""]],
      },
    ],
  },
  {
    id: "descargas",
    label: "Descargas",
    tag: "Gestao",
    fileName: "modelo_gestao_descargas.xlsx",
    outputSubdir: "shared",
    description:
      "Descargas usadas para filtrar transportador, periodo e mapear o transporte de entrada.",
    sheets: [
      {
        name: "Descargas",
        table: "Gestao NFS-e",
        required: ["_Id", "Transportadora", "Data da descarga"],
        columns: ["_Id", "Transportadora", "Data da descarga", "Transporte"],
        examples: [["abc123", "25284506000443", new Date("2025-01-14T00:00:00"), "9001"]],
      },
    ],
  },
  {
    id: "sap_lotes_registros",
    label: "SAP Registros para lotes",
    tag: "Terminal",
    fileName: "modelo_sap_lotes_registros.xlsx",
    outputSubdir: "shared",
    description:
      "Exportacao SAPUI5 Registros para alimentar lotes operacionais. Lote e Transporte sao obrigatorios.",
    sheets: [
      {
        name: "Exportacao SAPUI5",
        table: "Lotes Operacionais",
        required: ["Lote", "Transporte"],
        columns: [
          "Numero NF",
          "Data NF",
          "Documento",
          "Remessa",
          "Unidade de Origem",
          "Terminal Origem",
          "Transporte",
          "Placa Veiculo",
          "Tipo NF",
          "Bloqueado",
          "Motivo Bloqueio",
          "Material",
          "Status Nf",
          "Desc.Material",
          "Lote",
          "Quantidade",
          "UM",
          "Cliente",
          "Nome Cliente",
          "Cidade do Cliente",
          "Data Recebimento",
          "Data Expedicao",
          "Zret",
        ],
        examples: [
          [
            "002054297",
            new Date("2026-06-01T00:00:00"),
            "0116019508",
            "0861070990",
            "9840",
            "",
            "6102561865",
            "GKU-1977",
            "AG",
            0,
            "",
            "000000000000155676",
            "RECEBIDA",
            "FM 12,70",
            "O705414034",
            2182,
            "KG",
            "0001071465",
            "TRANSPORTES SAO GERALDO LTDA",
            "JOAO MONLEVADE",
            "",
            "",
            "",
          ],
        ],
      },
    ],
  },
];

function loadInputSpecs() {
  const code = String.raw`
import json
from app.services.expedire_input_service import INPUT_SPECS

print(json.dumps([
    {
        "id": spec.template_id,
        "label": spec.label,
        "tag": spec.tag,
        "fileName": spec.file_name,
        "description": spec.description,
        "outputSubdir": "inputs",
        "sheets": [
            {
                "name": sheet.sheet_name,
                "table": sheet.target_table,
                "required": list(sheet.required),
                "columns": list(sheet.columns),
            }
            for sheet in spec.sheets
        ],
    }
    for spec in INPUT_SPECS
], ensure_ascii=False))
`;
  const stdout = execFileSync(pythonExe, ["-c", code], {
    cwd: rootDir,
    encoding: "utf8",
    env: { ...process.env, PYTHONIOENCODING: "utf-8" },
  });
  return JSON.parse(stdout);
}

function columnLetter(index) {
  let value = index + 1;
  let letters = "";
  while (value > 0) {
    const remainder = (value - 1) % 26;
    letters = String.fromCharCode(65 + remainder) + letters;
    value = Math.floor((value - 1) / 26);
  }
  return letters;
}

function formatRange(sheet, rangeAddress, config) {
  sheet.getRange(rangeAddress).format = config;
}

function addReadme(workbook, template) {
  const sheet = workbook.worksheets.add("Leia-me");
  sheet.showGridLines = false;
  sheet.getRange("A1:F1").merge();
  sheet.getRange("A1").values = [[`Expedire - ${template.label}`]];
  formatRange(sheet, "A1", {
    fill: headerFill,
    font: { bold: true, color: "#FFFFFF", size: 16 },
  });
  sheet.getRange("A3:F3").merge();
  sheet.getRange("A3").values = [[template.description]];
  sheet.getRange("A3").format = { fill: noteFill, wrapText: true };
  sheet.getRange("A5:D5").values = [["Aba", "Tabela destino", "Colunas obrigatorias", "Orientacao"]];
  formatRange(sheet, "A5:D5", {
    fill: sectionFill,
    font: { bold: true, color: "#FFFFFF" },
  });
  const rows = template.sheets.map((spec) => [
    spec.name,
    spec.table,
    spec.required.join(", "),
    inputTips[spec.name] || "Preencha a partir da linha 2. Nao altere os cabecalhos.",
  ]);
  sheet.getRangeByIndexes(5, 0, rows.length, 4).values = rows;
  sheet.getRangeByIndexes(5, 0, rows.length, 4).format = {
    borders: { preset: "all", style: "thin", color: borderColor },
    wrapText: true,
  };
  sheet.getRange("A:A").format.columnWidth = 28;
  sheet.getRange("B:B").format.columnWidth = 28;
  sheet.getRange("C:C").format.columnWidth = 48;
  sheet.getRange("D:D").format.columnWidth = 78;
  sheet.freezePanes.freezeRows(5);
}

function dataValidationForColumn(column) {
  const normalized = String(column || "").toLowerCase();
  if (normalized === "status") {
    return { rule: { type: "list", values: ["Ativo", "Inativo", "Aberto", "Atual", "Registrado", "Resolvida"] } };
  }
  if (normalized === "tipooperacao") {
    return { rule: { type: "list", values: ["Descarga", "Carregamento"] } };
  }
  if (normalized === "posicao") {
    return { rule: { type: "list", values: ["Cavalo", "Carreta", "Carreta1", "Carreta2"] } };
  }
  if (normalized === "disponivel" || normalized === "bloqueada" || normalized === "ativo") {
    return { rule: { type: "list", values: ["Sim", "Nao"] } };
  }
  if (normalized === "tementrada" || normalized === "materialemtransito") {
    return { rule: { type: "list", values: ["Sim", "Nao"] } };
  }
  return null;
}

function addDataSheet(workbook, spec) {
  const sheet = workbook.worksheets.add(spec.name);
  sheet.showGridLines = false;
  const lastColumn = columnLetter(spec.columns.length - 1);
  const headerRange = sheet.getRange(`A1:${lastColumn}1`);
  headerRange.values = [spec.columns];
  headerRange.format = {
    fill: headerFill,
    font: { bold: true, color: "#FFFFFF" },
    wrapText: true,
  };
  const exampleRows = spec.examples || [];
  if (exampleRows.length) {
    sheet.getRangeByIndexes(1, 0, exampleRows.length, spec.columns.length).values = exampleRows;
  }
  sheet.getRange(`A1:${lastColumn}${inputRows + 1}`).format.borders = {
    preset: "all",
    style: "thin",
    color: "#E4EAF0",
  };
  sheet.getRange(`A:${lastColumn}`).format.columnWidth = Math.min(Math.max(18, 250 / Math.max(spec.columns.length, 1)), 24);
  for (let index = 0; index < spec.columns.length; index += 1) {
    const column = spec.columns[index];
    const letter = columnLetter(index);
    const normalized = String(column || "").toLowerCase();
    if (normalized.includes("data") || normalized.includes("vencimento")) {
      sheet.getRange(`${letter}2:${letter}${inputRows + 1}`).format.numberFormat = "yyyy-mm-dd";
    }
    if (
      normalized.includes("valor") ||
      normalized.includes("vlr") ||
      normalized.includes("custo")
    ) {
      sheet.getRange(`${letter}2:${letter}${inputRows + 1}`).format.numberFormat = "#,##0.00";
    }
    if (
      normalized.includes("peso") ||
      normalized.includes("quantidade") ||
      normalized.includes("tara") ||
      normalized.includes("pbt")
    ) {
      sheet.getRange(`${letter}2:${letter}${inputRows + 1}`).format.numberFormat = "#,##0.000";
    }
    const validation = dataValidationForColumn(column);
    if (validation) {
      sheet.getRange(`${letter}2:${letter}${inputRows + 1}`).dataValidation = validation;
    }
  }
  sheet.freezePanes.freezeRows(1);
}

async function buildTemplate(template) {
  const workbook = Workbook.create();
  addReadme(workbook, template);
  for (const spec of template.sheets) {
    addDataSheet(workbook, spec);
  }
  const scan = await workbook.inspect({
    kind: "match",
    searchTerm: "#REF!|#DIV/0!|#VALUE!|#NAME\\?|#N/A",
    options: { useRegex: true, maxResults: 20 },
    maxChars: 2000,
  });
  if (scan.ndjson && scan.ndjson.includes("#")) {
    throw new Error(`Formula error found in ${template.fileName}: ${scan.ndjson}`);
  }
  if (renderPreviews) {
    const preview = await workbook.render({
      sheetName: "Leia-me",
      autoCrop: "all",
      scale: 1,
      format: "png",
    });
    await fs.writeFile(
      path.join(deliveryDir, `${template.id}_preview.png`),
      new Uint8Array(await preview.arrayBuffer()),
    );
  }
  const output = await SpreadsheetFile.exportXlsx(workbook);
  const resourcePath =
    template.outputSubdir === "inputs"
      ? path.join(resourceDir, template.fileName)
      : path.join(sharedTemplateDir, template.fileName);
  await output.save(resourcePath);
  await output.save(path.join(deliveryDir, template.fileName));
  return resourcePath;
}

await fs.mkdir(resourceDir, { recursive: true });
await fs.mkdir(sharedTemplateDir, { recursive: true });
await fs.mkdir(deliveryDir, { recursive: true });

const templates = [...loadInputSpecs(), ...auxiliaryTemplates];
for (const template of templates) {
  const outputPath = await buildTemplate(template);
  console.log(`generated ${path.relative(rootDir, outputPath)}`);
}

process.exit(0);
