#!/usr/bin/env python3
"""
Access Review Tool — revisão de acessos com regras de auditoria.

A ferramenta lê um CSV exportado de um sistema, aplica regras de revisão
de acessos (SOC 2 CC6) e gera um relatório de achados com severidade e
ação recomendada para o auditor.

Somente biblioteca padrão do Python. Dados de exemplo são fictícios.
"""

from __future__ import annotations

import argparse
import csv
import html
import io
import re
import unicodedata
from collections import Counter
from dataclasses import dataclass, field
from datetime import date, datetime
from pathlib import Path


# Ordem de gravidade usada para resumir cada conta pela pior severidade.
SEVERITY_ORDER = {
    "Confirmar": 1,
    "Médio": 2,
    "Alto": 3,
    "Crítico": 4,
}

# Nomes de usuário que, por si só, indicam conta genérica/compartilhada.
GENERIC_USERNAMES = {"admin", "administrator", "root", "suporte", "support"}

DORMANT_DAYS = 90
ROUTINE_REVIEW_DAYS = 90

# Campos internos (canônicos) que as regras entendem. A planilha da pessoa
# pode chamar cada um de vários jeitos, em português ou inglês: os aliases
# abaixo fazem a tradução automática na leitura.
CANONICAL_FIELDS = [
    "username", "name", "account_owner", "department",
    "employment_status", "approving_manager", "access_level",
    "privilege_justification", "privilege_type", "privilege_start",
    "privilege_end", "privilege_last_review", "last_login",
    "termination_date",
]

FIELD_LABELS = {
    "username": "Usuário/login",
    "name": "Nome",
    "account_owner": "Dono da conta",
    "department": "Departamento",
    "employment_status": "Status (ativo/desligado)",
    "approving_manager": "Gestor aprovador",
    "access_level": "Nível/perfil de acesso",
    "privilege_justification": "Justificativa do privilégio",
    "privilege_type": "Tipo de privilégio",
    "privilege_start": "Início do privilégio",
    "privilege_end": "Conclusão do privilégio",
    "privilege_last_review": "Última revisão do privilégio",
    "last_login": "Último login/acesso",
    "termination_date": "Data de desligamento",
}

# Aliases já normalizados (minúsculas, sem acento, só letras/números/espaço).
COLUMN_ALIASES = {
    "username": {"username", "user", "usuario", "login", "conta",
                 "account", "user name", "nome de usuario", "id usuario",
                 "matricula", "usuario login", "login usuario"},
    "name": {"name", "nome", "nome completo", "full name", "colaborador",
             "funcionario", "employee", "pessoa"},
    "account_owner": {"account owner", "owner", "dono", "dono da conta",
                      "responsavel", "titular", "dono conta"},
    "department": {"department", "departamento", "setor", "area", "dept",
                   "depto", "centro de custo"},
    "employment_status": {"employment status", "status", "situacao",
                          "status emprego", "vinculo", "status do usuario",
                          "ativo desligado"},
    "approving_manager": {"approving manager", "manager", "gestor",
                          "aprovador", "gestor aprovador", "lider",
                          "supervisor", "chefe", "gestor responsavel"},
    "access_level": {"access level", "nivel", "perfil", "nivel de acesso",
                     "perfil de acesso", "tipo de acesso", "permissao",
                     "nivel acesso", "perfil acesso"},
    "privilege_justification": {"privilege justification", "justificativa",
                                "fundamento", "justification", "motivo",
                                "justificativa privilegio"},
    "privilege_type": {"privilege type", "tipo de privilegio",
                       "tipo privilegio"},
    "privilege_start": {"privilege start", "inicio do privilegio",
                        "data inicio", "inicio", "inicio privilegio"},
    "privilege_end": {"privilege end", "conclusao do privilegio",
                      "fim do privilegio", "data fim", "termino",
                      "validade", "fim privilegio", "data conclusao"},
    "privilege_last_review": {"privilege last review", "ultima revisao",
                              "last review", "revisao do privilegio",
                              "data revisao"},
    "last_login": {"last login", "ultimo login", "ultimo acesso",
                   "last access", "data ultimo login",
                   "data do ultimo acesso"},
    "termination_date": {"termination date", "desligamento",
                         "data de desligamento", "data desligamento",
                         "data saida", "demissao", "data demissao"},
}

# Colunas cuja ausência limita alguma regra (avisa, mas não quebra).
IMPORTANT_FIELDS = [
    "username", "account_owner", "employment_status",
    "approving_manager", "access_level", "last_login",
]

DATE_FIELDS = [
    "privilege_start", "privilege_end", "privilege_last_review",
    "last_login", "termination_date",
]

KNOWN_STATUSES = {
    "ativo", "active", "desligado", "demitido", "inativo", "terminated",
    "inactive", "encerrado", "afastado", "ferias", "licenca",
}

TERMINATED_STATUSES = {
    "desligado", "demitido", "inativo", "terminated", "inactive",
    "encerrado",
}

PRIVILEGED_WORDS = (
    "privileg", "admin", "administrador", "root", "superuser",
    "elevado", "total",
)


@dataclass
class Finding:
    """Um achado individual encontrado em uma conta."""

    rule: str
    severity: str
    description: str
    action: str


@dataclass
class AccountResult:
    """Resultado da revisão de uma conta."""

    username: str
    name: str
    department: str
    findings: list[Finding] = field(default_factory=list)

    @property
    def severity(self) -> str:
        """Severidade final da conta: a maior entre os achados."""
        if not self.findings:
            return "—"
        return max(
            (finding.severity for finding in self.findings),
            key=lambda severity: SEVERITY_ORDER[severity],
        )


