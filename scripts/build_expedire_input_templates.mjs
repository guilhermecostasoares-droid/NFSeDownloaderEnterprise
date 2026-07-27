import fs from "node:fs/promises";
import path from "node:path";
import { fileURLToPath } from "node:url";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const __dirname = path.dirname(fileURLToPath(import.meta.url));
const rootDir = path.resolve(__dirname, "..");
const resourceDir = path.join(rootDir, "app", "resources", "templates", "inputs");
const deliveryDir = path.join(rootDir, "outputs", "input_templates");

const templates = [
  {
    id: "cadastros_base",
    label: "Cadastros base",
    tag: "Cadastros",
    fileName: "expedire_input_cadastros_base.xlsx",
    description: "Clientes, transportadores e localizacoes usadas pelas operacoes.",
    sheets: [
      {
        name: "Clientes",
        table: "Clientes",
        required: ["CNPJ", "CLIENTE"],
        columns: ["CNPJ", "CLIENTE", "Cidade", "UF", "Endereco", "CEP", "Status", "Tipo"],
      },
      {
        name: "Transportadores",
        table: "Transportadores",
        required: ["CNPJ26", "Nome"],
        columns: ["CNPJ26", "Nome", "Email", "Mun", "UF", "IE", "Status", "Tipo"],
      },
      {
        name: "Localizacoes",
        table: "Localização",
        required: ["Chave", "Localização"],
        columns: ["Chave", "Localização", "Endereco", "Area", "Status", "Observacoes"],
      },
    ],
  },
  {
    id: "produtos",
    label: "Produtos",
    tag: "Cadastros",
    fileName: "expedire_input_produtos.xlsx",
    description:
      "Cadastro de materiais/produtos usado para preencher descricao em Prioridades Materiais.",
    sheets: [
      {
        name: "Produtos",
        table: "Produtos",
        required: ["Material", "Descrição"],
        columns: ["Material", "Descrição", "Cliente", "Aço", "Bitola", "GV", "NQ"],
      },
    ],
  },
  {
    id: "frota_condutores",
    label: "Frota e condutores",
    tag: "Cadastros",
    fileName: "expedire_input_frota_condutores.xlsx",
    description: "Motoristas, veiculos, cavalos/carretas consolidados e documentos basicos.",
    sheets: [
      {
        name: "Motoristas",
        table: "Motoristas",
        required: ["CPF", "Nome"],
        columns: [
          "CPF",
          "Nome",
          "CNH",
          "Empresa",
          "Situacao Motorista",
          "Vencimento CNH",
          "Vencimento credencial",
          "Status",
        ],
      },
      {
        name: "Veiculos",
        table: "Veiculos",
        required: ["VeiculoId", "Placa"],
        columns: [
          "VeiculoId",
          "TipoVeiculo",
          "Placa",
          "Renavam",
          "Chassi",
          "Marca",
          "Modelo",
          "TaraKg",
          "PBTKg",
          "TransportadoraId",
          "Status",
          "Observacoes",
        ],
      },
    ],
  },
  {
    id: "operacao_transportes",
    label: "Operacao de transportes",
    tag: "Operacao",
    fileName: "expedire_input_operacao_transportes.xlsx",
    description:
      "Agenda inicial de transportes, janelas e vinculos de motoristas/veiculos.",
    sheets: [
      {
        name: "Transportes",
        table: "Transportes",
        required: ["TransporteId", "TipoOperacao"],
        columns: [
          "TransporteId",
          "TipoOperacao",
          "NumeroTransporte",
          "Status",
          "Transportadora",
          "Destino",
          "PesoPrevisto",
          "Volumes",
          "Cor Etiqueta Marcação",
          "DataPrevista",
          "DataAgendamento",
          "HoraChegada",
          "InicioOperacao",
          "FimOperacao",
          "Liberacao",
          "OperadorId",
          "ConferenteId",
          "ResponsavelId",
          "Observacoes",
        ],
      },
      {
        name: "Janelas",
        table: "Janelas",
        required: ["JanelaId", "TipoOperacao", "DataHora"],
        columns: [
          "JanelaId",
          "TipoOperacao",
          "DataHora",
          "FimPrevisto",
          "Dia",
          "Hora",
          "Status",
          "Disponivel",
          "Bloqueada",
          "MotivoBloqueio",
          "TipoVeiculo",
          "Observacoes",
        ],
      },
      {
        name: "TransporteMotoristas",
        table: "TransporteMotoristas",
        required: ["TransporteId", "MotoristaId"],
        columns: [
          "TransporteMotoristaId",
          "TransporteId",
          "MotoristaId",
          "NomeMotorista",
          "DocumentoMotorista",
          "CNHMotorista",
          "TipoVinculo",
          "InicioVigencia",
          "FimVigencia",
          "Status",
          "ResponsavelId",
          "MotivoAlteracao",
          "Observacoes",
        ],
      },
      {
        name: "TransporteVeiculos",
        table: "TransporteVeiculos",
        required: ["TransporteId", "VeiculoId"],
        columns: [
          "TransporteVeiculoId",
          "TransporteId",
          "VeiculoId",
          "Placa",
          "TipoVeiculo",
          "Posicao",
          "InicioVigencia",
          "FimVigencia",
          "Status",
          "ResponsavelId",
          "MotivoAlteracao",
          "Observacoes",
        ],
      },
    ],
  },
  {
    id: "fiscal_lotes",
    label: "Fiscal e lotes",
    tag: "Operacao",
    fileName: "expedire_input_fiscal_lotes.xlsx",
    description:
      "Notas fiscais, lotes operacionais, vinculos M:N (NF e transportes) e eventos do lote.",
    sheets: [
      {
        name: "Notas Fiscais",
        table: "Notas Fiscais",
        required: ["NotaFiscalId", "NF"],
        columns: [
          "NotaFiscalId",
          "NF",
          "Serie",
          "ChaveAcesso",
          "TipoNota",
          "NaturezaOperacao",
          "Origem",
          "DataEmissao",
          "DataRecepcao",
          "EmitenteCNPJ",
          "EmitenteNome",
          "Cliente",
          "NomeCliente",
          "TransporteId",
          "XMLStatus",
          "StatusFiscal",
          "StatusOperacional",
        ],
      },
      {
        name: "Lotes Operacionais",
        table: "Lotes Operacionais",
        required: ["Lote"],
        columns: [
          "Lote",
          "LoteId",
          "LoteOriginal",
          "Material",
          "MaterialOriginal",
          "DescricaoMaterial",
          "Cliente",
          "NomeCliente",
          "NotaFiscalAtualId",
          "NFAtual",
          "TipoEstoque",
          "StatusFiscal",
          "StatusOperacional",
          "StatusBloqueio",
          "MotivoBloqueio",
          "LocalizacaoAtual",
          "PesoAtual",
          "PesoRecebido",
          "PesoExpedido",
          "Transportes",
          "NumeroTransporteSap",
          "TemEntrada",
          "MaterialEmTransito",
          "DataNFAtual",
          "DataRecebimento",
          "DataExpedicao",
          "SapRefAtual",
          "Origem",
        ],
      },
      {
        name: "Notas Fiscais do Lote",
        table: "Notas Fiscais do Lote",
        required: ["LoteId", "NotaFiscalId"],
        columns: ["LoteNotaFiscalId", "NotaFiscalId", "LoteId"],
      },
      {
        name: "Transportes do Lote",
        table: "Transportes do Lote",
        required: ["LoteId", "TransporteId"],
        columns: [
          "LoteTransporteId",
          "LoteId",
          "TransporteId",
          "TipoOperacao",
          "TipoVinculo",
          "DataVinculo",
          "Origem",
        ],
      },
      {
        name: "Eventos do Lote",
        table: "Eventos do Lote",
        required: ["EventoId", "Lote", "Tipo Evento", "Data Evento"],
        columns: [
          "EventoId",
          "Lote",
          "SapRef",
          "Tipo Evento",
          "Data Evento",
          "Status",
          "Origem",
          "Transporte",
          "Localizacao",
          "Peso",
          "Cor Etiqueta Marcação",
          "Imagem",
          "Observacao",
        ],
      },
    ],
  },
  {
    id: "governanca_operadores",
    label: "Governanca e operadores",
    tag: "Governanca",
    fileName: "expedire_input_governanca_operadores.xlsx",
    description: "Operadores, equipamentos e controles essenciais de governanca.",
    sheets: [
      {
        name: "Users",
        table: "Users",
        required: ["CPF", "Nome"],
        columns: ["CPF", "Nome", "Email", "Usuario", "Funcao", "Filial", "Celular", "Status"],
      },
      {
        name: "Operadores Ativos",
        table: "Operadores Ativos",
        required: ["OperadorId", "Nome"],
        columns: ["OperadorId", "Nome", "CPF", "Email", "Celular", "Funcao", "VencimentoCNH", "Ativo"],
      },
      {
        name: "Equipamentos",
        table: "Equipamentos",
        required: ["EquipamentoId", "Descricao"],
        columns: [
          "EquipamentoId",
          "Tipo",
          "Descricao",
          "Fabricante",
          "Modelo",
          "Serie",
          "Status",
          "Responsavel",
          "Observacoes",
        ],
      },
    ],
  },
];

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

