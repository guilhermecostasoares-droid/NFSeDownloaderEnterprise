# Scripts

## Qualidade

Execute a partir da raiz do projeto:

```powershell
.\scripts\run-lint.ps1
.\scripts\run-tests.ps1
.\scripts\run-slow-tests.ps1
```

`run-tests.ps1` executa a suite rapida por padrao. Use `-All` para incluir
os testes lentos/integrados. `run-lint.ps1` tambem executa
`scripts/check_encoding.py`, que valida UTF-8 e sequencias comuns de mojibake.

## manual/

Probes interativos para validar integracoes durante o desenvolvimento.

Execute a partir da raiz do projeto:

```powershell
python scripts/manual/probe_container.py
python scripts/manual/probe_database.py
```

Estes arquivos **nao** substituem a suite em `tests/`.
