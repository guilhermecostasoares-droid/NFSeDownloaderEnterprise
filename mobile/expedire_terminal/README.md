# Expedire Mobile

App Flutter/Dart para a operacao de patio do Expedire.

## Escopo inicial

- Transportes de descarga e carregamento.
- Leitura de codigo de barras/QR das etiquetas de lotes.
- Recepcao, expedicao, anomalias, reclassificacoes e movimentacoes.
- Consulta de estoque atual com localizacao dos lotes.

## Executar

Instale o Flutter SDK e, dentro desta pasta:

```powershell
flutter pub get
flutter run
```

Por padrao o app usa dados mockados para desenvolvimento. Para apontar para uma
API real do Expedire:

```powershell
flutter run --dart-define=EXPEDIRE_API_BASE_URL=https://api.expedire.local
```

Endpoints esperados:

- `GET /mobile/transportes?operacao=descarga|carregamento`
- `GET /mobile/estoque?q=texto&localizacao=quadra`
- `GET /mobile/lotes/{codigoEtiqueta}`
- `POST /mobile/eventos-lote`

O payload de evento segue os campos canonicos de `Eventos do Lote`: `tipo`,
`codigoEtiqueta`, `lote`, `transporteId`, `localizacao`, `peso`,
`observacao`, `tipoAnomalia`, `loteNovo`.