function addReadme(workbook, template) {
  const sheet = workbook.worksheets.add("Leia-me");
  sheet.showGridLines = false;
  sheet.getRange("A1:F1").merge();
  sheet.getRange("A1").values = [[`Expedire - ${template.label}`]];
  sheet.getRange("A1").format = {
    fill: "#123026",
    font: { bold: true, color: "#FFFFFF", size: 16 },
  };
  sheet.getRange("A3:F3").merge();
  sheet.getRange("A3").values = [[template.description]];
  sheet.getRange("A5:D5").values = [["Aba", "Tabela destino", "Colunas obrigatorias", "Orientacao"]];
  sheet.getRange("A5:D5").format = {
    fill: "#1F8A4C",
    font: { bold: true, color: "#FFFFFF" },
  };
  const rows = template.sheets.map((spec) => [
    spec.name,
    spec.table,
    spec.required.join(", "),
    "Preencha a partir da linha 2. Nao altere os cabecalhos.",
  ]);
  sheet.getRangeByIndexes(5, 0, rows.length, 4).values = rows;
  sheet.getRangeByIndexes(5, 0, rows.length, 4).format.borders = {
    preset: "all",
    style: "thin",
    color: "#D9E2EA",
  };
  sheet.getRange("A:D").format.autofitColumns();
}