@dataclass
class QualityIssue:
    """Um ponto de melhoria da própria planilha (qualidade dos dados)."""

    severity: str  # Alto, Médio ou Baixo — severidade da qualidade
    title: str
    detail: str
    suggestion: str


@dataclass
class LoadResult:
    """Planilha lida: linhas já traduzidas + como foi o mapeamento."""

    rows: list[dict[str, str]]
    headers: list[str]
    mapping: dict[str, str | None]  # cabeçalho original -> campo interno
    raw_rows: list[list[str]] = field(default_factory=list)
    delimiter: str = ","
    encoding: str = "utf-8"
    source_format: str = "CSV"

    @property
    def present_fields(self) -> set[str]:
        return {f for f in self.mapping.values() if f}


def normalize_text(value: str | None) -> str:
    """Minúsculas, sem acento e só com letras/números/espaço."""
    text = unicodedata.normalize("NFKD", clean(value).lower())
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    return re.sub(r"[^a-z0-9]+", " ", text).strip()


DATE_FORMATS = (
    "%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y",
    "%Y/%m/%d", "%d/%m/%y", "%Y-%m-%d %H:%M:%S", "%d/%m/%Y %H:%M",
)


def parse_date(value: str | None) -> date | None:
    """Converte data em formatos comuns; vazio/inválida vira None.

    Aceita AAAA-MM-DD, DD/MM/AAAA, DD-MM-AAAA, DD.MM.AAAA e com hora.
    Data inválida não quebra a revisão: ela é apontada na seção de
    qualidade da planilha.
    """
    value = (value or "").strip()
    if not value:
        return None
    # Corta a parte da hora quando vem "2026-12-22T10:30:00".
    candidate = value.replace("T", " ").strip()
    for fmt in DATE_FORMATS:
        try:
            return datetime.strptime(candidate, fmt).date()
        except ValueError:
            continue
    try:
        return date.fromisoformat(candidate[:10])
    except ValueError:
        return None


def present_fields(row: dict[str, str]) -> set[str] | None:
    """Campos que existiam na planilha; None = assumir todos (testes)."""
    raw = row.get("_present_fields")
    if raw is None:
        return None
    return {f for f in raw.split(",") if f}


def clean(value: str | None) -> str:
    """Remove espaços das pontas e trata None como texto vazio."""
    return (value or "").strip()


def is_privileged(row: dict[str, str]) -> bool:
    level = normalize_text(row.get("access_level"))
    return any(word in level for word in PRIVILEGED_WORDS)


def is_terminated(row: dict[str, str]) -> bool:
    status = normalize_text(row.get("employment_status"))
    if status in TERMINATED_STATUSES:
        return True
    # Sem coluna de status, a data de desligamento preenchida já conta.
    fields = present_fields(row)
    if fields is not None and "employment_status" not in fields:
        return bool(clean(row.get("termination_date")))
    return False


def is_generic_account(row: dict[str, str]) -> bool:
    """Conta genérica é conta sem dono individual identificado."""
    username = clean(row.get("username")).lower()
    owner = clean(row.get("account_owner"))
    name = clean(row.get("name")).lower()
    fields = present_fields(row)
    # Se a planilha nem tem coluna de dono, não condenamos todo mundo:
    # a ausência vira aviso de qualidade e só o nome genérico sinaliza.
    owner_missing_counts = fields is None or "account_owner" in fields
    return (
        (owner_missing_counts and not owner)
        or username in GENERIC_USERNAMES
        or "compartilhada" in name
        or "shared" in name
    )


