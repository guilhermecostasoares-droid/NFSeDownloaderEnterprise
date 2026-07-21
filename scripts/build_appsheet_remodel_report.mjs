import fs from "node:fs/promises";
import path from "node:path";
import { SpreadsheetFile, Workbook } from "@oai/artifact-tool";

const outputDir = path.resolve("reports/appsheet-remodel-2026-07-16");
await fs.mkdir(outputDir, { recursive: true });

const workbook = Workbook.create();
workbook.comments.setSelf({ displayName: "Codex" });

const links = [
  ["Pasta de trabalho", "https://drive.google.com/drive/folders/1u0e0KJ7JTcYe8zOHG6tCPoEXXF3TmGBl"],
  ["COPIA - Entrada de Lotes", "https://docs.google.com/spreadsheets/d/1Y_KoEce1lYDKIw7igMu82WmzE-e1HpUFQSYxbQXm3LU/edit?usp=drivesdk"],
  ["COPIA - Movimentacoes", "https://docs.google.com/spreadsheets/d/1O9JTyuYBXDs-hc9sHgxgOfxAET2CmCmKydW4V4JPcfY/edit?usp=drivesdk"],
  ["COPIA - Coletas de Saidas", "https://docs.google.com/spreadsheets/d/1gjAXOxQrxuT3E3dTmeAypRiAYrcO84oV0N-ELY6vE1s/edit?usp=drivesdk"],
  ["COPIA - Estoque", "https://docs.google.com/spreadsheets/d/1oKPLSDsGJCDOBEAkiCD3Csy812E3Lng2h3UftRuTD-Q/edit?usp=drivesdk"],
  ["COPIA - Base Principal", "https://docs.google.com/spreadsheets/d/1KETqROIx4pQM0qxqPtoFvSpaz3arSNA4UhoMtPSwVlo/edit?usp=drivesdk"],
  ["COPIA - SAP Mestre de Lotes", "https://docs.google.com/spreadsheets/d/16hw_KB5KkTI0YoDOkRSowmO4CqJPU8ZdlM0pAKhYXl0/edit?usp=drivesdk"],
];

const overviewRows = [
  ["Area", "Decisao recomendada", "Impacto AppSheet/Expedire", "Prioridade"],
  ["Lotes e NF", "SAP/Base de Lotes deve ser a fonte unica do dado fiscal/material.", "Entrada, Estoque e Saidas consultam por Ref em vez de copiar NF, material, cliente e status.", "P0"],
  ["Recepcao fisica", "Entrada de Lotes deve guardar somente evidencia da recepcao.", "Formularios mais leves e menor risco de divergencia.", "P0"],
  ["Estoque atual", "Criar tabela de saldo/estado atual por lote derivada de eventos.", "Expedire consulta uma tabela pequena, nao historicos gigantes.", "P0"],
  ["Movimentacoes", "Unificar descarga, endereco, transferencia, expedicao e devolucao como eventos.", "Historico continua auditavel, mas fora das views operacionais principais.", "P0"],
  ["Anexos", "Avarias, imagens e documentos ficam em tabelas filhas por entidade.", "Remove colunas related/anexo das tabelas quentes.", "P1"],
  ["Agendamentos e fila", "Transportes, fila e janelas devem referenciar entidades de motorista/veiculo/transportadora.", "Menos textos repetidos e melhor performance de busca.", "P1"],
  ["Checklists", "Manter checklists como tabelas de evento, com itens normalizados quando possivel.", "Evita dezenas de colunas booleanas carregadas em telas que nao usam checklist.", "P2"],
  ["Relatorios/Paginas historicas", "Arquivar ou excluir do AppSheet as abas historicas Pagina* e relatorios nao operacionais.", "Reduz sincronizacao e confusao no schema.", "P0"],
];

