# RMV - TAX Soluções — Tax Return (worksheet federal + MA)

Aplicação de preparação (*tax return worksheet*) para pessoa física (EUA), com suporte aos
anos fiscais **2021, 2022, 2023, 2024 e 2025**. Gera uma **cópia simulada** do
Form 1040 (marcada como *SIMULATION — NOT FOR FILING*).

> ⚠️ **Preparação manual apenas.** O sistema não transmite ao IRS nem ao Massachusetts DOR.
> O resultado deve ser revisado e transcrito nos formulários oficiais. A camada MA
> atual é somente residente de ano inteiro com W-2; part-year/nonresident e casos
> não modelados são bloqueados.

## Estrutura

```
tax_engine/
  years/            # parâmetros fiscais por ano (JSON versionado): brackets, deduções, CTC
  calculator.py     # motor de cálculo (Decimal, dólares inteiros)
  config.py         # carrega e valida os anos suportados
  forms/form1040.py # renderiza cópia simulada do 1040 em HTML (imprimível/PDF)
app/
  main.py           # API FastAPI + rotas de formulário + serve o wizard
  db.py             # persistência local em SQLite (data/returns.db) — SEM login
  static/           # wizard web (HTML/CSS/JS): entrevista guiada em 5 passos
demo.py             # gera exemplos em output/1040_<ano>.html
tests/              # cobertura por ano e por regra (pytest)
```

## Uso

### App web (wizard + persistência)

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000
# abra http://localhost:8000
```

O wizard guia em 5 passos (básico → rendimentos → deduções → dependentes →
resultado), salva declarações localmente e gera a cópia simulada do 1040
("Ver / Imprimir 1040" → Ctrl+P → *Salvar como PDF*).

> Sem autenticação neste protótipo — as declarações ficam em `data/returns.db`.

### Linha de comando

```bash
python3 demo.py           # gera exemplos de todos os anos em output/
python3 demo.py 2024      # apenas 2024
python3 -m pytest -q      # testes
```

## API (principais rotas)

| Método | Rota | Descrição |
|---|---|---|
| GET | `/api/years` | anos suportados |
| POST | `/api/compute` | calcula (sem salvar) |
| POST | `/api/validate` | revisão pré-impressão sem salvar |
| POST | `/api/returns` | calcula e salva |
| GET | `/api/returns` | lista salvas |
| GET/DELETE | `/api/returns/{id}` | obter / excluir |
| GET | `/form/{id}` | cópia simulada do 1040 (HTML) |
| POST | `/form/preview` | pré-visualização do 1040 sem salvar |
| GET | `/packet/{id}` | pacote de rascunho completo (1040 + schedules) |
| POST | `/packet/preview` | pré-visualização do pacote completo |

`/api/compute` também retorna a lista de **schedules exigidos** pelos dados.
Quando `state` é `MA`, a resposta contém `state` e `late_return` separados do
federal. As multas/juros são apenas estimativas de planejamento.
O campo `validation` informa se os totais reconciliam, quais avisos exigem
revisão e se o pacote pode seguir para impressão.

Exemplo MA W-2:

```bash
curl -s -X POST http://localhost:8765/api/compute \
  -H 'Content-Type: application/json' \
  -d '{"year":2024,"filing_status":"single","state":"MA","ma_residency":"resident","wages":50000,"federal_withheld":6000,"ma_withheld":3000,"return_filing_date":"2026-08-18"}'
```

## Anexos / Schedules gerados

O pacote de rascunho (**"copiar para o formulário oficial do IRS"**) inclui o
Form 1040 e, automaticamente, os schedules aplicáveis:

| Schedule | Gatilho |
|---|---|
| **Schedule 1** | ajustes above-the-line ou seguro-desemprego |
| **Schedule B** | juros + dividendos > $1.500 |
| **Schedule A** | quando a itemização supera a dedução padrão |
| **Schedule 8812** | filhos qualificados ou outros dependentes (CTC) |

Uma página de rosto lista o conteúdo do pacote e os documentos-fonte que você
deve reunir por fora (W-2, 1099s). Tudo com marca-d'água **DRAFT — NOT FOR FILING**.

## Como calcula (escopo do protótipo)

- Rendimentos: salário (W-2), juros (1099-INT), dividendos ordinários (1099-DIV),
  seguro-desemprego (1099-G).
- Ajustes above-the-line (Schedule 1) reduzem o AGI.
- Dedução: maior entre **standard deduction** (com adicional 65+/cego) e
  **itemização (Schedule A)** — SALT limitado a $10k, médicas acima de 7,5% do AGI,
  juros de hipoteca, doações.
- Imposto: tabela progressiva por *filing status* e ano.
- Créditos: **Child Tax Credit** + *Credit for Other Dependents* (com phaseout).
- Resultado: refund ou amount owed vs. retenções/pagamentos.

## Adicionar um novo ano

Basta criar `tax_engine/years/<ano>.json` com os parâmetros oficiais daquele ano —
nenhuma mudança de código é necessária.

## Roadmap (próximas fases)

1. ✅ Itemização (Schedule A) e ajustes above-the-line.
2. ✅ Wizard web (entrevista guiada) + persistência local.
3. **EITC** e créditos adicionais (exige tabelas de lookup completas por ano).
4. Login / múltiplos usuários (adiado a pedido).
5. Form 1/1-NR-PY, Schedule HC, créditos e regras estaduais completas de MA.
6. Segurança de produção, autenticação, backup e revisão fiscal profissional.
7. E-file IRS/DOR somente em projeto separado, com autorização, schemas, business rules e testes oficiais.
```
