# -*- coding: utf-8 -*-
"""Contrats écrits de nena_core.

Chaque assertion cite une ligne déjà présente dans le dépôt.
Aucune fonction de calcul n'est testée : aucune n'est spécifiée
(nena_v0_4_0/README.md, section « Non spécifié / à formuler »).

Le module est chargé par chemin de fichier. Aucun import de nena_core
et aucun sys.path ne servent à le résoudre.
"""

from __future__ import annotations

import ast
import importlib.machinery
import importlib.util
import pathlib
import re
import tempfile
import tomllib
import unittest

REPO_ROOT = pathlib.Path(__file__).resolve().parent.parent
NENA_ROOT = REPO_ROOT / "nena_v0_4_0"
PACKAGE_INIT = NENA_ROOT / "nena_core" / "__init__.py"
README = NENA_ROOT / "README.md"

DOCUMENTED_ASSIGNMENTS: tuple[tuple[str, object], ...] = (
    ("STUB", True),
    ("NOT_IMPLEMENTED", True),
    ("NENA_IMPLEMENTATION_PRESENT", False),
    ("__version__", "0.4.0"),
)

# Id, distinctive wording that must sit in that row's text cell, citations
# that must sit in that same row (source cell for IMP, text cell for NS).
IMP_ROWS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    (
        "IMP-01",
        "Le paquet importable",
        ("pyproject.toml:54", "pyproject.toml:59", "pyproject.toml:80", "pyproject.toml:97"),
    ),
    (
        "IMP-02",
        "0.4.0",
        (
            "nena_v0_4_0/nena_core/__init__.py:1",
            "nena_v0_4_0/nena_core/__init__.py:16",
            ".serena/memories/supela_canonical_architecture.md:25",
        ),
    ),
    (
        "IMP-03",
        "n'implémente pas d'algorithmes NENA",
        (
            "nena_v0_4_0/nena_core/__init__.py:4",
            "nena_v0_4_0/nena_core/__init__.py:5",
            "nena_v0_4_0/nena_core/__init__.py:7",
        ),
    ),
    (
        "IMP-04",
        "STUB = True",
        ("nena_v0_4_0/nena_core/__init__.py:12", "nena_v0_4_0/nena_core/__init__.py:13"),
    ),
    (
        "IMP-05",
        "NENA_IMPLEMENTATION_PRESENT = False",
        ("nena_v0_4_0/nena_core/__init__.py:14", "supela_cert/emergence.py:454", "supela_cert/emergence.py:455"),
    ),
    (
        "IMP-06",
        "reference NENA",
        ("pyproject.toml:8", ".serena/memories/supela_canonical_architecture.md:25"),
    ),
    (
        "IMP-07",
        "scripts EOF",
        ("pyproject.toml:97", "supela_config/README.md:70"),
    ),
    (
        "IMP-08",
        "inventaire SBOM",
        ("supela_cert/gates.py:340", "supela_cert/README.md:61", "supela_cert/emergence.py:718"),
    ),
    (
        "IMP-09",
        "nena_core_not_implemented",
        (
            "supela_cert/emergence.py:726",
            "supela_cert/emergence.py:728",
            "supela_cert/emergence.py:729",
            "supela_cert/emergence.py:731",
            "supela_cert/emergence.py:736",
        ),
    ),
)

NS_ROWS: tuple[tuple[str, str, tuple[str, ...]], ...] = (
    ("NS-01", "sigle NENA", ()),
    ("NS-02", "Les entrées", ()),
    ("NS-03", "Les sorties", ()),
    ("NS-04", "Les formules", ()),
    ("NS-05", "Varimax", ()),
    ("NS-06", "evaluate", ("tests/test_supela_cert.py:362",)),
    ("NS-07", "tolérances numériques", ()),
    ("NS-08", "format de données", ()),
    (
        "NS-09",
        "h5py",
        (
            "supela_cert/emergence.py:733",
            "supela_cert/emergence.py:734",
            "supela_cert/emergence.py:735",
            "supela_cert/emergence.py:736",
            "pyproject.toml:22",
            "pyproject.toml:23",
            "pyproject.toml:103",
        ),
    ),
    ("NS-10", "déterminisme", ()),
    ("NS-11", "29c42f8d", ("nena_v0_4_0/nena_core/__init__.py:5",)),
    ("NS-12", "niveau 3", ()),
)

