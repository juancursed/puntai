"""
Pruebas de uniteval.core.coverage_report y de su uso en el runner.
"""

from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from uniteval.core import coverage_report, runner

# 4 líneas medibles y 2 ramas (b == 0 verdadero y falso).
SOURCE = "def divide(a, b):\n    if b == 0:\n        return None\n    return a / b\n"
TEST_ONE_BRANCH = "from calc import divide\n\ndef test_divide():\n    assert divide(6, 2) == 3\n"
TEST_ALL = TEST_ONE_BRANCH + "\ndef test_zero():\n    assert divide(1, 0) is None\n"

needs_cov = pytest.mark.skipif(not coverage_report.is_available(), reason="pytest-cov no instalado")


def _project(base: Path, test_code: str) -> Path:
    (base / "src").mkdir(parents=True)
    (base / "tests").mkdir()
    (base / "src" / "calc.py").write_text(SOURCE, encoding="utf-8")
    (base / "tests" / "test_calc.py").write_text(test_code, encoding="utf-8")
    return base


@needs_cov
def test_run_tests_measures_lines_and_branches(tmp_path: Path):
    result = runner.run_tests(str(_project(tmp_path / "p", TEST_ONE_BRANCH)))

    assert result["summary"]["passed"] == 1
    coverage = result["coverage"]
    assert coverage["lines"] == {"covered": 3, "total": 4, "percent": 75.0}
    assert coverage["branches"] == {"covered": 1, "total": 2, "percent": 50.0}
    assert [f["file"] for f in coverage["files"]] == ["src/calc.py"]
    assert coverage["files"][0]["missing_lines"] == [3]


@needs_cov
def test_run_tests_full_coverage(tmp_path: Path):
    coverage = runner.run_tests(str(_project(tmp_path / "p", TEST_ALL)))["coverage"]
    assert coverage["lines"]["percent"] == 100.0
    assert coverage["branches"]["percent"] == 100.0


@needs_cov
def test_untested_module_counts_as_zero(tmp_path: Path):
    root = _project(tmp_path / "p", TEST_ALL)
    (root / "src" / "other.py").write_text("X = 1\nY = 2\n", encoding="utf-8")

    files = {f["file"]: f for f in runner.run_tests(str(root))["coverage"]["files"]}
    assert files["src/other.py"]["lines"]["percent"] == 0.0
    assert files["src/other.py"]["branches"]["percent"] is None


@needs_cov
def test_project_inside_a_tests_folder_is_still_measured(tmp_path: Path):
    coverage = runner.run_tests(str(_project(tmp_path / "tests" / "p", TEST_ALL)))["coverage"]
    assert coverage["lines"]["total"] == 4


@needs_cov
def test_coverage_leaves_no_files_in_the_project(tmp_path: Path):
    root = _project(tmp_path / "p", TEST_ALL)
    before = sorted(p.name for p in root.rglob("*"))
    runner.run_tests(str(root))
    assert sorted(p.name for p in root.rglob("*")) == before


@needs_cov
def test_failing_tests_still_report_coverage(tmp_path: Path):
    failing = TEST_ONE_BRANCH.replace("== 3", "== 4")
    result = runner.run_tests(str(_project(tmp_path / "p", failing)))
    assert result["summary"]["failed"] == 1
    assert result["coverage"]["lines"]["percent"] == 75.0


def test_run_tests_works_without_pytest_cov(tmp_path: Path):
    root = _project(tmp_path / "p", TEST_ALL)
    with patch("uniteval.core.coverage_report.is_available", return_value=False):
        result = runner.run_tests(str(root))
    assert result["summary"]["passed"] == 2
    assert result["coverage"] is None


def test_run_tests_retries_without_coverage_when_it_breaks_pytest(tmp_path: Path):
    commands = []

    def fake_run(cmd, **_kwargs):
        commands.append(cmd)
        if "--cov" not in cmd:
            report = next(a.split("=", 1)[1] for a in cmd if a.startswith("--json-report-file="))
            Path(report).write_text(
                '{"summary": {"total": 1, "passed": 1}, "tests": [{"nodeid": "t.py::a", "outcome": "passed"}]}',
                encoding="utf-8",
            )
        return MagicMock(stdout="", stderr="unrecognized arguments: --cov")

    with patch("uniteval.core.coverage_report.is_available", return_value=True), \
            patch("uniteval.core.runner.subprocess.run", side_effect=fake_run):
        result = runner.run_tests(str(tmp_path))

    assert result["summary"]["passed"] == 1
    assert result["coverage"] is None
    assert any("--cov" in cmd for cmd in commands)


def test_read_returns_none_for_missing_or_broken_report(tmp_path: Path):
    assert coverage_report.read(tmp_path) is None
    (tmp_path / "coverage.json").write_text("{roto", encoding="utf-8")
    assert coverage_report.read(tmp_path) is None


def test_summarize_without_statements_is_none():
    assert coverage_report.summarize({"totals": {"num_statements": 0}, "files": {}}) is None


def test_clean_env_drops_inherited_coverage(tmp_path: Path):
    env = coverage_report.clean_env(
        {"PATH": "x", "COV_CORE_SOURCE": "y", "COVERAGE_PROCESS_START": "z"}, tmp_path,
    )
    assert set(env) == {"PATH", "COVERAGE_FILE"}
