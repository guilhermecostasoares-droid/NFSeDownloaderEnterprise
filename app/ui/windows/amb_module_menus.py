"""Opcoes de menu por categoria AMB 2026 (checklist contratual)."""

from __future__ import annotations


def _view(icon: str, title: str, description: str, view_id: str) -> dict:
    return {
        "icon": icon,
        "title": title,
        "description": description,
        "route": "terminal_view",
        "route_args": {"view_id": view_id},
    }


def amb_module_pages() -> dict[str, tuple[str, str, tuple[dict, ...]]]:
    """route_key -> (title, subtitle, options)."""
    return {
        "module_sgq": (
            "Sistema de Gestao da Qualidade",
            "ISO, evidencias, NCs e trilha contratual AMB2026.",
            (
                _view("REQ", "Requisitos AMB2026", "52 requisitos com status, prioridade e acao.", "requisitos_amb2026_terminal"),
                _view("HML", "Homologacao operacional", "Validador das frentes implantadas no Expedire.", "homologacao_terminal"),
                _view("SGQ", "Certificacoes e planos ISO", "ISO 9001 e planos formais (REQ-03/04).", "sgq_certificacoes"),
                _view("EVD", "Evidencias SGQ", "Repositorio de evidencias de auditoria e aceite.", "sgq_evidencias"),
                _view("NC", "Nao conformidades SGQ", "NCs com causa raiz, prazo e evidencia.", "sgq_nao_conformidades"),
            ),
        ),
        "module_footprint": (
            "Implantacao de novo armazem (Footprint)",
            "Espaco reservado para cronograma, milestones e status reports.",
            (
                _view("FT1", "Cronograma de implantacao", "Fases, datas-chave e linha-base (REQ-06).", "footprint_cronograma"),
                _view("FT2", "Milestones e go-live", "Validacao tecnica e aceite AM (REQ-08/10).", "footprint_milestones"),
                _view("FT3", "Status reports semanais", "Evidencias, riscos e mitigacoes (REQ-07).", "footprint_status_reports"),
            ),
        ),
        "module_equipamentos": (
            "Governanca de Equipamentos",
            "Homologacao GA AM, manutencoes, pecas criticas e startup.",
            (
                {
                    "icon": "EQ",
                    "title": "Cadastro de equipamentos",
                    "description": "Empilhadeiras e ativos operacionais.",
                    "route": "equipment",
                },
                _view("HOM", "Homologacoes", "Estados de decisao, parecer e re-homologacao.", "equipamentos_homologacoes"),
                _view("MAN", "Manutencoes", "OS preventivas/corretivas e proximas acoes.", "equipamentos_manutencoes"),
                _view("MTBF", "Indicadores (MTBF/MTTR)", "Preventiva, MTBF, MTTR e pecas criticas.", "equipamentos_indicadores"),
                _view("PREV", "Alertas de preventiva", "Vencidas e proximas do horizonte 30 dias.", "alertas_preventiva"),
                _view("INSP", "Inspecoes", "Checklist, NCs e prazos de acao.", "equipamentos_inspecoes"),
                _view("CHK", "Checklist empilhadeiras", "Startup pre-turno com PDF e bloqueio.", "equipamentos_checklists_empilhadeiras"),
                _view("PEC", "Pecas criticas", "Minimo, ponto de reposicao e fornecedor.", "equipamentos_pecas_criticas"),
                _view("PEC!", "Alertas de pecas", "Itens abaixo do estoque minimo.", "pecas_criticas_alertas"),
                _view("DOC", "Documentos", "Arquivos, validades e evidencias do ativo.", "equipamentos_documentos"),
                _view("MOV", "Movimentacoes", "Origem, destino e motivo da movimentacao.", "equipamentos_movimentacoes"),
            ),
        ),
        "module_sst": (
            "Saude e Seguranca",
            "DDS, EPI, ocorrencias, patio e capacitacao.",
            (
                _view("DDS", "Dialogos de Seguranca (DDS)", "Registro diario com tema e participantes.", "sst_dds"),
                _view("EPI", "Gestao de EPI", "Ficha individual, CA e validade (NR-06).", "sst_epi"),
                _view("OCR", "Ocorrencias e acidentes", "Comunicacao imediata a GA AM.", "sst_ocorrencias"),
                _view("PAT", "Inspecao diaria de patio", "Sinalizacao, piso, bercos e empilhamento.", "sst_inspecao_patio"),
                _view("TRN", "Treinamentos NR", "Matriz de capacitacoes e aptidao.", "sst_treinamentos"),
                _view("OPER", "Operadores", "Habilitacao, CNH e status.", "operadores_ativos"),
                _view("USR", "Colaboradores", "Usuarios da base operacional.", "usuarios"),
            ),
        ),
        "module_estoque": (
            "Qualidade de Estocagem",
            "Saldo, FIFO, P/C/E, inventario e rastreabilidade do lote.",
            (
                {
                    "icon": "DASH",
                    "title": "Dashboard de Estoque",
                    "description": "Filtros, pivot por status, consolidado e detalhe.",
                    "route": "estoque_dashboard",
                    "topic": "Paineis analiticos",
                },
                _view("EST", "Gestão de Estoque", "Saldo por lote, NF, cliente e localizacao.", "estoque_atual"),
                _view("EVT", "Historia do lote", "Linha do tempo de eventos do lote.", "eventos_lote"),
                _view("INV", "Inventario rotativo", "Ciclo mensal e plano de divergencias.", "inventario_rotativo"),
                _view("PCE", "Classificacao P/C/E", "Protegido / Coberto / Embalado.", "classificacao_pce"),
                _view("FIFO", "Controle FIFO", "Alerta de lote antigo e justificativa.", "controle_fifo"),
                _view("PRI", "Prioridades de materiais", "Demanda, saldo e atendimento.", "prioridades_materiais"),
                _view("PROD", "Produtos", "Cadastro mestre de materiais.", "produtos"),
            ),
        ),
        "module_checklists": (
            "Checklists Operacionais",
            "Modelo dos relatorios TSG de descarga e carregamento.",
            (
                _view("CHK", "Checklists normalizados", "Visao consolidada por transporte.", "checklist_normalizado"),
                _view("ENT", "Checklist de entrada", "Descarga: material, etiquetas e liberacao.", "checklist_operacional_entrada"),
                _view("SAI", "Checklist de saida", "Carregamento: liberacao do material e fotos.", "checklist_operacional_saida"),
                _view("VEI", "Checklist de veiculo / EPI", "Requisitos minimos + EPI/etilometro.", "checklist_operacional_veiculo"),
            ),
        ),
        "module_transito": (
            "Gestao de Materiais em Transito",
            "Monitoramento origem → recebimento e acionamentos.",
            (
                {
                    "icon": "DASH",
                    "title": "Dashboard de Transportes",
                    "description": "Filtros, pivot por status, consolidado e detalhe.",
                    "route": "transportes_dashboard",
                    "topic": "Paineis analiticos",
                },
                _view("TRN", "Materiais em transito", "Painel previsto x status (REQ-36/37).", "materiais_em_transito"),
                _view("TRT", "Transportes Terminal", "Agenda, NFs, lotes e saidas conectados.", "transportes_terminal"),
                _view("NFE", "Notas fiscais de transporte", "NFs e XMLs vinculados aos transportes.", "notas_fiscais_transporte"),
            ),
        ),
        "module_metodologias": (
            "Metodologias e Interacao Operacional",
            "Agenda, SAP Fiori, janelas, frota e cadastros.",
            (
                _view("HOME", "Agenda Home", "Tela operacional principal.", "home"),
                _view("PROG", "Programacoes", "Calendario de demanda e execucao.", "programacoes"),
                _view("CAR", "Transportes", "Descargas e carregamentos unificados.", "transportes_unificados"),
                _view("JAN", "Gestao de janelas", "Disponibilidade e reservas.", "gestao_janelas"),
                _view("SAP", "Operacoes SAP Fiori", "Entradas, saidas e bloqueios.", "sap_fiori_operacoes"),
                _view("REC", "Reconciliacao SAP", "Acuracia diaria Fiori.", "reconciliacao_sap"),
                _view("MOT", "Motoristas", "CNH e credenciais.", "motoristas"),
                _view("VEI", "Veiculos", "Cavalos e carretas.", "veiculos_unificados"),
                _view("TRANS", "Transportadores", "Empresas e contatos.", "transportadores"),
                _view("CLI", "Clientes", "Cadastro de clientes do terminal.", "clientes"),
                _view("CAD", "Cadastros", "Galeria de cadastros mestres.", "cadastros"),
            ),
        ),
        "module_indicadores": (
            "Gestao Operacional e Indicadores",
            "KPIs, metas, ata diaria, scorecard e reclamações.",
            (
                _view("KPI", "KPIs operacionais", "Volumes, devolucoes, OS e SST.", "kpis_operacionais"),
                _view("META", "Metas de producao", "Meta x realizado por equipamento.", "metas_producao"),
                _view("BOM", "Bom dia operacional", "Ata diaria de alinhamento.", "bom_dia_operacional"),
                _view("AUD", "Avaliacao mensal 100 pts", "Pilares AMB de auditoria.", "avaliacao_mensal_amb"),
                _view("RO", "Reclamacoes / RO", "Registro unificado com causa raiz.", "reclamacoes_ro"),
            ),
        ),
        "module_suporte": (
            "NFS-e e Inputs",
            "Modulo fiscal de servico e carga inicial de dados.",
            (
                {
                    "icon": "DASH",
                    "title": "Painel de NFS-e",
                    "description": "Indicadores e pendencias de NFS-e.",
                    "route": "dashboard",
                },
                {
                    "icon": "NF",
                    "title": "Gestao de NFS-e",
                    "description": "Notas, downloads e filtros operacionais.",
                    "route": "management",
                },
                {
                    "icon": "EMIT",
                    "title": "Emissao de NFS-e",
                    "description": "Emita notas a partir dos modelos configurados.",
                    "route": "issuer",
                },
                {
                    "icon": "HIST",
                    "title": "Historico",
                    "description": "Execucoes e downloads anteriores.",
                    "route": "history",
                },
                {
                    "icon": "REL",
                    "title": "Relatorios",
                    "description": "Analises e conferencias de NFS-e.",
                    "route": "reports",
                },
                {
                    "icon": "CAD",
                    "title": "Cadastros fiscais",
                    "description": "Tomadores e parametros fiscais.",
                    "route": "cadastros",
                },
                {
                    "icon": "IN",
                    "title": "Inputs iniciais",
                    "description": "Modelos XLSX para Neon (cadastros, fiscal, frota).",
                    "route": "inputs",
                },
            ),
        ),
    }