def review_account(row: dict[str, str], reference_date: date) -> AccountResult:
    """Aplica as cinco regras de revisão a uma conta."""
    result = AccountResult(
        username=clean(row.get("username")),
        name=clean(row.get("name")),
        department=clean(row.get("department")),
    )

    manager = clean(row.get("approving_manager"))
    privileged = is_privileged(row)
    terminated = is_terminated(row)
    generic = is_generic_account(row)
    last_login = parse_date(row.get("last_login"))
    termination_date = parse_date(row.get("termination_date"))
    days_without_login = (
        (reference_date - last_login).days if last_login else None
    )
    dormant = days_without_login is not None and days_without_login > DORMANT_DAYS

    # Regra 2 — Conta genérica nunca é aceita: conta precisa ter dono.
    if generic:
        result.findings.append(
            Finding(
                rule="Conta genérica",
                severity="Alto",
                description=(
                    "Conta genérica/compartilhada sem dono individual — "
                    "nunca aceita; conta precisa ter dono."
                ),
                action="Bloquear ou vincular a uma pessoa dona responsável.",
            )
        )

    # Regra 3 — Desligamento: login depois da saída é crítico; acesso
    # ativo sem login continua sendo achado alto, porque empresa não
    # deve brincar com a sorte.
    if terminated:
        if last_login and termination_date and last_login > termination_date:
            result.findings.append(
                Finding(
                    rule="Login após desligamento",
                    severity="Crítico",
                    description=(
                        "Login após desligamento — possível incidente até "
                        "provar o contrário."
                    ),
                    action=(
                        "Bloquear já, preservar logs e investigar como "
                        "possível incidente."
                    ),
                )
            )
        else:
            result.findings.append(
                Finding(
                    rule="Ex-funcionário com acesso ativo",
                    severity="Alto",
                    description=(
                        "Ex-funcionário com acesso ativo, sem login após a "
                        "saída. É a sorte para o lado da empresa, e empresa "
                        "não deve brincar com a sorte; deve ter processos "
                        "bem desenhados, funcionais e testados."
                    ),
                    action="Bloquear já e testar o processo de desligamento.",
                )
            )

    # Regra 4 — Privilégio exige fundamento e aprovador. Temporário
    # exige início e conclusão; rotina exige revisão periódica.
    if privileged:
        justification = clean(row.get("privilege_justification"))
        privilege_type = clean(row.get("privilege_type"))
        privilege_start = parse_date(row.get("privilege_start"))
        privilege_end = parse_date(row.get("privilege_end"))
        last_review = parse_date(row.get("privilege_last_review")) or privilege_start

        if not justification:
            result.findings.append(
                Finding(
                    rule="Privilégio sem fundamento",
                    severity="Alto",
                    description="Acesso privilegiado sem fundamento da liberação.",
                    action=(
                        "Justificar com fundamento e aprovador, reduzir ou "
                        "revogar."
                    ),
                )
            )

        if privilege_type.lower().startswith("tempor"):
            if not privilege_start or not privilege_end:
                result.findings.append(
                    Finding(
                        rule="Privilégio temporário sem prazo completo",
                        severity="Médio",
                        description=(
                            "Privilégio temporário sem data de início e/ou "
                            "de conclusão. Precisa existir o dia que começou "
                            "e o dia que vai concluir esse acesso."
                        ),
                        action="Definir início e conclusão ou revogar o acesso.",
                    )
                )
            elif privilege_end < reference_date:
                result.findings.append(
                    Finding(
                        rule="Privilégio temporário vencido",
                        severity="Alto",
                        description=(
                            "Privilégio temporário vencido e ainda não "
                            "revogado."
                        ),
                        action="Revogar já ou aprovar uma nova liberação com prazo.",
                    )
                )
        elif privilege_type.lower().startswith("rotina"):
            if (
                last_review
                and (reference_date - last_review).days > ROUTINE_REVIEW_DAYS
            ):
                result.findings.append(
                    Finding(
                        rule="Revisão de privilégio vencida",
                        severity="Médio",
                        description=(
                            "Privilégio de rotina sem revisão periódica "
                            f"há mais de {ROUTINE_REVIEW_DAYS} dias."
                        ),
                        action=(
                            "Gestor revisa a necessidade e registra a "
                            "revisão ou revoga."
                        ),
                    )
                )
        elif justification:
            # Há fundamento, mas não sabemos se é rotina ou temporário.
            result.findings.append(
                Finding(
                    rule="Tipo de privilégio não informado",
                    severity="Médio",
                    description=(
                        "Privilégio sem tipo informado (rotina ou "
                        "temporário), o que impede aplicar prazo ou revisão."
                    ),
                    action="Classificar o privilégio e aplicar prazo ou revisão.",
                )
            )

    # Regra 1 — Conta dormente sozinha não é achado: depende do sistema.
    # Combinada com privilégio ou ausência de gestor, vira achado.
    if dormant and not terminated:
        if privileged and not manager:
            severity = "Alto"
            description = (
                f"Conta dormente há {days_without_login} dias, privilegiada "
                "e sem gestor aprovador."
            )
            action = "Gestor confirma necessidade por escrito ou revogar."
        elif privileged or not manager:
            severity = "Médio"
            combination = "privilegiada" if privileged else "sem gestor aprovador"
            description = (
                f"Conta dormente há {days_without_login} dias combinada "
                f"com conta {combination}."
            )
            action = "Gestor confirma necessidade por escrito ou revogar."
        else:
            severity = "Confirmar"
            description = (
                f"Conta dormente há {days_without_login} dias — confirmar "
                "necessidade com o gestor. Se está parada, ou a pessoa nem "
                "sabe que tem acesso ou não faz parte do trabalho dela."
            )
            action = "Confirmar necessidade/filtro com o gestor."

        result.findings.append(
            Finding(
                rule="Conta dormente",
                severity=severity,
                description=description,
                action=action,
            )
        )

    # Regra 5 — Sem gestor aprovador é achado combinado. Sozinho, é
    # sinal de alerta; combinado, eleva a conta a achado. Se a planilha
    # não tem a coluna de gestor, a regra é pausada e vira aviso de
    # qualidade, em vez de sinalizar todas as contas.
    fields = present_fields(row)
    manager_column_present = fields is None or "approving_manager" in fields
    if not manager and manager_column_present:
        combined = generic or terminated or privileged or dormant
        if combined:
            result.findings.append(
                Finding(
                    rule="Sem gestor aprovador (combinado)",
                    severity="Médio",
                    description=(
                        "Sem gestor aprovador em conta com outro sinal de "
                        "risco — imagine quanta coisa sem filtro foi liberada."
                    ),
                    action=(
                        "Identificar quem liberou e confirmar necessidade "
                        "por escrito."
                    ),
                )
            )
        else:
            result.findings.append(
                Finding(
                    rule="Sem gestor aprovador",
                    severity="Confirmar",
                    description=(
                        "Sem gestor aprovador — sinal de alerta. Imagine "
                        "quanta coisa sem filtro foi liberada."
                    ),
                    action="Confirmar quem liberou e quem aprova a necessidade.",
                )
            )

    return result