# file, line (1-based), substring that the written claim occupies.
CITED_CLAIMS: tuple[tuple[str, int, str], ...] = (
    ("pyproject.toml", 8, "reference NENA (nena_core)"),
    ("pyproject.toml", 54, "nena_core"),
    ("pyproject.toml", 59, 'nena_core = "nena_v0_4_0/nena_core"'),
    ("pyproject.toml", 80, "nena_v0_4_0"),
    ("pyproject.toml", 97, "nena_v0_4_0/nena_core"),
    (
        ".serena/memories/supela_canonical_architecture.md",
        25,
        "Référence NENA v0.4.0",
    ),
    ("nena_v0_4_0/nena_core/__init__.py", 1, "NENA v0.4.0 package anchor"),
    ("nena_v0_4_0/nena_core/__init__.py", 4, "explicit stub"),
    ("nena_v0_4_0/nena_core/__init__.py", 5, "implement NENA algorithms"),
    ("nena_v0_4_0/nena_core/__init__.py", 7, "No function is defined here"),
    ("nena_v0_4_0/nena_core/__init__.py", 12, "STUB = True"),
    ("nena_v0_4_0/nena_core/__init__.py", 13, "NOT_IMPLEMENTED = True"),
    ("nena_v0_4_0/nena_core/__init__.py", 14, "NENA_IMPLEMENTATION_PRESENT = False"),
    ("nena_v0_4_0/nena_core/__init__.py", 16, '__version__ = "0.4.0"'),
    ("supela_cert/emergence.py", 415, "Comments and string literals do not count"),
    ("supela_cert/emergence.py", 430, "one must import nena_core"),
    ("supela_cert/emergence.py", 452, "real implementation"),
    ("supela_cert/emergence.py", 453, "NotImplementedError"),
    ("supela_cert/emergence.py", 454, "STUB = True"),
    ("supela_cert/emergence.py", 455, "NENA_IMPLEMENTATION_PRESENT"),
    ("supela_cert/emergence.py", 470, '_module_assigns_true(tree, "STUB")'),
    ("supela_cert/emergence.py", 718, "nena_v0_4_0/nena_core"),
    ("supela_cert/emergence.py", 726, "nena_implemented"),
    ("supela_cert/emergence.py", 728, "included_in_bonus"),
    ("supela_cert/emergence.py", 729, "nena_core_not_implemented"),
    ("supela_cert/emergence.py", 731, "NOT_IMPLEMENTED_STUB"),
    ("supela_cert/emergence.py", 733, '"summary"'),
    ("supela_cert/emergence.py", 734, "Isole h5py et pyEOF"),
    ("supela_cert/emergence.py", 735, "if nena_implemented"),
    ("supela_cert/emergence.py", 736, "aucun credit EMG-06"),
    ("supela_config/README.md", 70, "nena_v0_4_0/nena_core"),
    ("supela_cert/README.md", 61, "nena_v0_4_0/nena_core"),
    ("supela_cert/gates.py", 340, "nena_v0_4_0"),
    ("tests/test_supela_cert.py", 362, "def evaluate(state):"),
    ("pyproject.toml", 22, "h5py"),
    ("pyproject.toml", 23, "pyEOF"),
    ("pyproject.toml", 103, "h5py"),
)

_CONTRACT_TEST = "test_contract_rows_bind_id_wording_and_sources"
TEST_ROWS: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        "IMP-01",
        (
            "test_package_path_matches_package_dir",
            "test_anchor_is_loaded_from_its_file",
            "test_import_nena_core_resolves_through_package_dir",
        ),
    ),
    ("IMP-02", ("test_version_is_documented_string",)),
    ("IMP-03", ("test_no_function_or_class_is_defined",)),
    ("IMP-04", ("test_stub_flags_are_true",)),
    ("IMP-05", ("test_self_declared_flag_is_false",)),
    ("IMP-06", (_CONTRACT_TEST,)),
    ("IMP-07", (_CONTRACT_TEST,)),
    ("IMP-08", (_CONTRACT_TEST,)),
    (
        "IMP-09",
        (
            "test_emg06_stays_excluded_while_the_anchor_is_a_stub",
            "test_stub_blocks_credit_despite_an_importing_test",
        ),
    ),
    ("NS-01", (_CONTRACT_TEST,)),
    ("NS-02", (_CONTRACT_TEST,)),
    ("NS-03", (_CONTRACT_TEST,)),
    ("NS-04", (_CONTRACT_TEST,)),
    ("NS-05", (_CONTRACT_TEST,)),
    ("NS-06", (_CONTRACT_TEST,)),
    ("NS-07", (_CONTRACT_TEST,)),
    ("NS-08", (_CONTRACT_TEST,)),
    ("NS-09", (_CONTRACT_TEST,)),
    ("NS-10", (_CONTRACT_TEST,)),
    ("NS-11", (_CONTRACT_TEST,)),
    ("NS-12", (_CONTRACT_TEST,)),
    (
        "NOT DEMONSTRATED",
        (
            "test_master_document_does_not_state_a_nena_status",
            "test_emg06_stays_excluded_while_the_anchor_is_a_stub",
        ),
    ),
)


