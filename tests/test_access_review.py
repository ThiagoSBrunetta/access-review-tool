"""Testes das regras de revisão de acessos.

Cada teste monta uma conta fictícia mínima e confere a severidade final.
Rodar a partir da raiz do projeto:
    python3 -m unittest discover -s tests -v
"""

import sys
import unittest
from datetime import date
from pathlib import Path

# Permite importar access_review.py a partir da raiz do projeto.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from access_review import (
    analyze_quality,
    load_spreadsheet,
    load_users,
    render_html,
    review_account,
    review_users,
    summarize,
)

REFERENCE_DATE = date(2026, 12, 22)
PROJECT_ROOT = Path(__file__).resolve().parents[1]


def base_row(**overrides):
    """Conta comum, ativa e limpa; cada teste muda só o que importa."""
    row = {
        "username": "ana.souza",
        "name": "Ana Souza",
        "account_owner": "Ana Souza",
        "department": "TI",
        "employment_status": "Ativo",
        "approving_manager": "Mariana Gestora",
        "access_level": "Padrao",
        "privilege_justification": "",
        "privilege_type": "",
        "privilege_start": "",
        "privilege_end": "",
        "privilege_last_review": "",
        "last_login": "2026-12-20",
        "termination_date": "",
    }
    row.update(overrides)
    return row


class AccessReviewRulesTest(unittest.TestCase):
    def severity(self, row):
        return review_account(row, REFERENCE_DATE).severity

    def test_clean_account_has_no_finding(self):
        self.assertEqual(self.severity(base_row()), "—")

    def test_dormant_alone_is_confirm(self):
        row = base_row(last_login="2026-07-10")
        self.assertEqual(self.severity(row), "Confirmar")

    def test_dormant_without_manager_is_medium(self):
        row = base_row(last_login="2026-08-01", approving_manager="")
        self.assertEqual(self.severity(row), "Médio")

    def test_dormant_privileged_without_manager_is_high(self):
        row = base_row(
            last_login="2026-08-01",
            approving_manager="",
            access_level="Privilegiado",
            privilege_justification="Projeto aprovado",
            privilege_type="Temporário",
            privilege_start="2026-07-01",
            privilege_end="2027-01-31",
        )
        self.assertEqual(self.severity(row), "Alto")

    def test_generic_account_is_high(self):
        row = base_row(
            username="admin",
            name="",
            account_owner="",
            approving_manager="Mariana Gestora",
        )
        self.assertEqual(self.severity(row), "Alto")

    def test_login_after_termination_is_critical(self):
        row = base_row(
            employment_status="Desligado",
            termination_date="2026-09-22",
            last_login="2026-11-18",
        )
        self.assertEqual(self.severity(row), "Crítico")

    def test_terminated_without_login_after_exit_is_high(self):
        row = base_row(
            employment_status="Desligado",
            termination_date="2026-12-01",
            last_login="2026-11-28",
        )
        self.assertEqual(self.severity(row), "Alto")

    def test_privilege_without_justification_is_high(self):
        row = base_row(access_level="Privilegiado")
        self.assertEqual(self.severity(row), "Alto")

    def test_temporary_privilege_without_dates_is_medium(self):
        row = base_row(
            access_level="Privilegiado",
            privilege_justification="Cobertura de férias",
            privilege_type="Temporário",
        )
        self.assertEqual(self.severity(row), "Médio")

    def test_expired_temporary_privilege_is_high(self):
        row = base_row(
            access_level="Privilegiado",
            privilege_justification="Projeto aprovado",
            privilege_type="Temporário",
            privilege_start="2026-10-01",
            privilege_end="2026-11-30",
        )
        self.assertEqual(self.severity(row), "Alto")

    def test_valid_temporary_privilege_is_clean(self):
        row = base_row(
            access_level="Privilegiado",
            privilege_justification="Cobertura de férias aprovada",
            privilege_type="Temporário",
            privilege_start="2026-12-01",
            privilege_end="2027-01-15",
        )
        self.assertEqual(self.severity(row), "—")

    def test_routine_privilege_with_old_review_is_medium(self):
        row = base_row(
            access_level="Privilegiado",
            privilege_justification="Rotina do cargo",
            privilege_type="Rotina",
            privilege_start="2026-06-01",
            privilege_last_review="2026-06-01",
        )
        self.assertEqual(self.severity(row), "Médio")

    def test_no_manager_alone_is_confirm(self):
        row = base_row(approving_manager="")
        self.assertEqual(self.severity(row), "Confirmar")

    def test_sample_matches_spreadsheet_v2(self):
        rows = load_users(PROJECT_ROOT / "data" / "sample_users.csv")
        results = review_users(rows, REFERENCE_DATE)
        summary = summarize(results)

        self.assertEqual(len(results), 42)
        self.assertEqual(summary.get("Crítico", 0), 1)
        self.assertEqual(summary.get("Alto", 0), 4)
        self.assertEqual(summary.get("Médio", 0), 1)
        self.assertEqual(summary.get("Confirmar", 0), 2)
        self.assertEqual(summary.get("—", 0), 34)


    def test_html_report_shows_summary_and_critical_first(self):
        rows = load_users(PROJECT_ROOT / "data" / "sample_users.csv")
        page = render_html(review_users(rows, REFERENCE_DATE), REFERENCE_DATE)

        self.assertIn("42 contas analisadas", page)
        self.assertIn("Crítico", page)
        self.assertIn("Sem sinalização", page)
        self.assertIn("diego.rocha", page)
        self.assertIn("Ação do auditor", page)
        # O achado crítico aparece antes dos demais na lista.
        self.assertLess(page.index("diego.rocha"), page.index("admin"))

    def test_html_report_escapes_account_data(self):
        row = base_row(username="<script>alert(1)</script>", account_owner="")
        page = render_html([review_account(row, REFERENCE_DATE)], REFERENCE_DATE)

        self.assertNotIn("<script>alert(1)</script>", page)
        self.assertIn("&lt;script&gt;", page)