def map_headers(headers: list[str]) -> dict[str, str | None]:
    """Traduz cabeçalhos da planilha (PT/EN) para os campos internos."""
    alias_to_field = {}
    for field_name, aliases in COLUMN_ALIASES.items():
        alias_to_field[normalize_text(field_name)] = field_name
        for alias in aliases:
            alias_to_field[normalize_text(alias)] = field_name
    mapping: dict[str, str | None] = {}
    used: set[str] = set()
    for header in headers:
        field_name = alias_to_field.get(normalize_text(header))
        if field_name in used:
            field_name = None  # coluna repetida: fica como não mapeada
        if field_name:
            used.add(field_name)
        mapping[header] = field_name
    return mapping


def _cell_text(value) -> str:
    """Valor de célula (CSV ou Excel) como texto simples."""
    if value is None:
        return ""
    if isinstance(value, datetime):
        return value.date().isoformat()
    if isinstance(value, date):
        return value.isoformat()
    return str(value)


def _rows_from_grid(
    grid: list[list[str]], delimiter: str, encoding: str, fmt: str
) -> LoadResult:
    """Monta o LoadResult a partir de uma grade de textos."""
    grid = [row for row in grid if any(clean(c) for c in row)]
    if not grid:
        return LoadResult([], [], {}, [], delimiter, encoding, fmt)
    headers = [clean(h) or f"coluna_{i + 1}" for i, h in enumerate(grid[0])]
    mapping = map_headers(headers)
    present = {f for f in mapping.values() if f}
    rows: list[dict[str, str]] = []
    raw_rows: list[list[str]] = []
    for raw in grid[1:]:
        raw_rows.append(list(raw))
        row = {f: "" for f in CANONICAL_FIELDS}
        for header, value in zip(headers, raw):
            field_name = mapping.get(header)
            if field_name:
                row[field_name] = clean(value)
        # Sem coluna de usuário, o nome identifica a conta; sem nenhum
        # dos dois, numeramos a linha para o relatório não ficar cego.
        if not row["username"]:
            row["username"] = row["name"] or f"linha_{len(rows) + 2}"
        row["_present_fields"] = ",".join(sorted(present))
        rows.append(row)
    return LoadResult(rows, headers, mapping, raw_rows, delimiter,
                      encoding, fmt)


def _decode(data: bytes) -> tuple[str, str]:
    """Decodifica tentando UTF-8 e caindo para latin-1 (Excel antigo)."""
    for encoding in ("utf-8-sig", "utf-8"):
        try:
            return data.decode(encoding), encoding
        except UnicodeDecodeError:
            continue
    return data.decode("latin-1"), "latin-1"


def _sniff_delimiter(text: str) -> str:
    """Descobre o separador: vírgula, ponto e vírgula, tab ou barra."""
    sample = "\n".join(text.splitlines()[:5])
    try:
        return csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
    except csv.Error:
        first = sample.splitlines()[0] if sample else ""
        counts = {d: first.count(d) for d in ",;\t|"}
        best = max(counts, key=counts.get)
        return best if counts[best] else ","


def load_spreadsheet(path: Path) -> LoadResult:
    """Lê a planilha do jeito que ela está: CSV genérico ou .xlsx.

    CSV aceita separadores variados, UTF-8 ou latin-1 e cabeçalhos em
    português ou inglês. XLSX usa openpyxl se estiver instalado; sem a
    biblioteca, a mensagem explica como resolver em vez de quebrar.
    """
    suffix = path.suffix.lower()
    if suffix in {".xlsx", ".xlsm"}:
        try:
            from openpyxl import load_workbook
        except ImportError as exc:
            raise SystemExit(
                "Para ler .xlsx é preciso a biblioteca openpyxl. "
                "Instale com: pip install openpyxl — ou salve a "
                "planilha como CSV e rode de novo."
            ) from exc
        workbook = load_workbook(path, read_only=True, data_only=True)
        sheet = workbook.active
        grid = [
            [_cell_text(cell) for cell in row]
            for row in sheet.iter_rows(values_only=True)
        ]
        return _rows_from_grid(grid, "", "xlsx", "XLSX")
    if suffix == ".xls":
        raise SystemExit(
            "Arquivo .xls antigo não é lido direto. Salve como .xlsx "
            "ou CSV no Excel e rode de novo."
        )
    text, encoding = _decode(path.read_bytes())
    delimiter = _sniff_delimiter(text)
    grid = list(csv.reader(io.StringIO(text), delimiter=delimiter))
    return _rows_from_grid(grid, delimiter, encoding, "CSV")


def load_users(csv_path: Path) -> list[dict[str, str]]:
    """Compatibilidade: só as linhas já traduzidas da planilha."""
    return load_spreadsheet(csv_path).rows


