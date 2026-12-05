"""
Pruebas de la ejecución en proceso y de las rutas de diagnóstico de uniteval.core.runner.
"""

import os
import subprocess
import sys
from pathlib import Path
from unittest.mock import MagicMock, patch

from uniteval.core import runner


def _proyecto(tmp_path: Path) -> Path:
    """Proyecto mínimo con una prueba que pasa y otra que falla."""
    (tmp_path / "calculos_diag.py").write_text("def sumar(a, b):\n    return a + b\n", encoding="utf-8")
    (tmp_path / "test_calculos_diag.py").write_text(
        "from calculos_diag import sumar\n\n"
        "def test_pasa():\n    assert sumar(2, 3) == 5\n\n"
        "def test_falla():\n    assert sumar(2, 3) == 6\n",
        encoding="utf-8",
    )
    return tmp_path


def test_run_in_process_ejecuta_pytest_y_restaura_el_entorno(tmp_path: Path):
    proyecto = _proyecto(tmp_path)
    cwd, path, bytecode = os.getcwd(), list(sys.path), sys.dont_write_bytecode

    report = runner._run_in_process(proyecto)

    resultados = {t["nodeid"].split("::")[-1]: t["outcome"] for t in report["tests"]}
    assert resultados == {"test_pasa": "passed", "test_falla": "failed"}
    # El servidor sigue funcionando después: se restauran directorio, sys.path y bytecode.
    assert (os.getcwd(), sys.path, sys.dont_write_bytecode) == (cwd, path, bytecode)


def test_run_in_process_sin_plugin_json_devuelve_none(tmp_path: Path):
    with patch.dict(sys.modules, {"pytest_jsonreport.plugin": None}):
        assert runner._run_in_process(tmp_path) is None


def test_run_in_process_devuelve_none_si_pytest_lanza_excepcion(tmp_path: Path):
    cwd = os.getcwd()
    with patch("pytest.main", side_effect=RuntimeError("fallo interno")):
        assert runner._run_in_process(tmp_path) is None
    assert os.getcwd() == cwd


def test_failure_message_distingue_proyecto_sin_pruebas(tmp_path: Path):
    mensaje = runner._failure_message(tmp_path, {"exitcode": 5}, [])
    assert "no encontró pruebas" in mensaje


def test_failure_message_muestra_errores_de_carga(tmp_path: Path):
    report = {"exitcode": 2, "collectors": [{"outcome": "failed", "nodeid": "test_x.py", "longrepr": "SyntaxError"}]}
    mensaje = runner._failure_message(tmp_path, report, [])
    assert "código de salida 2" in mensaje
    assert "Error al cargar test_x.py" in mensaje
    assert "SyntaxError" in mensaje


def test_parse_text_output_ignora_lineas_sin_nodeid():
    salida = "collected 2 items\ntests/test_a.py::test_ok PASSED\ntests/test_a.py::test_mal FAILED\n1 failed, 1 passed\n"
    resultado = runner._parse_text_output(salida)
    assert resultado["summary"] == {"total": 2, "passed": 1, "failed": 1, "error": 0, "skipped": 0}
    assert [t["function"] for t in resultado["tests"]] == ["test_ok", "test_mal"]


def test_environment_report_lista_archivos_y_versiones(tmp_path: Path):
    (tmp_path / "test_a.py").write_text("", encoding="utf-8")
    (tmp_path / "__pycache__").mkdir()
    (tmp_path / "__pycache__" / "test_a.cpython-312.pyc").write_bytes(b"")
    sondeo = MagicMock(returncode=0, stdout="8.3.3\n", stderr="")
    with patch("uniteval.core.runner.subprocess.run", return_value=sondeo):
        datos = runner.environment_report(tmp_path)

    assert datos["project_exists"] is True
    assert datos["project_files"] == ["test_a.py"]  # sin __pycache__
    assert set(datos["modules"]) == {"pytest", "pytest_jsonreport", "pytest_cov"}
    assert datos["subprocess_probe"] == {"returncode": 0, "output": "8.3.3"}


def test_environment_report_informa_errores(tmp_path: Path):
    faltante = tmp_path / "no_existe"
    with patch("uniteval.core.runner.subprocess.run", side_effect=OSError("sin intérprete")):
        datos = runner.environment_report(faltante)

    assert datos["project_exists"] is False
    assert datos["project_files"] == []
    assert datos["subprocess_probe"] == {"error": "sin intérprete"}


def test_environment_report_reporta_modulos_faltantes(tmp_path: Path):
    with patch.dict(sys.modules, {"pytest_cov": None}), \
            patch("uniteval.core.runner.subprocess.run", side_effect=subprocess.TimeoutExpired("python", 30)):
        datos = runner.environment_report(tmp_path)

    assert datos["modules"]["pytest_cov"].startswith("no disponible")
    assert "error" in datos["subprocess_probe"]


def test_debug_run_resume_cada_intento(tmp_path: Path):
    reporte = {"tests": [{"outcome": "passed"}, {"outcome": "failed"}, {"outcome": "passed"}]}
    proceso = MagicMock(returncode=1, stdout="salida", stderr="")
    intentos = [(proceso, reporte, None), RuntimeError("sin pytest")]
    final = {
        "runner": "subprocess",
        "summary": {"total": 1},
        "tests": [{"name": "test_a", "outcome": "passed", "message": "", "extra": 1}],
    }
    with patch("uniteval.core.runner._subprocess_attempt", side_effect=intentos), \
            patch("uniteval.core.runner._run_in_process", return_value=reporte), \
            patch("uniteval.core.runner.run_tests", return_value=final):
        datos = runner.debug_run(tmp_path)

    subproceso, con_plugin, en_proceso = datos["intentos"]
    assert subproceso["resultados"] == {"passed": 2, "failed": 1}
    assert subproceso["pruebas_en_reporte"] == 3
    assert con_plugin["excepcion"] == "RuntimeError('sin pytest')"
    assert en_proceso["reporte_json"] is True
    assert datos["resultado_final"]["primeras_pruebas"] == [{"name": "test_a", "outcome": "passed", "message": ""}]


def test_debug_run_registra_fallo_en_proceso(tmp_path: Path):
    with patch("uniteval.core.runner._subprocess_attempt", side_effect=RuntimeError("x")), \
            patch("uniteval.core.runner._run_in_process", side_effect=RuntimeError("en proceso")), \
            patch("uniteval.core.runner.run_tests", return_value={"error": "sin pruebas"}):
        datos = runner.debug_run(tmp_path)

    assert datos["intentos"][2]["excepcion"] == "RuntimeError('en proceso')"
    assert datos["resultado_final"]["error"] == "sin pruebas"
    assert datos["resultado_final"]["primeras_pruebas"] == []
