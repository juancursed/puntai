"""
coverage_report.py — Cobertura de líneas y ramas del proyecto evaluado.

Prepara los argumentos de pytest-cov y resume su reporte JSON. Los archivos
temporales se guardan fuera del proyecto: este puede estar en un disco de solo
lectura (Vercel) y no debe quedar con un .coverage dentro.
"""

import importlib.util
import json
import os
from pathlib import Path

# Se mide el código del proyecto, no sus pruebas ni sus dependencias.
_OMIT = (
    "*/tests/*", "*/test/*", "*/test_*.py", "*/*_test.py", "*/conftest.py", "*/setup.py",
    "*/.venv/*", "*/venv/*", "*/env/*", "*/site-packages/*", "*/node_modules/*",
)


def is_available() -> bool:
    return importlib.util.find_spec("pytest_cov") is not None


def prepare(root: Path, work_dir: Path) -> list[str]:
    """Escribe la configuración de coverage y devuelve los argumentos para pytest."""
    config_file = work_dir / "coveragerc"
    # Dentro de root se omite por ruta relativa: si el proyecto estuviera dentro
    # de una carpeta "tests" o "venv", un patrón global lo excluiría entero.
    prefix = root.as_posix()
    omit = "\n    ".join(f"{prefix}/{pattern}" for pattern in _omit_patterns())
    config_file.write_text(
        "[run]\n"
        "branch = True\n"
        f"source =\n    {prefix}\n"
        f"omit =\n    {omit}\n"
        "[report]\n"
        # Incluye carpetas sin __init__.py: un archivo nunca importado cuenta como 0 %.
        "include_namespace_packages = True\n"
        "ignore_errors = True\n",
        encoding="utf-8",
    )
    return [
        "--cov",
        "--cov-branch",
        f"--cov-config={config_file}",
        f"--cov-report=json:{work_dir / 'coverage.json'}",
        # Un mínimo exigido por el proyecto no debe alterar la ejecución.
        "--cov-fail-under=0",
    ]


def _omit_patterns() -> list[str]:
    patterns = []
    for pattern in _OMIT:
        patterns.append(pattern)
        patterns.append(pattern.removeprefix("*/"))
    return patterns


def clean_env(env: dict, work_dir: Path) -> dict:
    """Guarda los datos en work_dir y quita la medición heredada de un pytest-cov externo."""
    cleaned = {k: v for k, v in env.items() if not k.startswith("COV_CORE_") and k != "COVERAGE_PROCESS_START"}
    cleaned["COVERAGE_FILE"] = str(work_dir / "coverage.data")
    return cleaned


def read(work_dir: Path) -> dict | None:
    """Resume el reporte de coverage, o None si no se generó."""
    try:
        data = json.loads((work_dir / "coverage.json").read_text(encoding="utf-8"))
    except (OSError, UnicodeDecodeError, json.JSONDecodeError):
        return None
    return summarize(data)


def summarize(data: dict) -> dict | None:
    """Convierte el JSON de coverage a nuestro formato."""
    totals = data.get("totals") or {}
    # Sin líneas medibles no hay cobertura que informar (no es un 0 %).
    if not totals.get("num_statements"):
        return None
    files = [
        {
            "file": name.replace(os.sep, "/").replace("\\", "/"),
            "lines": _metric(info["summary"], "covered_lines", "num_statements"),
            "branches": _metric(info["summary"], "covered_branches", "num_branches"),
            "missing_lines": info.get("missing_lines", []),
            "missing_branches": info.get("missing_branches", []),
        }
        for name, info in data.get("files", {}).items()
        if info.get("summary", {}).get("num_statements")
    ]
    return {
        "lines": _metric(totals, "covered_lines", "num_statements"),
        "branches": _metric(totals, "covered_branches", "num_branches"),
        "files": sorted(files, key=lambda f: (f["lines"]["percent"], f["file"])),
    }


def _metric(summary: dict, covered_key: str, total_key: str) -> dict:
    covered = summary.get(covered_key, 0)
    total = summary.get(total_key, 0)
    return {
        "covered": covered,
        "total": total,
        # Un archivo sin ramas no tiene porcentaje: ni 0 % ni 100 %.
        "percent": round(covered / total * 100, 1) if total else None,
    }
