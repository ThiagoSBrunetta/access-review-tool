# Access Review Tool

**In 10 seconds:** you hand over a system's user list and the tool hands
back who is a risk right now — former employees still active, ownerless
accounts, forgotten privilege — with severity and an auditor action.

```mermaid
flowchart LR
    A["📋 Your spreadsheet<br/>just as it is"] --> B["🔎 5 audit rules<br/>owner · termination · privilege<br/>dormancy · approver"]
    B --> C["🚨 Findings report<br/>severity + auditor action"]
```

```text
📋 Your spreadsheet  →  🔎 5 audit rules  →  🚨 Findings report
```

> All data in this repository is fictional and was created for study and
> portfolio purposes. No real account, person, or company is represented.

## Attach your spreadsheet just as it is

No need to clean it up first. The tool auto-detects:

- **Delimiter:** comma, semicolon, tab, or pipe
- **Encoding:** UTF-8 or latin-1 (older Excel exports)
- **Headers in Portuguese or English:** `Usuário`, `login`, `Gestor`,
  `manager`, `Perfil`, `access_level`, `Último Acesso`, `last_login`…
- **Date formats:** `YYYY-MM-DD`, `DD/MM/YYYY`, `DD-MM-YYYY`
- **Excel:** `.xlsx` directly when `openpyxl` is installed
  (`pip install openpyxl`); without it, the tool explains and asks for CSV

The report shows the **detected column mapping** and a section of
**spreadsheet improvements**: missing columns, duplicate rows and users,
empty fields, invalid or future dates, unknown statuses, a manager equal
to the user, e-mail instead of a login, and inconsistent spacing/case —
each with a practical fix. If an important column is missing, the related
rule is paused with a warning instead of breaking or flagging everyone.

**Privacy:** everything runs locally, on your PC or in your browser. No
data leaves the machine; nothing is sent to any server.

Try the messy sample spreadsheet (semicolons, Portuguese headers, a
duplicate, an invalid date, and a hidden critical finding):

```bash
python3 access_review.py examples/planilha-baguncada.csv \
  --reference-date 2026-12-22 \
  --output-html my_report.html
```

Or open [`docs/index.html`](docs/index.html) in the browser and click
**“Anexar minha planilha”** (attach my spreadsheet) — drag and drop works too.

## Who is this for

- **A GRC analyst or junior auditor** running the quarterly access review
  that SOC 2 CC6 calls for: instead of checking accounts one by one in a
  spreadsheet for hours, run the tool and get a ready report with
  consistent criteria and organized evidence.
- **A small company with no security team:** export the system's users,
  run the tool, and find active former employees, generic accounts, and
  forgotten privilege before they become an incident.

## Quick questions

### How does it work?

1. Export the system's user list as CSV or XLSX.
2. Attach the spreadsheet in the browser demo (CSV) or run the Python
   version (CSV or XLSX).
3. Get findings by severity, a recommended action for each account, and
   improvements for the spreadsheet itself.

### How many rows can it handle?

There is no hard row limit; the practical limit is computer memory and,
in the demo, rendering many findings on screen. Benchmark on
2026-12-22 with a fictional 14-column CSV, about 4% of accounts flagged,
median of 3 runs, including HTML, Markdown, and CSV report generation:

| Rows | Python (reports generated) | Demo JS core† |
| ---: | ---: | ---: |
| 1,000 | 0.25s | 0.06s |
| 10,000 | 1.27s | 0.58s |
| 50,000 | 5.62s | 2.69s |

† The JavaScript core was measured in Node, running parsing, column
mapping, rules, data-quality checks, and in-memory HTML generation. No
headless browser was available to measure page painting, so the
conservative recommendation for the demo is **up to 10,000 rows**. Above
that — or if nearly every account is flagged and the list becomes heavy
— split by system or department, or use the Python version, tested here
up to 50,000 rows. Times vary by computer.

### Why not paste the spreadsheet into an AI?

- **Privacy:** here, names, logins, and managers never leave the PC.
  Pasting the list into an AI can expose employee data to that service.
- **Fixed, repeatable rules:** the same spreadsheet produces the same
  result, which can be checked later. An AI may answer differently
  between attempts or invent a detail.
- **Audit evidence:** documented criteria, open code, and automated
  tests support a SOC 2 CC6 review better than a loose chat answer.
- **Speed and cost at scale:** thousands of rows are checked at once,
  with no copy-and-paste chunks or context-window limits.

AI is still useful afterwards: interpreting an anonymized summary,
explaining a rule, or helping draft an action plan. It does not replace
the control that produces the evidence.

### What does the tool not do?

It does not access the company's system, does not block or change any
account by itself, and does not replace human review. It shows where to
look first; the decision and execution remain with the accountable
person.

## Guided example: the critical finding

Run it on the sample data and open the visual report:

```bash
python3 access_review.py data/sample_users.csv \
  --reference-date 2026-12-22 \
  --output-html examples/sample_report.html
```