function addDataSheet(workbook, spec) {
  const sheet = workbook.worksheets.add(spec.name);
  sheet.showGridLines = false;
  const lastColumn = columnLetter(spec.columns.length - 1);
  const headerRange = sheet.getRange(`A1:${lastColumn}1`);
  headerRange.values = [spec.columns];
  headerRange.format = {
    fill: "#123026",
    font: { bold: true, color: "#FFFFFF" },
    wrapText: true,
  };
  sheet.getRange(`A1:${lastColumn}201`).format.borders = {
    preset: "all",
    style: "thin",
    color: "#E4EAF0",
  };
  sheet.getRange(`A:${lastColumn}`).format.columnWidth = 20;
  sheet.freezePanes.freezeRows(1);
}

async function buildTemplate(template) {
  const workbook = Workbook.create();
  addReadme(workbook, template);
  for (const spec of template.sheets) {
    addDataSheet(workbook, spec);
  }
  await workbook.inspect({
    kind: "workbook,sheet",
    maxChars: 2000,
  });
  if (process.env.EXPEDIRE_RENDER_INPUT_TEMPLATES === "1") {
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
  const xlsx = await SpreadsheetFile.exportXlsx(workbook);
  await xlsx.save(path.join(resourceDir, template.fileName));
  await xlsx.save(path.join(deliveryDir, template.fileName));
}

await fs.mkdir(resourceDir, { recursive: true });
await fs.mkdir(deliveryDir, { recursive: true });

for (const template of templates) {
  await buildTemplate(template);
  console.log(`generated ${template.fileName}`);
}

process.exit(0);
