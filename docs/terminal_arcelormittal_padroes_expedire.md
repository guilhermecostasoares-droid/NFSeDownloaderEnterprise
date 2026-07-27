# Padroes Expedire Terminal

A operacao consolidada do Terminal Expedire usa Neon como fonte oficial.

Diretrizes atuais:

- `Lotes Operacionais` e a base fundamental; `Notas Fiscais do Lote` mantem a relacao muitos-para-muitos entre lotes e notas fiscais.
- `Eventos do Lote` e a unica tabela de registro de eventos por lote.
- `Transportes Terminal` consolida a leitura operacional de agenda, transporte, notas fiscais, lotes e eventos.
- `Estoque Atual` compila saldo, peso disponivel e peso expedido para relatorios.
- Checklists operacionais seguem pelas tabelas normalizadas ativas e por `Checklist Normalizado`.
