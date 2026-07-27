"""Catalogo AMB2026/Expedire incorporado ao Expedire."""

from __future__ import annotations

from typing import Any

REQUISITOS_AMB2026_TERMINAL_TABLE = "Requisitos AMB2026 Expedire"

REQUISITOS_AMB2026_TERMINAL_COLUMNS: tuple[str, ...] = (
    "RequisitoId",
    "Categoria",
    "Descricao",
    "Status Cliente",
    "Prioridade",
    "Acao Expedire",
)

_REQUISITOS: tuple[tuple[str, str, str, str, str, str], ...] = (
    ("REQ-01", "Governanca do Documento", "Analise critica do documento e aceite ou derroga formal.", "Ausente", "CRITICA", "Registrar aceite, divergencias e pedidos de derroga por e-mail."),
    ("REQ-02", "Politicas AM", "Conhecer e cumprir politicas corporativas AM.", "Atendido", "MANTER", "Manter evidencias anuais de comunicacao, treinamento e aceite."),
    ("REQ-03", "Sistema de Gestao da Qualidade", "ISO 9001 vigente ou plano formal validado.", "Ausente", "CRITICA", "Registrar lacunas, cronograma, responsaveis, auditorias e validacao AM."),
    ("REQ-04", "Sistema de Gestao da Qualidade", "IATF 16949, ISO 14001 e ISO 45001 como prioridade de cadastro.", "N/A", "N/A", "Manter justificativa de nao aplicabilidade quando couber."),
    ("REQ-05", "Implantacao de novo armazem", "Escopo aprovado congelado apos assinatura.", "N/A", "N/A", "Manter controle apenas se houver novo footprint."),
    ("REQ-06", "Implantacao de novo armazem", "Cronograma detalhado com linha-base preservada.", "N/A", "N/A", "Manter controle apenas se houver novo footprint."),
    ("REQ-07", "Implantacao de novo armazem", "Status report semanal com evidencias, riscos e mitigacoes.", "N/A", "N/A", "Manter controle apenas se houver novo footprint."),
    ("REQ-08", "Implantacao de novo armazem", "Reunioes de milestone com evidencias e pendencias.", "N/A", "N/A", "Manter controle apenas se houver novo footprint."),
    ("REQ-09", "Implantacao de novo armazem", "Equipe dedicada, auditoria, versao e comunicacao de desvios.", "N/A", "N/A", "Manter controle apenas se houver novo footprint."),
    ("REQ-10", "Implantacao de novo armazem", "Go-live somente apos validacao tecnica e aceite AM.", "N/A", "N/A", "Manter controle apenas se houver novo footprint."),
    ("REQ-11", "Governanca de Equipamentos", "Equipamento so opera com homologacao formal GA AM.", "Ausente", "CRITICA", "Criar dossie por equipamento e bloquear uso sem homologacao."),
    ("REQ-12", "Governanca de Equipamentos", "Fluxo de homologacao individual com quatro estados de decisao.", "Ausente", "CRITICA", "Registrar submissao, parecer, data, responsavel e evidencia de aprovacao."),
    ("REQ-13", "Governanca de Equipamentos", "Re-homologacao por troca, acessorio, modificacao ou acidente.", "Ausente", "ALTA", "Criar gatilhos obrigatorios de re-homologacao."),
    ("REQ-14", "Governanca de Equipamentos", "OS formal para manutencoes e MTBF/MTTR por equipamento.", "Ausente", "CRITICA", "Padronizar OS e calcular MTBF/MTTR mensal por equipamento."),
    ("REQ-15", "Governanca de Equipamentos", "Preventiva com calendario formal e acoes para falhas recorrentes.", "Ausente", "CRITICA", "Criar calendario, alertas de vencimento e plano para reincidencia."),
    ("REQ-16", "Governanca de Equipamentos", "Estoque minimo de pecas criticas por criticidade.", "Ausente", "ALTA", "Registrar criticidade, minimo, ponto de reposicao, fornecedor e prazo."),
    ("REQ-17", "Saude e Seguranca", "SESMT conforme NR-04 com habilitacao legal.", "Parcial", "ALTA", "Arquivar dimensionamento, contratos, registros e cobertura de horarios."),
    ("REQ-18", "Saude e Seguranca", "EPIs obrigatorios nos patios.", "Atendido", "MANTER", "Manter fiscalizacao e evidencia de uso dos EPIs obrigatorios."),
    ("REQ-19", "Saude e Seguranca", "Gestao de EPI conforme NR-06.", "Parcial", "ALTA", "Digitalizar ficha individual, CA, validade, entrega, treinamento e assinatura."),
    ("REQ-20", "Saude e Seguranca", "Treinamentos NR, integracao e aptidao atualizados.", "Atendido", "MANTER", "Consolidar matriz de capacitacoes e bloquear atividade vencida."),
    ("REQ-21", "Saude e Seguranca", "Realizar e registrar DDS.", "Ausente", "CRITICA", "Implantar DDS com tema, lider, participantes, evidencia e plano de acao."),
    ("REQ-22", "Saude e Seguranca", "Sinalizacao, desvios, adornos, celular, piso e bercos.", "Parcial", "ALTA", "Criar inspecao diaria com foto, responsavel e prazo."),
    ("REQ-23", "Saude e Seguranca", "Regras de empilhamento FM e barras.", "Parcial", "CRITICA", "Formalizar derroga/validacao e aplicar limite mais restritivo."),
    ("REQ-24", "Saude e Seguranca", "Regras de movimentacao e operadores habilitados.", "Atendido", "MANTER", "Incorporar regras na POP e no checklist pre-turno."),
    ("REQ-25", "Saude e Seguranca", "Comunicacao imediata de acidente a GA AM.", "Parcial", "ALTA", "Criar fluxo de ocorrencia, emergencia, evidencia, causa raiz e encerramento."),
    ("REQ-26", "Qualidade de Estocagem", "Classificacao P/C/E conforme etiqueta.", "Parcial", "ALTA", "Adicionar P/C/E em POP, etiqueta e cadastro sistemico."),
    ("REQ-27", "Qualidade de Estocagem", "Areas sem alagamento, goteira, infiltracao ou contaminante.", "Parcial", "ALTA", "Criar rota de inspecao predial/patio com criticidade e prazo."),
    ("REQ-28", "Qualidade de Estocagem", "Material nao tombado, segregado, identificado e etiquetado.", "Atendido", "MANTER", "Manter regra por filial e segregar item sem etiqueta."),
    ("REQ-29", "Qualidade de Estocagem", "FIFO como criterio de giro.", "Atendido", "MANTER", "Gerar alerta de lote antigo e justificativa para excecoes."),
    ("REQ-30", "Qualidade de Estocagem", "Inventario rotativo mensal com plano para divergencias.", "Parcial", "ALTA", "Formalizar calendario, contagens, divergencias, responsaveis e envio mensal."),
    ("REQ-31", "Checklists Operacionais", "Checklists padronizados, assinados, com foto e retencao.", "Parcial", "ALTA", "Oficializar anexos POP, campos obrigatorios, fotos e retencao de 15 anos."),
    ("REQ-32", "Checklists Operacionais", "Checklist de entrada com NF, filial, responsavel, horarios, lote e foto.", "Parcial", "ALTA", "Tornar campos criticos obrigatorios antes da conclusao."),
    ("REQ-33", "Checklists Operacionais", "Checklist de saida com integridade, amarracao, bercos, cintas e fotos.", "Parcial", "ALTA", "Finalizar checklist de expedicao e vincular a POP."),
    ("REQ-34", "Checklists Operacionais", "Checklist especifico de veiculo.", "Ausente", "CRITICA", "Criar checklist de veiculo e bloquear entrada/liberacao com item critico reprovado."),
    ("REQ-35", "Checklists Operacionais", "Startup de equipamentos com reacao e bloqueio.", "Parcial", "ALTA", "Obrigar checklist de pre-operacao e abrir OS quando reprovado."),
    ("REQ-36", "Materiais em Transito", "Monitorar previsto x recebido com tolerancia e acionamento.", "Parcial", "ALTA", "Criar painel Fiori/transito com responsavel por unidade e fluxo ponta a ponta."),
    ("REQ-37", "Materiais em Transito", "Sinalizar atrasos, divergencias e nao recebimentos.", "Parcial", "ALTA", "Criar alertas com prazo, destinatarios, evidencia e escalonamento."),
    ("REQ-38", "Metodologias e Interacao", "Uso obrigatorio dos sistemas corporativos AM.", "Parcial", "ALTA", "Documentar SAP/Fiori como fonte oficial e app como ferramenta integrada."),
    ("REQ-39", "Metodologias e Interacao", "Terminais Logisticos usam SAP Fiori obrigatoriamente.", "Ausente", "CRITICA", "Criar plano de adequacao, perfis, treinamento e reconciliacao diaria."),
    ("REQ-40", "Metodologias e Interacao", "Centros Logisticos operam por SAP corporativo AM e planejamento.", "N/A", "N/A", "Registrar justificativa de nao aplicabilidade para Terminal TSG JM."),
    ("REQ-41", "Gestao Operacional e Indicadores", "Metas de producao ate nivel de equipamento.", "Parcial", "ALTA", "Criar painel de metas por equipe/equipamento e realizado x meta."),
    ("REQ-42", "Gestao Operacional e Indicadores", "KPIs minimos de volumes, devolucoes, ocorrencias e manutencoes.", "Parcial", "ALTA", "Estruturar KPIs com fonte, formula, meta, responsavel e frequencia."),
    ("REQ-43", "Gestao Operacional e Indicadores", "Reuniao diaria de alinhamento com registro formal.", "Ausente", "CRITICA", "Implantar ata diaria com programacao, seguranca, equipamentos e pendencias."),
    ("REQ-44", "Auditoria e Avaliacao", "Avaliacao mensal de 100 pontos por pilares.", "Atendido", "MANTER", "Manter matriz de pontuacao mensal."),
    ("REQ-45", "Auditoria e Avaliacao", "Pilar Seguranca com 30 pontos.", "Atendido", "MANTER", "Manter evidencias de auditoria e ocorrencias."),
    ("REQ-46", "Auditoria e Avaliacao", "Pilar Qualidade com 20 pontos.", "Atendido", "MANTER", "Manter evidencias de armazenagem e integridade."),
    ("REQ-47", "Auditoria e Avaliacao", "Pilar Inventario Rotativo com 10 pontos.", "Atendido", "MANTER", "Manter validacao mensal do inventario."),
    ("REQ-48", "Auditoria e Avaliacao", "Pilar Performance Operacional com 10 pontos.", "Atendido", "MANTER", "Medir cumprimento da programacao diaria."),
    ("REQ-49", "Auditoria e Avaliacao", "Acuracia SAP Fiori com 10 pontos para terminais.", "Atendido", "MANTER", "Manter rotina de acuracia e reconciliacao Fiori."),
    ("REQ-50", "Auditoria e Avaliacao", "Registro de reclamacoes/RO por quantidade e criticidade.", "Parcial", "ALTA", "Criar registro unico de RO com causa raiz, prazo, evidencia e reincidencia."),
    ("REQ-51", "Retencao de Registros", "Guarda minima de 15 anos com integridade e rastreabilidade.", "Parcial", "CRITICA", "Definir repositorio digital, acesso, backup, custo e aprovacao juridica."),
    ("REQ-52", "Escalonamento", "Escalonamento AM por recorrencias e pendencias.", "Parcial", "MANTER", "Manter matriz de contatos, gatilhos e historico de acionamentos."),
)


def build_requisitos_amb2026_terminal_rows() -> list[dict[str, Any]]:
    return [
        {
            "RequisitoId": requisito_id,
            "Categoria": categoria,
            "Descricao": descricao,
            "Status Cliente": status,
            "Prioridade": prioridade,
            "Acao Expedire": acao,
        }
        for requisito_id, categoria, descricao, status, prioridade, acao in _REQUISITOS
    ]