def _line(rel: str, number: int) -> str:
    lines = (REPO_ROOT / rel).read_text(encoding="utf-8").splitlines()
    if number < 1 or number > len(lines):
        raise AssertionError(f"{rel}:{number} hors fichier ({len(lines)} lignes)")
    return lines[number - 1]


def _load_anchor():
    """Load the declared file. Name lookup on sys.path is not used."""
    spec = importlib.util.spec_from_file_location("nena_core_file_anchor", PACKAGE_INIT)
    if spec is None or spec.loader is None:
        raise AssertionError(f"spec_from_file_location a échoué pour {PACKAGE_INIT}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _section(text: str, heading: str) -> str:
    start = text.index(heading)
    rest = text[start + len(heading) :]
    nxt = rest.find("\n## ")
    return rest if nxt < 0 else rest[:nxt]


def _table_rows(section: str) -> list[list[str]]:
    rows: list[list[str]] = []
    for line in section.splitlines():
        stripped = line.strip()
        if not stripped.startswith("|"):
            continue
        cells = [cell.strip() for cell in stripped.strip("|").split("|")]
        if not cells or cells[0] in {"Id"}:
            continue
        if all(cell and set(cell) <= set("-: ") for cell in cells):
            continue
        rows.append(cells)
    return rows


def _file_line_citations(cell: str) -> list[str]:
    """Citations `chemin:ligne` dans une cellule, dans l'ordre, sans en écarter."""
    return re.findall(r"`([^`\s]+:\d+)`", cell)


def _test_names(cell: str) -> list[str]:
    return re.findall(r"`(test_[A-Za-z0-9_]+)`", cell)


def _imports_module(tree: ast.AST, module: str) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == module or alias.name.startswith(module + "."):
                    return True
        elif isinstance(node, ast.ImportFrom) and node.module:
            if node.module == module or node.module.startswith(module + "."):
                return True
    return False


def _calls_dynamic_nena_import(tree: ast.AST) -> bool:
    """True for __import__ / import_module aimed at nena_core, including aliases.

    A non-literal argument can name nena_core, so it counts. spec_from_file_location
    is a path load and does not count. importlib itself is not an import of nena_core.
    """
    dynamic_names = {"__import__", "import_module"}
    for node in ast.walk(tree):
        if not isinstance(node, ast.ImportFrom) or not node.module:
            continue
        if node.module != "importlib" and not node.module.startswith("importlib."):
            continue
        for alias in node.names:
            if alias.name in {"__import__", "import_module"}:
                dynamic_names.add(alias.asname or alias.name)
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name):
            hit = func.id in dynamic_names
        elif isinstance(func, ast.Attribute):
            hit = func.attr in {"__import__", "import_module"}
        else:
            hit = False
        if not hit:
            continue
        if not node.args:
            return True
        arg = node.args[0]
        if not isinstance(arg, ast.Constant) or not isinstance(arg.value, str):
            return True
        if arg.value == "nena_core" or arg.value.startswith("nena_core."):
            return True
    return False