const filesRows = [
  ["Base", "Arquivo original", "Copia", "Abas", "Linhas totais aprox.", "Colunas criticas", "Diagnostico"],
  ["Entrada de Lotes", "BaseDeDadosAppTSGJML - Entrada de Lotes", "COPIA - Entrada de Lotes - Remodulacao Completa", 1, 42077, 49, "Tabela quente larga; mistura recepcao fisica com dados SAP/fiscais."],
  ["Movimentacoes", "BaseDeDadosAppTSGJML - Movimentacoes", "COPIA - Movimentacoes - Remodulacao Completa", 20, 104913, 57, "Muitas abas operacionais e paginas historicas; precisa separar agenda, descarga, janelas e checklist."],
  ["Coletas de Saidas", "BaseDeDadosAppTSGJML-Coletas de Saidas", "COPIA - Coletas de Saidas - Remodulacao Completa", 1, 105726, 7, "Grande volume; deve ser evento de saida por lote, nao base de consulta principal."],
  ["Estoque", "BaseDeDadosAppTSGJML-Estoque", "COPIA - Estoque - Remodulacao Completa", 24, 246326, 33, "Maior risco: inclui entradas, pagina historica com 150.500 linhas, rastro e anexos."],
  ["Base Principal", "BaseDeDadosAppTSGJML", "COPIA - Base Principal - Remodulacao Completa", 46, 119964, 96, "Cadastros mestres misturados com fila, devolucao, checklists e relatorios."],
  ["SAP", "BaseDeDadosAppTSGJML-SAP", "COPIA - SAP Mestre de Lotes - Remodulacao Completa", 1, 58132, 28, "Boa candidata a fonte unica do lote/material/NF/transporte fiscal."],
];

const tableRows = [
  ["Base", "Aba", "Linhas", "Colunas", "Classificacao proposta", "Acao recomendada", "Motivo"],
  ["Entrada", "Entrada de lotes", 42077, 49, "Operacional quente", "Criar Entrada_Recepcao_Enxuta e parar duplicacao de SAP", "Mistura lote, NF, material, cliente, status, expedicao e anexos."],
  ["SAP", "Base de Lotes", 58132, 28, "Mestre transacional", "Manter como SAP_Lotes", "Fonte mais confiavel para NF, material, cliente, transporte e status fiscal."],
  ["Coleta Saida", "Coleta Saida", 105726, 7, "Evento historico", "Manter como Evento_Saida_Lote e criar slice recente", "Volume alto; nao deve pesar views de estoque atual."],
  ["Estoque", "Entradas", 14227, 33, "NF/entrada agregada", "Substituir colunas duplicadas por Ref SAP/NF", "Repete NF, material, cliente, transporte, status e relateds."],
  ["Estoque", "Pagina80", 150500, 27, "Historico/backup", "Arquivar fora do AppSheet ou manter somente consulta administrativa", "Maior volume e cabecalho parcial; alto custo de sincronizacao."],
  ["Estoque", "Rastro Localizacoes", 19804, 25, "Evento historico", "Manter como Evento_Localizacao_Lote", "Rastro deve alimentar saldo atual, nao ser tela principal."],
  ["Estoque", "Avarias", 2160, 13, "Tabela filha", "Referenciar Lote/SapRef", "Detalhe de avaria deve sair da entrada quente."],
  ["Estoque", "Imagens", 3606, 5, "Tabela filha", "Referenciar Lote/SapRef ou Evento", "Imagem/anexo pesa sincronizacao se misturado na tabela principal."],
  ["Estoque", "Produtos", 3766, 3, "Mestre", "Manter como Dim_Produto", "Evita repetir descricao do material em cada evento."],
  ["Movimentacoes", "Agendamentos", 7747, 57, "Operacional agenda", "Separar Transporte_Agendamento de dados de motorista/veiculo", "Muitos campos livres e dados de cadastro repetidos."],
  ["Movimentacoes", "Descarga", 10232, 51, "Operacional agenda/descarga", "Normalizar como Transporte_Descarga", "Repete transporte, motorista, veiculos, checklist e lotes."],
  ["Movimentacoes", "Janelas de Carregamento", 18344, 11, "Calendario operacional", "Manter como Agenda_Janela com chave por data/hora", "Deve ser consultada por filtros de data, nao em sync total."],
  ["Movimentacoes", "CheckList Carregamento", 7082, 31, "Checklist evento", "Manter fora das telas principais", "Perguntas de checklist sao colunas operacionais especificas."],
  ["Movimentacoes", "CheckList descarga", 9384, 7, "Checklist evento", "Manter fora das telas principais", "Relacionado a descarga, nao a lote mestre."],
  ["Base Principal", "Fila", 12026, 28, "Operacional fila", "Referenciar Transporte, Motorista e Veiculo", "Repete dados que deveriam estar em cadastros."],
  ["Base Principal", "CheckListUsina", 12866, 61, "Checklist evento", "Mover para modulo de checklist/itens", "Tabela muito larga para sincronizacao frequente."],
  ["Base Principal", "Devolucoes", 19128, 6, "Evento historico", "Unificar com Solicitacoes/Registro/Devolucoes solicitadas", "Fluxo de devolucao esta espalhado."],
  ["Base Principal", "Devolucoes solicitadas", 17385, 19, "Workflow devolucao", "Normalizar como Devolucao e Devolucao_Item", "Repete lote, NFE, anomalia, avarias e pre-carga."],
  ["Base Principal", "RelatorioTW", 16419, 24, "Relatorio externo", "Consumir via staging/arquivo e nao em views quentes", "Relatorio tem status transporte e tracking, util para consulta pontual."],
  ["Base Principal", "Motoristas", 797, 18, "Mestre", "Manter como Dim_Motorista", "Cadastro deve ser referenciado por agendamentos/fila."],
  ["Base Principal", "Cavalos", 704, 16, "Mestre", "Manter como Dim_Veiculo_Cavalo", "Cadastro deve ser fonte unica para placa/documentos."],
  ["Base Principal", "Carretas", 570, 13, "Mestre", "Manter como Dim_Veiculo_Carreta", "Cadastro deve ser fonte unica para carreta/tipo."],
  ["Base Principal", "Clientes", 176, 16, "Mestre", "Manter como Dim_Cliente", "Evita grafias diferentes de cliente/destinatario."],
  ["Base Principal", "Transportadores", 39, 7, "Mestre", "Manter como Dim_Transportadora", "Evita repeticao textual em transporte/agendamento."],
];