def analyze_quality(
    loaded: LoadResult, reference_date: date
) -> list[QualityIssue]:
    """Pontos de melhoria da própria planilha, com sugestão prática."""
    issues: list[QualityIssue] = []
    present = loaded.present_fields
    rows = loaded.rows

    # Colunas essenciais/importantes faltando: regra degradada, não erro.
    for field_name in IMPORTANT_FIELDS:
        if field_name not in present:
            severity = "Alto" if field_name == "username" else "Médio"
            issues.append(QualityIssue(
                severity,
                f"Coluna faltando: {FIELD_LABELS[field_name]}",
                "A planilha não tem essa coluna, então a regra ligada a "
                "ela foi pausada ou enfraquecida nesta revisão.",
                f"Adicione uma coluna de {FIELD_LABELS[field_name].lower()} "
                "na exportação do sistema.",
            ))

    unmapped = [h for h, f in loaded.mapping.items() if not f]
    if unmapped:
        issues.append(QualityIssue(
            "Baixo",
            "Colunas não reconhecidas",
            "Não foram usadas na revisão: " + ", ".join(unmapped) + ".",
            "Renomeie para um nome conhecido (usuário, gestor, status…) "
            "ou remova se for coluna de controle interno.",
        ))

    # Linhas duplicadas (grade original, sem espaços/caixa).
    seen_rows: Counter = Counter()
    for raw in loaded.raw_rows:
        key = tuple(normalize_text(c) for c in raw)
        if any(key):
            seen_rows[key] += 1
    dup_rows = sum(n - 1 for n in seen_rows.values() if n > 1)
    if dup_rows:
        issues.append(QualityIssue(
            "Médio", "Linhas duplicadas",
            f"{dup_rows} linha(s) repetida(s) igualzinha(s) na planilha.",
            "Remova as duplicadas na origem para a conta não ser "
            "revisada duas vezes.",
        ))

    usernames = Counter(
        clean(r.get("username")).lower() for r in rows
        if clean(r.get("username"))
    )
    dup_users = [u for u, n in usernames.items() if n > 1]
    if dup_users:
        issues.append(QualityIssue(
            "Alto", "Usuário duplicado",
            "Mesmo login em mais de uma linha: "
            + ", ".join(sorted(dup_users)[:8]) + ".",
            "Mantenha uma linha por conta; se forem sistemas diferentes, "
            "adicione uma coluna de sistema para diferenciar.",
        ))

    # Campos importantes vazios, só onde a coluna existe.
    for field_name in IMPORTANT_FIELDS:
        if field_name in present and field_name != "username":
            empty = sum(1 for r in rows if not clean(r.get(field_name)))
            if empty:
                issues.append(QualityIssue(
                    "Médio" if field_name in {
                        "approving_manager", "employment_status",
                        "account_owner"} else "Baixo",
                    f"Campo vazio: {FIELD_LABELS[field_name]}",
                    f"{empty} de {len(rows)} conta(s) sem "
                    f"{FIELD_LABELS[field_name].lower()} preenchido.",
                    "Preencha na origem ou confirme com o gestor; campo "
                    "vazio vira achado ou item para confirmar.",
                ))

    # Datas inválidas e futuras.
    invalid, future = [], []
    for index, row in enumerate(rows, start=2):
        for field_name in DATE_FIELDS:
            value = clean(row.get(field_name))
            if not value:
                continue
            parsed = parse_date(value)
            if parsed is None:
                invalid.append(f"linha {index} ({FIELD_LABELS[field_name]}: "
                               f"{value})")
            elif parsed > reference_date and field_name in {
                    "last_login", "termination_date"}:
                future.append(f"linha {index} ({FIELD_LABELS[field_name]}: "
                              f"{value})")
    if invalid:
        issues.append(QualityIssue(
            "Médio", "Datas inválidas",
            "Não deu para ler: " + "; ".join(invalid[:6]) + ".",
            "Use um formato só na planilha inteira, de preferência "
            "AAAA-MM-DD ou DD/MM/AAAA.",
        ))
    if future:
        issues.append(QualityIssue(
            "Médio", "Datas no futuro",
            "Data posterior à referência: " + "; ".join(future[:6]) + ".",
            "Confira se é erro de digitação ou relógio do sistema; "
            "data futura distorce dormência e desligamento.",
        ))

    if "employment_status" in present:
        unknown = sorted({
            clean(r.get("employment_status")) for r in rows
            if clean(r.get("employment_status"))
            and normalize_text(r.get("employment_status"))
            not in KNOWN_STATUSES
        })
        if unknown:
            issues.append(QualityIssue(
                "Médio", "Status desconhecido",
                "Valores de status não reconhecidos: "
                + ", ".join(unknown[:8]) + ".",
                "Padronize para Ativo/Desligado (ou Active/Terminated) "
                "para a regra de desligamento enxergar todo mundo.",
            ))

    self_approved = [
        clean(r.get("username")) for r in rows
        if clean(r.get("approving_manager"))
        and normalize_text(r.get("approving_manager")) in {
            normalize_text(r.get("username")),
            normalize_text(r.get("name")),
        }
    ]
    if self_approved:
        issues.append(QualityIssue(
            "Médio", "Gestor igual ao próprio usuário",
            "Autoaprovação aparente em: "
            + ", ".join(self_approved[:8]) + ".",
            "Quem aprova o acesso não pode ser a própria pessoa; "
            "registre o gestor de verdade.",
        ))

    email_users = [
        clean(r.get("username")) for r in rows
        if "@" in clean(r.get("username"))
    ]
    if email_users:
        issues.append(QualityIssue(
            "Baixo", "E-mail no lugar do usuário",
            f"{len(email_users)} conta(s) identificada(s) por e-mail, "
            "ex.: " + ", ".join(email_users[:4]) + ".",
            "Se o sistema tem login próprio, exporte o login; e-mail "
            "muda e quebra a comparação entre revisões.",
        ))

    messy = 0
    for raw in loaded.raw_rows:
        for cell in raw:
            if cell != cell.strip() and clean(cell):
                messy += 1
    mixed_case = sum(
        1 for r in rows
        if clean(r.get("username"))
        and clean(r.get("username")) != clean(r.get("username")).lower()
    )
    if messy or mixed_case:
        details = []
        if messy:
            details.append(f"{messy} célula(s) com espaço sobrando")
        if mixed_case:
            details.append(f"{mixed_case} login(s) com maiúsculas")
        issues.append(QualityIssue(
            "Baixo", "Espaços/caixa inconsistentes",
            " e ".join(details).capitalize() + ".",
            "Padronize login em minúsculas e sem espaços nas pontas "
            "para a comparação entre revisões não falhar.",
        ))

    order = {"Alto": 3, "Médio": 2, "Baixo": 1}
    issues.sort(key=lambda i: order[i.severity], reverse=True)
    return issues


