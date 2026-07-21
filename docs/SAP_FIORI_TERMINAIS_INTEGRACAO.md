# Integracao SAP Fiori - Interfaces dos Terminais

Fonte analisada: `C:\Users\user\Downloads\Interfaces dos Terminais.pdf`.

## Endpoint

Ambiente QAS documentado:

`https://integrationqas.arcelormittal.com.br/RESTAdapter/TERMINAIS/ImportacaoEmMassa`

Todas as chamadas usam o mesmo endpoint e o mesmo envelope:

```json
{
  "Origem": "TERMINAL",
  "Rows": []
}
```

A operacao e definida em cada item de `Rows`, mas a documentacao determina que uma mensagem deve conter apenas uma operacao. O cliente implementado em `app/automation/sap/terminal_api_service.py` valida isso antes do envio.

## Operacoes

- `M`: consulta os motivos de bloqueio cadastrados pela ArcelorMittal.
- `R`: confirma recebimento fisico de uma NF/lote no terminal.
- `E`: confirma expedicao fisica de uma NF/lote para o cliente final.
- `B`: bloqueia um lote no controle ArcelorMittal. O desbloqueio fica com usuario ArcelorMittal.
- `C`: consulta online o status atual de uma NF, retornando lotes e estados como recebimento, expedicao e bloqueio.

## Identificacao do terminal

A documentacao exige:

- `Origem`: sempre `TERMINAL`.
- `Terminal`: identificador da unidade terminal.
- `No`: identificador do no, por exemplo `BMG-TERMINAL`.

Terminais citados no PDF:

| Terminal | No | Cidade |
| --- | --- | --- |
| TERMINAL | BMG-TERMINAL | Contagem |
| TERMINAL 2 | BSP-TERMINAL2 | Betim |
| TERMINAL 3 |  | Sao Paulo |

Esses valores devem ficar em configuracao local por unidade.

## Encaixe no Expedire

O projeto ja possui duas frentes relacionadas:

- `app/services/appsheet/terminal_service.py`: operacoes e cache das tabelas do Terminal/AppSheet/Sheets.
- `app/automation/sap/upload_service.py`: automacao via Playwright do Portal Logistica para anexar XML/PDF de NFS-e.

A nova API deve entrar como uma terceira camada, independente da automacao visual:

1. `TerminalService` continua lendo/escrevendo operacoes no backend Terminal.
2. Um servico de sincronizacao monta itens `SapTerminalItem` a partir das tabelas canonicas.
3. `SapTerminalApiClient` envia `R`, `E` e `B` para o SAP.
4. A resposta `OK/NOK` atualiza status local e auditoria.
5. A operacao `C` pode reconciliar o status SAP em telas como `Transportes SIGOT`, `Estoque Atual` e detalhes de NF/lote.

## Mapeamento inicial de dados

| SAP | Expedire/AppSheet provavel |
| --- | --- |
| `NotaFiscal` | `Entradas[NF]`, `Entradas[Row Id]`, `Notas Fiscais Transporte` |
| `Transporte` | `Transportes[TransporteId]`, `Transportes SIGOT[Transporte]`, `Agendamentos[Transporte]`, `Descarga[Transporte]` |
| `Placa` | `Cavalo`, `Carreta`, `Veiculos[Placa]` conforme operacao |
| `Material` | `Base de Lotes[Material]`, `Entrada de lotes[Material]` |
| `Lote` | `Base de Lotes[Lote]`, `Entrada de lotes[Lotes]`, `Coleta Saida[Lotes]` |
| `Quantidade` | `PesoLote`, `Quantidade`, `Peso Lote` |
| `AgRe` | origem fiscal AG/RE ja usada nas visoes de estoque |
| `Bloquear`, `MotivoBloqueio`, `Observacao` | avarias, bloqueios ou status operacional do lote |

## Proximos passos recomendados

1. Confirmar autenticacao da interface SAP: Basic, certificado, token ou allowlist.
2. Confirmar URL de producao e se QAS aceita os mesmos payloads.
3. Criar configuracao local `sap_terminal_api` com `url`, `terminal`, `node`, timeout e credenciais.
4. Implementar um `SapTerminalSyncService` que transforma eventos do Expedire em operacoes `R`, `E` e `B`.
5. Persistir protocolo/status por evento para evitar reenvio duplicado.
6. Criar uma acao de reconciliacao por NF/transporte usando operacao `C`.

## Fluxo principal de descarga

1. Usuario cria um transporte com `TipoOperacao = Descarga` e informa numero do transporte, placa da carreta principal e, se existir, placa da segunda carreta.
2. Usuario insere a NF-e em `Notas Fiscais Transporte`.
3. Expedire consulta a SEFAZ pela chave e preenche os dados XML da nota.
4. Ao gravar a NF-e, Expedire publica `expedire.terminal.rows.added`.
5. Se a NF pertence a um transporte de descarga, a integracao publica/resolve a operacao SAP `C`, enviando `NotaFiscal`, `Transporte` e `Placa` da carreta principal.
6. O retorno da operacao `C` preenche/atualiza `Base de Lotes` com todos os lotes da nota.
7. Se for a primeira NF do transporte:
   - Expedire le a placa da carreta retornada pelo SAP.
   - Procura em `Motoristas[Carreta Atual]` pela carreta operante.
   - Preenche `Transportes` com `MotoristaId`, `VeiculoCavaloId`, `VeiculoCarreta1Id` e `VeiculoCarreta2Id`.
   - Publica `expedire.discharge.schedule_window.requested` com as janelas disponiveis de `Janelas de Descarga`.
8. Expedire publica `expedire.discharge.another_invoice.requested` para a UI perguntar se o usuario quer adicionar outra NF.
9. Se houver outra NF, repete a insercao/consulta, mas pula a etapa de motorista/veiculo porque o transporte ja foi resolvido na primeira nota.

Eventos criados:

- `expedire.sap.receipt.requested`: operacao `R`.
- `expedire.sap.expedition.requested`: operacao `E`.
- `expedire.sap.block.requested`: operacao `B`.
- `expedire.sap.consult.requested`: operacao `C`.
- `expedire.sap.discharge_vehicle.resolved`: motorista/veiculos resolvidos.
- `expedire.discharge.schedule_window.requested`: UI deve pedir o horario ao usuario.
- `expedire.discharge.another_invoice.requested`: UI deve perguntar se ha outra NF.