const duplicateRows = [
  ["Conceito", "Aparece em", "Fonte unica proposta", "Como consumir no AppSheet/Expedire"],
  ["Lote", "SAP, Entrada, Estoque, Coleta Saida, Avarias, Imagens, Devolucoes, Rastro", "SAP_Lotes[Row Id] + Lote", "Usar Ref/SapRef; eventos guardam apenas SapRef e LoteColetado quando necessario."],
  ["NF/NFE", "SAP, Entrada, Entradas, Devolucoes, RelatorioTW, XML", "SAP_Lotes ou NF", "Deref de SapRef; XML em tabela filha por NFE."],
  ["Material/Descricao/Bitola", "SAP, Entrada, Entradas, Produtos, Programacoes", "Dim_Produto + SAP_Lotes", "MaterialId como Ref; descricao via deref."],
  ["Cliente/Destinatario", "SAP, Entrada, Entradas, RelatorioTW, Clientes", "Dim_Cliente", "Normalizar codigo/nome; telas exibem deref."],
  ["Transporte", "SAP, Entrada, Coleta Saida, Agendamentos, Descarga, Fila, RelatorioTW", "Transporte", "Criar chave unica de transporte; lotes/eventos referenciam transporte."],
  ["Motorista/Veiculo", "Agendamentos, Descarga, Fila, Checklists, Base Principal", "Dim_Motorista, Dim_Cavalo, Dim_Carreta", "Nao gravar nome/CNH/placa repetidos em cada evento."],
  ["Status", "Entrada, SAP, Estoque, Fila, Transporte, Devolucoes", "Status por dominio", "Separar StatusFiscal, StatusOperacional, StatusTransporte e StatusDevolucao."],
  ["Avarias/Imagens", "Entrada relateds, Avarias, Imagens", "Avaria, Imagem", "Tabelas filhas com Ref para SapRef/EventId."],
  ["Localizacao", "Entrada, Rastro, Localizacoes, Enderecos", "Evento_Localizacao + EstoqueAtual", "Rastro historico alimenta saldo/posicao atual."],
];