In the 42 fictional accounts, the first card in the report is the
**critical** finding: `diego.rocha`, terminated in September, with a
login in November. A login after termination is a possible incident
until proven otherwise — exactly the kind of account a manual review
misses and the tool puts at the top, in red. Sample summary: **1
critical, 4 high, 1 medium, 2 to confirm, and 34 clean**.

## The problem

During an access review, an auditor receives a list of accounts and must
answer simple but decisive questions:

- Does this account have an owner?
- Who approved this access?
- Does this person still work here?
- Does the privilege have a justification and an end date?
- If the account is dormant, should it exist at all?

A written policy is not evidence. Evidence is the real account list
checked against clear rules — that is what this tool does.

## The rules

The rules were designed from practical experience in auditing, internal
controls, and operations leadership.

### 1. Dormant account

An account with no login for more than 90 days is not, by itself, a
finding: it depends on the system. It becomes an item to **confirm**
with the manager. Combined with privilege or a missing approving
manager, it becomes a finding.

> “If it is sitting idle, something is going on: either the person does
> not even know they have access, or it is not part of their job.”

### 2. Generic account

A generic or shared account with no individual owner is a **high**
finding.

> “A generic account is never acceptable. An account must have an owner.”

Without an owner, there is no accountability and no reliable audit trail.

### 3. Termination

A login after the termination date is **critical**: a possible incident
until proven otherwise.

A former employee whose access is still active, even with no login after
leaving, is a **high** finding:

> “That is luck on the company's side, and a company should not play
> with luck; it needs processes that are well designed, functional, and
> tested.”

### 4. Privilege

Privileged access requires a justification for the grant and an approver.

- **Temporary** privilege — testing a new area, a project, or vacation
  coverage — requires a start date and an end date. Expired and not
  revoked is a finding.
- **Routine** privilege — permanent for the role — requires periodic
  review.

> “The access and the grant both need a justification… it is still a
> risk, and there must be a day it starts and a day it ends.”

### 5. No approving manager

This is a **combined** finding. Alone, it is a warning sign to confirm
who granted the access. Combined with privilege, dormancy, a generic
account, or a former employee, it becomes a finding.

> “A combined finding — imagine how much was granted with no filter.”

## Connection to SOC 2 CC6

This project practices, at a small scale, the reasoning behind the
SOC 2 **CC6 — Logical and Physical Access Controls** criterion:
restrict access to those who need it, approve grants, review
periodically, and remove access when it is no longer necessary.

It is not a certified audit tool. It is a practical exercise in turning
a control criterion into a verifiable rule and evidence.

## How to run

Requires Python 3.10 or newer. CSV needs no dependencies; `.xlsx` uses
the optional `openpyxl` library (`pip install openpyxl`).

```bash
python3 access_review.py data/sample_users.csv \
  --reference-date 2026-12-22 \
  --output-html examples/sample_report.html \
  --output-md examples/sample_report.md \
  --output-csv examples/sample_findings.csv
```

Expected terminal output:

```text
Resumo: 42 contas | Crítico 1 | Alto 4 | Médio 1 | Confirmar 2 | Sem sinalização 34
```

The full sample report is in
[`examples/sample_report.md`](examples/sample_report.md), and the
findings CSV is in
[`examples/sample_findings.csv`](examples/sample_findings.csv).

## Tests

```bash
python3 -m unittest discover -s tests -v
```

The tests cover every rule and severity, including a check that the
42-account fictional dataset produces 1 critical, 4 high, 1 medium,
2 items to confirm, and 34 accounts with no flag.

## Input spreadsheet format

The names below are the internal fields; your spreadsheet may use the
Portuguese or English aliases described above. Reference table:

| Column | Meaning |
| --- | --- |
| `username` | Account login |
| `name` | Display name of the person or account |
| `account_owner` | Individual owner accountable for the account |
| `department` | Department |
| `employment_status` | `Ativo` (active) or `Desligado` (terminated) |
| `approving_manager` | Manager who approved the access |
| `access_level` | `Padrao` (standard) or `Privilegiado` (privileged) |
| `privilege_justification` | Justification for the privilege grant |
| `privilege_type` | `Rotina` (routine) or `Temporário` (temporary) |
| `privilege_start` | Privilege start date (`YYYY-MM-DD`) |
| `privilege_end` | Temporary privilege end date |
| `privilege_last_review` | Last review of routine privilege |
| `last_login` | Last login (`YYYY-MM-DD`) |
| `termination_date` | Termination date, when applicable |

## Structure

```text
access-review-tool/
├── access_review.py          # main tool
├── data/
│   └── sample_users.csv      # 42 fictional accounts
├── examples/
│   ├── sample_report.html    # generated visual report
│   ├── sample_report.md      # generated text report
│   ├── sample_findings.csv   # generated findings
│   └── planilha-baguncada.csv # generic sample to test attaching
├── docs/
│   └── index.html            # visual demo with spreadsheet attach
├── tests/
│   └── test_access_review.py # rule tests
├── README.md
└── README.en.md
```

## About the author

Thiago Samuel Brunetta — background in auditing, internal controls, and
operations leadership, with a degree in Systems Analysis and Development
and an MBA in Security Services Management. In structured preparation in
SOC 2 and ISO 27001, and studying English for auditing.