def _uses_sys_path(tree: ast.AST) -> bool:
    """True when sys.path is reached, including `import sys as alias`."""
    sys_names = {"sys"}
    path_names: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                if alias.name == "sys" or alias.name.startswith("sys."):
                    sys_names.add(alias.asname or alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.module in {"sys", "sys.path"}:
            for alias in node.names:
                if alias.name == "path":
                    path_names.add(alias.asname or alias.name)
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in path_names:
            return True
        if (
            isinstance(node, ast.Attribute)
            and node.attr == "path"
            and isinstance(node.value, ast.Name)
            and node.value.id in sys_names
        ):
            return True
    return False


def _name_lookup_can_resolve_nena(tree: ast.AST) -> bool:
    return _imports_module(tree, "nena_core") or _imports_module(tree, "sys") or _uses_sys_path(tree) or _calls_dynamic_nena_import(tree)


class TestNenaWrittenContract(unittest.TestCase):
    """Faits exigés par les documents, et refus des faits non écrits."""

    @classmethod
    def setUpClass(cls) -> None:
        cls.anchor = _load_anchor()

    def test_anchor_is_loaded_from_its_file(self) -> None:
        """IMP-01. Le chargement nomme le fichier, pas une entrée de chemin."""
        self.assertEqual(pathlib.Path(self.anchor.__file__).resolve(), PACKAGE_INIT.resolve())
        tree = ast.parse(pathlib.Path(__file__).read_text(encoding="utf-8"), filename=__file__)
        self.assertFalse(_name_lookup_can_resolve_nena(tree))

    def test_static_guard_detects_alias_and_dynamic_import(self) -> None:
        """Un alias de sys.path, __import__ ou import_module('nena_core') est un import par nom."""
        rejected = (
            "import nena_core",
            "import nena_core as nc",
            "from nena_core import STUB",
            "from nena_core.impl import evaluate as ev",
            "__import__('nena_core')",
            "__import__('nena_core.impl')",
            "import importlib\nimportlib.import_module('nena_core')",
            "from importlib import import_module as load\nload('nena_core')",
            "import sys as s\ns.path.insert(0, 'nena_v0_4_0')",
            "import sys\nsys.path.insert(0, '.')",
            "from sys import path as search\nsearch.insert(0, '.')",
            "__import__(name)",
        )
        for sample in rejected:
            with self.subTest(sample=sample):
                self.assertTrue(_name_lookup_can_resolve_nena(ast.parse(sample)))
        allowed = (
            "import importlib.util\n"
            "importlib.util.spec_from_file_location('nena_core_file_anchor', 'nena_v0_4_0/nena_core/__init__.py')\n"
        )
        self.assertFalse(_name_lookup_can_resolve_nena(ast.parse(allowed)))

    def test_import_nena_core_resolves_through_package_dir(self) -> None:
        """IMP-01. import nena_core suit package-dir et le pythonpath de pyproject.toml."""
        pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
        mapped = pyproject["tool"]["setuptools"]["package-dir"]["nena_core"]
        self.assertEqual(mapped, "nena_v0_4_0/nena_core")
        pythonpath = pyproject["tool"]["pytest"]["ini_options"]["pythonpath"]
        parent = pathlib.PurePosixPath(mapped).parent.as_posix()
        self.assertIn(parent, pythonpath)
        search_dir = (REPO_ROOT / parent).resolve()
        spec = importlib.machinery.PathFinder.find_spec("nena_core", [str(search_dir)])
        self.assertIsNotNone(spec)
        self.assertIsNotNone(spec.loader)
        self.assertEqual(pathlib.Path(spec.origin).resolve(), PACKAGE_INIT.resolve())
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)
        self.assertEqual(pathlib.Path(module.__file__).resolve(), PACKAGE_INIT.resolve())
        self.assertIs(module.STUB, True)
        self.assertEqual(module.__version__, "0.4.0")

    def test_package_path_matches_package_dir(self) -> None:
        """IMP-01, pyproject.toml:59 — nena_core = nena_v0_4_0/nena_core."""
        self.assertTrue(PACKAGE_INIT.is_file())
        resolved = pathlib.Path(self.anchor.__file__).resolve()
        self.assertEqual(resolved, PACKAGE_INIT.resolve())
        self.assertEqual(resolved.parts[-3:], ("nena_v0_4_0", "nena_core", "__init__.py"))
        self.assertIn('nena_core = "nena_v0_4_0/nena_core"', _line("pyproject.toml", 59))

    def test_version_is_documented_string(self) -> None:
        """IMP-02, __init__.py:16 et mémoire Serena ligne 25."""
        self.assertIsInstance(self.anchor.__version__, str)
        self.assertEqual(self.anchor.__version__, "0.4.0")
        self.assertNotEqual(self.anchor.__version__, "2.0.0")
        self.assertIn("Référence NENA v0.4.0", _line(".serena/memories/supela_canonical_architecture.md", 25))

    def test_stub_flags_are_true(self) -> None:
        """IMP-04, __init__.py:12-13. Booléen strict, pas une chaîne."""
        self.assertIs(self.anchor.STUB, True)
        self.assertIs(self.anchor.NOT_IMPLEMENTED, True)

    def test_self_declared_flag_is_false(self) -> None:
        """IMP-05, __init__.py:14. Le drapeau auto-déclaré reste faux."""
        self.assertIs(self.anchor.NENA_IMPLEMENTATION_PRESENT, False)

    def test_no_function_or_class_is_defined(self) -> None:
        """IMP-03. Le corps du module est la docstring et les quatre assignations."""
        self.assertIn("does not", _line("nena_v0_4_0/nena_core/__init__.py", 4))
        self.assertIn("implement NENA algorithms", _line("nena_v0_4_0/nena_core/__init__.py", 5))
        self.assertIn("No function is defined here", _line("nena_v0_4_0/nena_core/__init__.py", 7))
        sources = sorted(
            path for path in (NENA_ROOT / "nena_core").rglob("*.py") if "__pycache__" not in path.parts
        )
        self.assertEqual(sources, [PACKAGE_INIT])
        tree = ast.parse(PACKAGE_INIT.read_text(encoding="utf-8"), filename=str(PACKAGE_INIT))
        body = list(tree.body)
        self.assertGreaterEqual(len(body), 1)
        first = body[0]
        self.assertIsInstance(first, ast.Expr)
        self.assertIsInstance(first.value, ast.Constant)
        self.assertIsInstance(first.value.value, str)
        assignments = body[1:]
        self.assertEqual(len(assignments), len(DOCUMENTED_ASSIGNMENTS))
        seen: list[tuple[str, object]] = []
        for stmt in assignments:
            self.assertIsInstance(stmt, ast.Assign)
            self.assertEqual(len(stmt.targets), 1)
            target = stmt.targets[0]
            self.assertIsInstance(target, ast.Name)
            self.assertIsInstance(stmt.value, ast.Constant)
            seen.append((target.id, stmt.value.value))
        self.assertEqual(tuple(seen), DOCUMENTED_ASSIGNMENTS)
        public = sorted(name for name in vars(self.anchor) if not name.startswith("_"))
        self.assertEqual(
            public,
            ["NENA_IMPLEMENTATION_PRESENT", "NOT_IMPLEMENTED", "STUB"],
        )
        self.assertNotIn("evaluate", public)

    def test_auditor_fixture_is_not_copied_into_the_package(self) -> None:
        """tests/test_supela_cert.py:362 est une fixture, pas une API NENA (NS-06)."""
        fixture = _line("tests/test_supela_cert.py", 362)
        self.assertIn("def evaluate(state):", fixture)
        package_source = PACKAGE_INIT.read_text(encoding="utf-8")
        self.assertNotIn("def evaluate", package_source)
        self.assertNotIn("def ", package_source)

    def test_cited_source_lines_still_contain_the_claim(self) -> None:
        """Chaque citation fichier:ligne du contrat occupe encore cette ligne."""
        readme = README.read_text(encoding="utf-8")
        for rel, number, substring in CITED_CLAIMS:
            with self.subTest(source=f"{rel}:{number}"):
                self.assertIn(substring, _line(rel, number))
                self.assertIn(f"{rel}:{number}", readme)

    def test_contract_rows_bind_id_wording_and_sources(self) -> None:
        """Chaque id IMP/NS est lié au libellé et aux citations de sa propre ligne."""
        readme = README.read_text(encoding="utf-8")
        self.assertIn("## Non spécifié / à formuler", readme)
        self.assertIn("NOT DEMONSTRATED", readme)
        imp_rows = [
            cells
            for cells in _table_rows(_section(readme, "## Exigences écrites"))
            if cells[0].startswith("IMP-")
        ]
        ns_rows = [
            cells
            for cells in _table_rows(_section(readme, "## Non spécifié / à formuler"))
            if cells[0].startswith("NS-")
        ]
        test_rows = _table_rows(_section(readme, "## Correspondance avec les tests"))
        self.assertEqual([cells[0] for cells in imp_rows], [item[0] for item in IMP_ROWS])
        self.assertEqual([cells[0] for cells in ns_rows], [item[0] for item in NS_ROWS])
        self.assertEqual([cells[0] for cells in test_rows], [item[0] for item in TEST_ROWS])
        for cells, (item_id, wording, sources) in zip(imp_rows, IMP_ROWS, strict=True):
            self.assertEqual(len(cells), 3, msg=item_id)
            self.assertEqual(cells[0], item_id)
            self.assertIn(wording, cells[1])
            self.assertEqual(_file_line_citations(cells[1]), [])
            self.assertEqual(_file_line_citations(cells[2]), list(sources))
        for cells, (item_id, wording, sources) in zip(ns_rows, NS_ROWS, strict=True):
            self.assertEqual(len(cells), 2, msg=item_id)
            self.assertEqual(cells[0], item_id)
            self.assertIn(wording, cells[1])
            self.assertEqual(_file_line_citations(cells[1]), list(sources))
        for cells, (item_id, test_names) in zip(test_rows, TEST_ROWS, strict=True):
            self.assertEqual(len(cells), 2, msg=item_id)
            self.assertEqual(cells[0], item_id)
            self.assertEqual(_test_names(cells[1]), list(test_names))

    def test_master_document_does_not_state_a_nena_status(self) -> None:
        """Document_Maitre.md ne nomme pas NENA : aucun statut n'y est ajouté."""
        text = (REPO_ROOT / "Document_Maitre.md").read_text(encoding="utf-8")
        self.assertNotIn("NENA", text)
        self.assertNotIn("nena", text)

    def test_stub_blocks_credit_despite_an_importing_test(self) -> None:
        """STUB = True force l'absence de crédit même si un test importe nena_core.

        emergence.py:454 et emergence.py:470. La clause d'import (emergence.py:430)
        n'est pas modifiée : sans STUB, le même arbre reste crédité.
        """
        readme = README.read_text(encoding="utf-8")
        self.assertIn("Cette clause d'import ne donne aucun crédit lorsque `STUB = True`", readme)
        from supela_cert.emergence import _nena_implementation_present

        with tempfile.TemporaryDirectory() as tmp:
            root = pathlib.Path(tmp)
            package = root / "nena_v0_4_0" / "nena_core"
            package.mkdir(parents=True)
            init = package / "__init__.py"
            impl = package / "impl.py"
            tests_dir = root / "tests"
            tests_dir.mkdir()
            init.write_text("STUB = True\n", encoding="utf-8")
            impl.write_text("def evaluate(state):\n    return state\n", encoding="utf-8")
            (tests_dir / "test_call.py").write_text("import nena_core\n", encoding="utf-8")
            self.assertFalse(_nena_implementation_present(root))
            init.write_text("NENA_IMPLEMENTATION_PRESENT = False\n", encoding="utf-8")
            self.assertTrue(_nena_implementation_present(root))

    def test_emg06_stays_excluded_while_the_anchor_is_a_stub(self) -> None:
        """IMP-09, emergence.py:726-736. Le stub ne reçoit pas le crédit EMG-06."""
        from supela_cert.emergence import (
            _nena_implementation_present,
            compile_supela_emergences,
        )

        self.assertFalse(_nena_implementation_present(REPO_ROOT))
        compiled = compile_supela_emergences(REPO_ROOT)
        self.assertEqual(compiled["status"], "PASS")
        self.assertIs(compiled["nena_core_implemented"], False)
        emg06 = next(item for item in compiled["emergences"] if item["id"] == "EMG-06")
        self.assertEqual(emg06["score"], 0.0)
        self.assertIs(emg06["included_in_bonus"], False)
        self.assertEqual(emg06["exclusion_reason"], "nena_core_not_implemented")
        self.assertEqual(emg06["evidence_status"], "NOT_IMPLEMENTED_STUB")
        self.assertNotIn("EMG-06", compiled["bonus_emergence_ids"])
        bonus = compiled["non_compromise_bonus"]
        self.assertEqual(bonus["bonus_score"], 17.515148)
        self.assertEqual(bonus["max_bonus"], 20.0)
        self.assertEqual(bonus["hardware_ceiling_gap"], 2.484852)


if __name__ == "__main__":
    unittest.main()