const modelRows = [
  ["Tabela canonica", "Tipo", "Chave sugerida", "Origem inicial", "Campos principais", "Observacao"],
  ["SAP_Lotes", "Mestre transacional", "Row Id", "Base de Lotes", "Lote, NF, Material, Quantidade, Cliente, Transporte, StatusFiscal", "Fonte unica do lote fiscal/material."],
  ["Entrada_Recepcao", "Evento operacional", "ChaveRecepcao", "Entrada de lotes", "SapRef, LoteColetado, DataRecebimento, LeituraBobina, PesoRecebido, Localizacao", "Tabela quente para coleta."],
  ["EstoqueAtual", "Estado calculado", "SapRef", "Eventos de entrada/saida/localizacao", "SapRef, StatusOperacional, LocalizacaoAtual, PesoAtual, UltimoEvento", "Principal consulta do Expedire."],
  ["Evento_Saida_Lote", "Evento historico", "Chave", "Coleta Saida", "SapRef, TransporteSaida, Peso, DataExpedicao", "Volume alto; usar slices por periodo."],
  ["Evento_Localizacao", "Evento historico", "Row ID", "Rastro Localizacoes", "SapRef, Endereco, Coordenada, DataEvento", "Alimenta EstoqueAtual."],
  ["Avaria", "Tabela filha", "Row ID", "Avarias", "SapRef, Tipo, Obs, Status, Datas", "Nao duplicar em Entrada."],
  ["Imagem", "Tabela filha", "Chave", "Imagens", "SapRef/EventId, Imagem, Data, Status", "Sincronizar sob demanda."],
  ["Transporte", "Mestre/workflow", "Transporte", "SAP, Agendamentos, Descarga, Fila", "Transportadora, MotoristaRef, VeiculoRefs, StatusTransporte", "Unifica agenda, descarga e tracking."],
  ["Agenda_Janela", "Calendario", "DataHora+Tipo", "Janelas", "Dia, Hora, Disponivel, Motivo, Transporte", "Filtrar por periodo no AppSheet."],
  ["Devolucao", "Workflow", "Chave", "Devolucoes solicitadas/Registro", "SapRef, Solicitacao, Status, NFDevolutiva, Anomalia", "Separar cabecalho e itens se houver mais de um lote."],
  ["Checklist", "Evento", "ChecklistId", "CheckListUsina/Carregamento/Descarga", "TransporteRef, Tipo, Data, Resultado, Responsavel", "Fase futura: normalizar perguntas em Checklist_Item."],
  ["Dim_Motorista", "Mestre", "MotoristaId/CNH", "Motoristas", "Nome, CNH, Transportadora, Status", "Cadastro unico."],
  ["Dim_Veiculo", "Mestre", "Placa", "Cavalos/Carretas", "Placa, Tipo, Transportadora, Documentos", "Cadastro unico."],
  ["Dim_Cliente", "Mestre", "ClienteId", "Clientes/SAP", "Codigo, Nome, Cidade, UF", "Padroniza destinatario/cliente."],
  ["Dim_Transportadora", "Mestre", "TransportadoraId", "Transportadores", "Nome, CNPJ, Contatos", "Padroniza transportadores."],
];