def review_users(
    rows: list[dict[str, str]], reference_date: date
) -> list[AccountResult]:
    """Revisa todas as contas e devolve um resultado por conta."""
    return [review_account(row, reference_date) for row in rows]


def summarize(results: list[AccountResult]) -> Counter[str]:
    """Conta quantas contas caíram em cada severidade final."""
    return Counter(result.severity for result in results)


def render_markdown(
    results: list[AccountResult],
    reference_date: date,
    loaded: LoadResult | None = None,
    quality: list[QualityIssue] | None = None,
) -> str:
    """Monta o relatório de achados em Markdown."""
    summary = summarize(results)
    flagged = [result for result in results if result.findings]
    clean_count = summary.get("—", 0)

    lines = [
        "# Relatório de revisão de acessos",
        "",
        f"Data de referência: {reference_date.isoformat()}",
        "",
        "## Resumo",
        "",
        f"- Contas analisadas: {len(results)}",
        f"- Crítico: {summary.get('Crítico', 0)}",
        f"- Alto: {summary.get('Alto', 0)}",
        f"- Médio: {summary.get('Médio', 0)}",
        f"- Confirmar: {summary.get('Confirmar', 0)}",
        f"- Sem sinalização: {clean_count}",
        "",
    ]

    if loaded is not None:
        lines.extend(["## Mapeamento de colunas detectado", ""])
        for header, field_name in loaded.mapping.items():
            target = FIELD_LABELS[field_name] if field_name else "não usada"
            lines.append(f"- `{header}` → {target}")
        lines.append("")
    if quality:
        lines.extend(["## Melhorias da própria planilha", ""])
        for issue in quality:
            lines.append(
                f"- [{issue.severity}] {issue.title}: {issue.detail} "
                f"Sugestão: {issue.suggestion}"
            )
        lines.append("")

    lines.extend(["## Achados", ""])
    if not flagged:
        lines.append("Nenhum achado ou item para confirmar.")
        lines.append("")
        return "\n".join(lines)

    # Piores severidades primeiro, como um auditor leria o relatório.
    flagged.sort(
        key=lambda result: SEVERITY_ORDER[result.severity], reverse=True
    )

    for result in flagged:
        title = result.username
        if result.name:
            title += f" — {result.name}"
        lines.extend(
            [
                f"### {title}",
                "",
                f"- Departamento: {result.department or '—'}",
                f"- Severidade final: **{result.severity}**",
            ]
        )
        for finding in result.findings:
            lines.append(
                f"- [{finding.severity}] {finding.rule}: "
                f"{finding.description} Ação: {finding.action}"
            )
        lines.append("")

    return "\n".join(lines)


# Cores de cada severidade no relatório visual.
SEVERITY_STYLE = {
    "Crítico": ("#c81e1e", "#fef2f2"),
    "Alto": ("#ea580c", "#fff7ed"),
    "Médio": ("#ca8a04", "#fefce8"),
    "Confirmar": ("#0284c7", "#f0f9ff"),
    "Sem sinalização": ("#16a34a", "#f0fdf4"),
}


