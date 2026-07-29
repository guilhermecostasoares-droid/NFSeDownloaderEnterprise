# Expedire Enterprise

Aplicativo desktop enterprise para emissão, gestão, download e integração de NFS-e, incluindo XML/PDF, Portal Logística/SAP e base interna de controle.

## Preparação inicial

No PowerShell, dentro da pasta do projeto:

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m playwright install chromium
```

Copie o arquivo de exemplo de configuração local (opcional):

```powershell
Copy-Item app\config\settings.example.json app\config\settings.local.json
```

Preferências locais — caminho do certificado, NSU e pastas — ficam em `app/config/settings.local.json`, que não é versionado.

## Executar

```powershell
python main.py
```

## Usar

1. Abra a tela **Downloads**.
2. Clique em **Abrir modelo de planilha** e preencha **Número NFS-e** e **Data de emissão**.
3. Salve a planilha e clique em **Importar planilha**.
4. Selecione o certificado digital A1 (`.pfx` ou `.p12`) e informe a senha.
5. Marque XML, PDF ou ambos.
6. Clique em **Sincronizar e baixar**.
7. No navegador aberto, faça login no Portal Nacional quando solicitado.
8. Aguarde a fila terminar e consulte os resultados na tela **Histórico**.

O aplicativo não salva a senha do certificado. O caminho do certificado pode ser lembrado localmente em `settings.local.json`.

Para login no portal, o programa abre o Microsoft Edge instalado no Windows.

## Formatos aceitos

- Excel: `.xlsx` e `.xlsm`
- Texto: `.csv` e `.tsv`

Arquivos `.xls` antigos devem ser salvos como `.xlsx` antes da importação.

Cabeçalhos reconhecidos incluem `Número NFS-e`, `NFS-e`, `Número da NFS-e`, `Data de emissão`, `Chave de acesso` e `Município`. A chave e o município são opcionais; número e data de emissão são obrigatórios.

As notas são agrupadas automaticamente em consultas de até 30 dias. Depois de cada consulta, o programa confere os números retornados com a planilha: arquivos encontrados são marcados como **Concluído** e notas ausentes ficam como **Pendente**.

## Pastas e tempos

A tela **Configurações** permite escolher a pasta dos downloads e alterar os tempos máximos de espera. Por padrão:

- XML: `downloads/xml`
- PDF: `downloads/pdf`
- Histórico: banco local na pasta `database`

## Segurança e comportamento

- A autenticação ocorre diretamente no Portal Nacional, no navegador visível.
- Arquivos existentes são preservados, salvo quando a opção de substituição é marcada.
- Erros em uma nota não interrompem as demais notas da fila.
- A fila pode ser cancelada pela tela Downloads.

## Fluxo ponta a ponta

O fluxo operacional completo, incluindo login, backend Terminal, inputs, SAP,
lotes, agenda, checklists, PDFs e NFS-e, esta documentado em
`docs/FLUXO_PRINCIPAL_PONTA_A_PONTA.md`.

## Evolucao ERP

O Expedire passa a evoluir como plataforma de gestao empresarial multiempresa e
multifilial. O plano de modulos, dependencias e primeira fatia implementavel esta
documentado em `docs/EXPEDIRE_ERP_ROADMAP.md`.

## Testes

```powershell
.\scripts\run-tests.ps1
.\scripts\run-tests.ps1 -All
.\scripts\run-slow-tests.ps1
```

## Scripts manuais

Probes de desenvolvimento ficam em `scripts/manual/` e não fazem parte da suíte automatizada.