const roadmapRows = [
  ["Fase", "Entrega", "Acao", "Validacao"],
  ["0", "Ambiente de copia", "Usar somente as copias desta pasta; nao mexer nas bases ativas.", "Links conferidos na aba Links."],
  ["1", "Reducao imediata de sync", "No AppSheet, remover/suspender abas historicas Pagina*, relatorios e backups das views/slices sincronizadas.", "Comparar tempo de sync antes/depois."],
  ["2", "Entrada enxuta", "Criar Entrada_Recepcao com SapRef e campos de evidencia; substituir campos duplicados por derefs.", "Coleta de lote precisa continuar sem perda de fluxo."],
  ["3", "Estoque atual", "Gerar EstoqueAtual por SapRef a partir de entrada, saida, devolucao e localizacao.", "Expedire deve consultar EstoqueAtual, nao historicos."],
  ["4", "Eventos historicos", "Manter Coleta Saida, Rastro, Avarias, Imagens e Devolucoes como filhas/eventos.", "Views historicas com filtro por periodo e sob demanda."],
  ["5", "Cadastros mestres", "Referenciar motoristas, veiculos, clientes, transportadoras e produtos.", "Reduzir textos repetidos em agenda/fila/transporte."],
  ["6", "Checklists", "Separar checklist de telas quentes; avaliar normalizacao item/resposta.", "Checklist abre por detalhe do transporte, nao no sync inicial."],
  ["7", "Expedire", "Apontar Expedire para SAP_Lotes, EstoqueAtual, Transporte e eventos essenciais.", "Consultas por SapRef/Transporte devem ficar deterministicas."],
];

function addSheet(name, rows, widths = []) {
  const sheet = workbook.worksheets.add(name);
  const maxCols = Math.max(...rows.map((r) => r.length));
  sheet.getRangeByIndexes(0, 0, rows.length, maxCols).values = rows.map((r) => {
    const copy = [...r];
    while (copy.length < maxCols) copy.push(null);
    return copy;
  });
  sheet.freezePanes.freezeRows(1);
  const header = sheet.getRangeByIndexes(0, 0, 1, maxCols);
  header.format = {
    fill: "#E5E7EB",
    font: { bold: true, color: "#111827" },
  };
  sheet.getRangeByIndexes(0, 0, rows.length, maxCols).format.borders = {
    preset: "all",
    style: "thin",
    color: "#D1D5DB",
  };
  for (let i = 0; i < maxCols; i += 1) {
    sheet.getRangeByIndexes(0, i, rows.length, 1).format.columnWidth = widths[i] ?? 22;
  }
  sheet.getRangeByIndexes(0, 0, rows.length, maxCols).format.wrapText = true;
  return sheet;
}

const summary = addSheet("Resumo Executivo", overviewRows, [28, 52, 52, 14]);
summary.getRange("A11:B18").values = [["Link", "URL"], ...links];
summary.getRange("A11:B11").format = { fill: "#E5E7EB", font: { bold: true } };
summary.getRange("A11:B18").format.borders = { preset: "all", style: "thin", color: "#D1D5DB" };
summary.getRange("B12:B18").format.columnWidth = 95;

addSheet("Inventario Bases", filesRows, [22, 40, 46, 12, 18, 18, 60]);
addSheet("Tabelas Criticas", tableRows, [20, 30, 12, 12, 28, 42, 56]);
addSheet("Duplicidades", duplicateRows, [24, 48, 32, 58]);
addSheet("Modelo Canonico", modelRows, [28, 22, 22, 34, 60, 54]);
addSheet("Roteiro Migracao", roadmapRows, [10, 28, 72, 48]);

const checks = await workbook.inspect({
  kind: "sheet,table",
  tableMaxRows: 5,
  tableMaxCols: 8,
  maxChars: 4000,
});
console.log(checks.ndjson);

const preview = await workbook.render({
  sheetName: "Resumo Executivo",
  autoCrop: "all",
  scale: 1,
  format: "png",
});
await fs.writeFile(path.join(outputDir, "preview-resumo.png"), new Uint8Array(await preview.arrayBuffer()));

const output = await SpreadsheetFile.exportXlsx(workbook);
await output.save(path.join(outputDir, "plano-remodelacao-appsheet-expedire.xlsx"));
console.log(path.join(outputDir, "plano-remodelacao-appsheet-expedire.xlsx"));