class GenericSpreadsheetTest(unittest.TestCase):
    """Planilha genérica: separador, cabeçalho PT, datas e qualidade."""

    def load_text(self, text, suffix=".csv", encoding="utf-8"):
        import tempfile

        tmp = tempfile.NamedTemporaryFile(
            "wb", suffix=suffix, delete=False
        )
        tmp.write(text.encode(encoding))
        tmp.close()
        self.addCleanup(Path(tmp.name).unlink, missing_ok=True)
        return load_spreadsheet(Path(tmp.name))

    def test_semicolon_portuguese_headers_and_br_dates(self):
        loaded = self.load_text(
            "Usuário;Nome;Gestor;Status;Perfil;Último Acesso;"
            "Data de Desligamento\n"
            "diego.rocha;Diego Rocha;Roberto Gestor;Desligado;Padrão;"
            "18/11/2026;22/09/2026\n"
        )
        self.assertEqual(loaded.delimiter, ";")
        self.assertEqual(loaded.mapping["Usuário"], "username")
        self.assertEqual(loaded.mapping["Gestor"], "approving_manager")
        results = review_users(loaded.rows, REFERENCE_DATE)
        self.assertEqual(results[0].severity, "Crítico")

    def test_tab_and_latin1(self):
        loaded = self.load_text(
            "usuário\tnome\tgestor\tstatus\túltimo login\n"
            "joao.pedro\tJoão Pedro\tMariana\tAtivo\t20/12/2026\n",
            encoding="latin-1",
        )
        self.assertEqual(loaded.delimiter, "\t")
        self.assertEqual(loaded.encoding, "latin-1")
        self.assertEqual(loaded.rows[0]["name"], "João Pedro")

    def test_missing_columns_degrade_with_quality_warning(self):
        loaded = self.load_text(
            "login,nome\nana.souza,Ana Souza\nadmin,\n"
        )
        results = review_users(loaded.rows, REFERENCE_DATE)
        # Sem coluna de dono/gestor, ninguém é condenado em massa;
        # só o admin genérico sinaliza.
        self.assertEqual(results[0].severity, "—")
        self.assertEqual(results[1].severity, "Alto")
        titles = [i.title for i in analyze_quality(loaded, REFERENCE_DATE)]
        self.assertTrue(any("Gestor aprovador" in t for t in titles))
        self.assertTrue(any("Dono da conta" in t for t in titles))

    def test_duplicate_user_and_row_are_quality_issues(self):
        loaded = self.load_text(
            "usuario;nome;gestor;status;ultimo login\n"
            "joao.pedro;João;Mariana;Ativo;01/12/2026\n"
            "joao.pedro;João;Mariana;Ativo;01/12/2026\n"
        )
        titles = [i.title for i in analyze_quality(loaded, REFERENCE_DATE)]
        self.assertIn("Usuário duplicado", titles)
        self.assertIn("Linhas duplicadas", titles)

    def test_invalid_and_future_dates_are_quality_issues(self):
        loaded = self.load_text(
            "usuario;nome;gestor;status;ultimo login\n"
            "rita.alves;Rita;Mariana;Ativo;32/13/2026\n"
            "caio.reis;Caio;Mariana;Ativo;10/01/2027\n"
        )
        # Data inválida não quebra a revisão.
        results = review_users(loaded.rows, REFERENCE_DATE)
        self.assertEqual(len(results), 2)
        titles = [i.title for i in analyze_quality(loaded, REFERENCE_DATE)]
        self.assertIn("Datas inválidas", titles)
        self.assertIn("Datas no futuro", titles)

    def test_self_manager_email_and_unknown_status(self):
        loaded = self.load_text(
            "usuario;nome;gestor;status;ultimo login\n"
            "maria@empresa.com;Maria Silva;Maria Silva;Congelado;"
            "15/12/2026\n"
        )
        titles = [i.title for i in analyze_quality(loaded, REFERENCE_DATE)]
        self.assertIn("Gestor igual ao próprio usuário", titles)
        self.assertIn("E-mail no lugar do usuário", titles)
        self.assertIn("Status desconhecido", titles)

    def test_messy_example_file(self):
        loaded = load_spreadsheet(
            PROJECT_ROOT / "examples" / "planilha-baguncada.csv"
        )
        summary = summarize(review_users(loaded.rows, REFERENCE_DATE))
        self.assertEqual(summary.get("Crítico", 0), 1)
        self.assertGreaterEqual(
            len(analyze_quality(loaded, REFERENCE_DATE)), 8
        )
        page = render_html(
            review_users(loaded.rows, REFERENCE_DATE), REFERENCE_DATE,
            loaded, analyze_quality(loaded, REFERENCE_DATE),
        )
        self.assertIn("Mapeamento de colunas detectado", page)
        self.assertIn("Melhorias da própria planilha", page)

    def test_xlsx_when_openpyxl_available(self):
        try:
            from openpyxl import Workbook
        except ImportError:
            self.skipTest("openpyxl não instalado")
        import tempfile

        workbook = Workbook()
        sheet = workbook.active
        sheet.append(["Usuário", "Nome", "Gestor", "Status",
                      "Último Acesso", "Data de Desligamento"])
        sheet.append(["diego.rocha", "Diego Rocha", "Roberto",
                      "Desligado", date(2026, 11, 18), date(2026, 9, 22)])
        with tempfile.NamedTemporaryFile(
            suffix=".xlsx", delete=False
        ) as tmp:
            path = Path(tmp.name)
        self.addCleanup(path.unlink, missing_ok=True)
        workbook.save(path)
        loaded = load_spreadsheet(path)
        self.assertEqual(loaded.source_format, "XLSX")
        results = review_users(loaded.rows, REFERENCE_DATE)
        self.assertEqual(results[0].severity, "Crítico")


if __name__ == "__main__":
    unittest.main()