def render_html(
    results: list[AccountResult],
    reference_date: date,
    loaded: LoadResult | None = None,
    quality: list[QualityIssue] | None = None,
) -> str:
    """Monta o relatório visual em HTML autocontido, sem dependências.

    A página abre direto no navegador: cartões de severidade, gráfico de
    barras em CSS e achados ordenados do pior para o menor, cada um com
    regra, justificativa e ação do auditor.
    """
    summary = summarize(results)
    total = len(results)
    flagged = sorted(
        (result for result in results if result.findings),
        key=lambda result: SEVERITY_ORDER[result.severity],
        reverse=True,
    )
    counts = [
        ("Crítico", summary.get("Crítico", 0)),
        ("Alto", summary.get("Alto", 0)),
        ("Médio", summary.get("Médio", 0)),
        ("Confirmar", summary.get("Confirmar", 0)),
        ("Sem sinalização", summary.get("—", 0)),
    ]

    cards = []
    bars = []
    for label, count in counts:
        color, background = SEVERITY_STYLE[label]
        percent = (count / total * 100) if total else 0
        cards.append(
            f'<div class="card" style="border-top:6px solid {color};'
            f'background:{background}"><span class="card-number" '
            f'style="color:{color}">{count}</span>'
            f'<span class="card-label">{html.escape(label)}</span></div>'
        )
        bars.append(
            f'<div class="bar-row"><span class="bar-label">'
            f'{html.escape(label)}</span><div class="bar-track">'
            f'<div class="bar-fill" style="width:{percent:.1f}%;'
            f'background:{color}"></div></div>'
            f'<span class="bar-count">{count}</span></div>'
        )

    finding_cards = []
    for result in flagged:
        color, background = SEVERITY_STYLE[result.severity]
        title = html.escape(result.username)
        if result.name:
            title += f" — {html.escape(result.name)}"
        items = []
        for finding in result.findings:
            f_color, _ = SEVERITY_STYLE[finding.severity]
            items.append(
                f'<li><span class="badge" style="background:{f_color}">'
                f'{html.escape(finding.severity)}</span> '
                f'<strong>{html.escape(finding.rule)}.</strong> '
                f'{html.escape(finding.description)}<br>'
                f'<span class="action">Ação do auditor: '
                f'{html.escape(finding.action)}</span></li>'
            )
        finding_cards.append(
            f'<article class="finding" style="border-left:8px solid {color};'
            f'background:{background}"><h3>{title} '
            f'<span class="badge" style="background:{color}">'
            f'{html.escape(result.severity)}</span></h3>'
            f'<p class="dept">Departamento: '
            f'{html.escape(result.department or "—")}</p>'
            f'<ul>{"".join(items)}</ul></article>'
        )
    if not finding_cards:
        finding_cards.append(
            '<p class="empty">Nenhum achado ou item para confirmar. '
            'Tudo limpo nesta revisão.</p>'
        )

    mapping_html = ""
    if loaded is not None:
        rows_html = "".join(
            f"<tr><td>{html.escape(header)}</td><td>"
            f"{html.escape(FIELD_LABELS[field_name]) if field_name else 'não usada'}"
            "</td></tr>"
            for header, field_name in loaded.mapping.items()
        )
        mapping_html = (
            '<h2>Mapeamento de colunas detectado</h2><div class="how">'
            f"<p>Formato {html.escape(loaded.source_format)}"
            + (f", separador <code>{html.escape(repr(loaded.delimiter))}</code>"
               if loaded.delimiter else "")
            + f", codificação {html.escape(loaded.encoding)}. "
            "A planilha foi lida do jeito que ela está:</p>"
            f'<table class="map">{rows_html}</table></div>'
        )
    quality_html = ""
    if quality:
        q_colors = {"Alto": "#ea580c", "Médio": "#ca8a04", "Baixo": "#0284c7"}
        items = "".join(
            f'<li><span class="badge" style="background:'
            f'{q_colors[issue.severity]}">{html.escape(issue.severity)}'
            f"</span> <strong>{html.escape(issue.title)}.</strong> "
            f"{html.escape(issue.detail)}<br>"
            f'<span class="action">Sugestão: '
            f"{html.escape(issue.suggestion)}</span></li>"
            for issue in quality
        )
        quality_html = (
            "<h2>Melhorias da própria planilha</h2>"
            '<div class="how"><p>Antes de corrigir as contas, vale '
            "arrumar a base: dado bagunçado esconde achado de verdade.</p>"
            f"<ul>{items}</ul></div>"
        )

    return f"""<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Relatório de revisão de acessos</title>
<style>
  * {{ box-sizing: border-box; }}
  body {{ font-family: system-ui, -apple-system, "Segoe UI", sans-serif;
         margin: 0; background: #eef2f7; color: #16233a; }}
  header {{ background: #0b1f3a; color: #eef4ff; padding: 36px 20px 28px; }}
  .wrap {{ max-width: 920px; margin: 0 auto; padding: 0 18px; }}
  header h1 {{ margin: 0 0 8px; font-size: 32px; }}
  header p {{ margin: 0; color: #bcd0ee; line-height: 1.55; max-width: 720px; }}
  main {{ padding: 26px 0 48px; }}
  h2 {{ margin: 30px 0 14px; font-size: 22px; }}
  .flow {{ display: flex; gap: 10px; align-items: stretch; flex-wrap: wrap;
           margin: 22px 0 6px; }}
  .flow-box {{ flex: 1 1 200px; background: #fff; border: 1px solid #d7e0ee;
               border-radius: 14px; padding: 16px; text-align: center; }}
  .flow-box strong {{ display: block; font-size: 17px; margin-bottom: 6px; }}
  .flow-box span {{ color: #475569; font-size: 14px; line-height: 1.45; }}
  .flow-arrow {{ align-self: center; font-size: 24px; color: #64748b; }}
  .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
            gap: 12px; }}
  .card {{ border-radius: 14px; padding: 18px 14px; text-align: center;
           box-shadow: 0 1px 4px rgba(11,31,58,.08); }}
  .card-number {{ display: block; font-size: 40px; font-weight: 800; line-height: 1; }}
  .card-label {{ display: block; margin-top: 6px; font-weight: 650; }}
  .bars {{ background: #fff; border-radius: 14px; padding: 18px;
           border: 1px solid #d7e0ee; }}
  .bar-row {{ display: flex; align-items: center; gap: 12px; margin: 10px 0; }}
  .bar-label {{ width: 140px; font-weight: 650; font-size: 14px; }}
  .bar-track {{ flex: 1; height: 18px; background: #e2e8f0; border-radius: 999px;
                overflow: hidden; }}
  .bar-fill {{ height: 100%; border-radius: 999px; min-width: 0; }}
  .bar-count {{ width: 36px; text-align: right; font-weight: 700; }}
  .finding {{ border-radius: 14px; padding: 18px 20px; margin: 14px 0;
              box-shadow: 0 1px 4px rgba(11,31,58,.08); }}
  .finding h3 {{ margin: 0 0 4px; font-size: 19px; }}
  .dept {{ margin: 0 0 10px; color: #475569; font-size: 14px; }}
  .finding ul {{ margin: 0; padding-left: 20px; line-height: 1.6; }}
  .badge {{ display: inline-block; color: #fff; border-radius: 999px;
            padding: 2px 10px; font-size: 12px; font-weight: 750;
            vertical-align: middle; }}
  .action {{ color: #334155; font-weight: 600; }}
  .how {{ background: #fff; border: 1px solid #d7e0ee; border-radius: 14px;
          padding: 18px 22px; line-height: 1.65; }}
  .how code {{ background: #eef2f7; border-radius: 6px; padding: 2px 6px;
               font-size: 13px; }}
  .empty {{ background: #f0fdf4; border-radius: 14px; padding: 18px; }}
  table.map {{ border-collapse: collapse; width: 100%; }}
  table.map td {{ border-bottom: 1px solid #e2e8f0; padding: 7px 8px;
                  font-size: 14px; }}
  .how ul {{ line-height: 1.65; padding-left: 20px; }}
  footer {{ color: #64748b; font-size: 13px; line-height: 1.6;
            padding: 0 0 36px; }}
  @media print {{ body {{ background: #fff; }} }}
</style>
</head>
<body>
<header><div class="wrap">
  <h1>Relatório de revisão de acessos</h1>
  <p>{total} contas analisadas · data de referência {reference_date.isoformat()}.
  Do pior achado para o menor: quem precisa de ação agora, quem confirmar
  com o gestor e quantas contas estão limpas.</p>
</div></header>
<main><div class="wrap">
  <div class="flow">
    <div class="flow-box"><strong>📋 CSV de usuários</strong>
      <span>Lista de contas exportada do sistema</span></div>
    <div class="flow-arrow">→</div>
    <div class="flow-box"><strong>🔎 5 regras de auditoria</strong>
      <span>Dono, desligamento, privilégio, dormência e aprovador</span></div>
    <div class="flow-arrow">→</div>
    <div class="flow-box"><strong>🚨 Relatório de achados</strong>
      <span>Severidade e ação do auditor por conta</span></div>
  </div>

  <h2>Resumo</h2>
  <div class="cards">{"".join(cards)}</div>

  <h2>Distribuição das contas</h2>
  <div class="bars">{"".join(bars)}</div>

  {mapping_html}
  {quality_html}

  <h2>Achados, do pior para o menor</h2>
  {"".join(finding_cards)}

  <h2>Como usar</h2>
  <div class="how">
    <ol>
      <li>Exporte a lista de usuários do sistema em CSV.</li>
      <li>Rode <code>python3 access_review.py usuarios.csv --output-html relatorio.html</code>.</li>
      <li>Abra o <code>relatorio.html</code> no navegador e trate primeiro o crítico.</li>
    </ol>
    <p>Conta precisa ter dono. Empresa não deve brincar com a sorte.
    E sem gestor aprovador, imagine quanta coisa sem filtro foi liberada.</p>
  </div>
</div></main>
<footer><div class="wrap">
  Gerado pela Access Review Tool — regras de revisão de acessos ligadas ao
  raciocínio do SOC 2 CC6. Dados de exemplo são fictícios.
</div></footer>
</body>
</html>
"""


def write_findings_csv(results: list[AccountResult], output_path: Path) -> None:
    """Grava um CSV com uma linha por achado, para acompanhar a correção."""
    with output_path.open("w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(
            [
                "username",
                "name",
                "department",
                "account_severity",
                "rule",
                "finding_severity",
                "description",
                "auditor_action",
            ]
        )
        for result in results:
            for finding in result.findings:
                writer.writerow(
                    [
                        result.username,
                        result.name,
                        result.department,
                        result.severity,
                        finding.rule,
                        finding.severity,
                        finding.description,
                        finding.action,
                    ]
                )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Revisa acessos de um CSV e gera relatório de achados."
    )
    parser.add_argument("input", type=Path,
                        help="Planilha de usuários (CSV genérico ou .xlsx)")
    parser.add_argument(
        "--reference-date",
        type=date.fromisoformat,
        default=date.today(),
        help="Data de referência no formato AAAA-MM-DD (padrão: hoje)",
    )
    parser.add_argument(
        "--output-md",
        type=Path,
        help="Arquivo Markdown do relatório (padrão: imprimir na tela)",
    )
    parser.add_argument(
        "--output-html",
        type=Path,
        help="Arquivo HTML visual do relatório, para abrir no navegador",
    )
    parser.add_argument(
        "--output-csv",
        type=Path,
        help="Arquivo CSV opcional com uma linha por achado",
    )
    args = parser.parse_args()

    loaded = load_spreadsheet(args.input)
    results = review_users(loaded.rows, args.reference_date)
    quality = analyze_quality(loaded, args.reference_date)
    report = render_markdown(results, args.reference_date, loaded, quality)

    if args.output_md:
        args.output_md.parent.mkdir(parents=True, exist_ok=True)
        args.output_md.write_text(report, encoding="utf-8")
    elif not args.output_html and not args.output_csv:
        print(report)

    if args.output_html:
        args.output_html.parent.mkdir(parents=True, exist_ok=True)
        args.output_html.write_text(
            render_html(results, args.reference_date, loaded, quality),
            encoding="utf-8"
        )

    if args.output_csv:
        args.output_csv.parent.mkdir(parents=True, exist_ok=True)
        write_findings_csv(results, args.output_csv)

    summary = summarize(results)
    print(
        "Resumo: "
        f"{len(results)} contas | "
        f"Crítico {summary.get('Crítico', 0)} | "
        f"Alto {summary.get('Alto', 0)} | "
        f"Médio {summary.get('Médio', 0)} | "
        f"Confirmar {summary.get('Confirmar', 0)} | "
        f"Sem sinalização {summary.get('—', 0)}"
    )
    if quality:
        q = Counter(issue.severity for issue in quality)
        print(
            "Qualidade da planilha: "
            f"{len(quality)} melhoria(s) | Alto {q.get('Alto', 0)} | "
            f"Médio {q.get('Médio', 0)} | Baixo {q.get('Baixo', 0)}"
        )


if __name__ == "__main__":
    main()
