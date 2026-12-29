"""diff_datos no debe reportar como cambio un texto que solo cambió de wrap.

IMPO devuelve el mismo artículo con los saltos de línea en otro lado: si eso cuenta
como cambio, la revisión semanal abre un PR que no tiene nada adentro (los #76, #77
y #78 de la Ley 17.613).
"""
import importlib.util
import json
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
import unittest

ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("diff_datos", ROOT / "scripts/ingest/diff_datos.py")
diff = importlib.util.module_from_spec(spec)
spec.loader.exec_module(diff)

TEXTO = ("Las remisiones de la legislación vigente al artículo 20 del decreto-ley\n"
         "Nº 15.322, de 17 de setiembre de 1982, en la redacción dada por el\n"
         "artículo 2º de la Ley N° 16.327, de 11 de noviembre de 1992.")
TEXTO_REWRAP = ("Las remisiones de la legislación vigente al artículo 20 del decreto-ley Nº 15.322, de 17 de\n"
                "setiembre de 1982, en la redacción dada por el artículo 2º de la Ley N° 16.327, de 11 de\n"
                "noviembre de 1992.")


def linea(articulo, texto, fecha, hash_valor="0" * 64):
    return json.dumps({"documento": "Ley 17.613", "articulo": articulo, "texto": texto,
                       "notas_oficiales": None, "fecha_scraping": fecha,
                       "hash_contenido": hash_valor}, ensure_ascii=False, sort_keys=True)


class CompararTest(unittest.TestCase):
    def test_wrap_distinto_no_es_un_cambio(self):
        previo = diff.cargar(linea(6, TEXTO, "2026-12-16T00:00:00Z"))
        nuevo = diff.cargar(linea(6, TEXTO_REWRAP, "2026-12-29T00:00:00Z", "1" * 64))
        self.assertEqual(diff.comparar(previo, nuevo), ([], [], []))

    def test_una_palabra_si_es_un_cambio(self):
        cambiado = TEXTO.replace("20 del decreto-ley", "21 del decreto-ley")
        previo = diff.cargar(linea(6, TEXTO, "2026-12-16T00:00:00Z"))
        nuevo = diff.cargar(linea(6, cambiado, "2026-12-29T00:00:00Z"))
        self.assertEqual(diff.comparar(previo, nuevo), ([], [], ["6"]))

    def test_agregados_y_eliminados_siguen_igual(self):
        previo = diff.cargar(linea(6, TEXTO, "2026-12-16T00:00:00Z"))
        nuevo = diff.cargar(linea(7, TEXTO, "2026-12-29T00:00:00Z"))
        self.assertEqual(diff.comparar(previo, nuevo), (["7"], ["6"], []))


@unittest.skipUnless(shutil.which("git"), "necesita git")
class RevisionSemanalTest(unittest.TestCase):
    """End to end: un re-wrap no debe abrir PR (main sale con 3, que el workflow
    interpreta como "sin cambios")."""

    def preparar_repo(self, tmp, texto_en_head, texto_en_arbol):
        repo = Path(tmp)
        (repo / "data").mkdir()
        archivo = repo / "data/ley-17613.jsonl"
        archivo.write_text(linea(6, texto_en_head, "2026-12-16T00:00:00Z") + "\n", encoding="utf-8")
        identidad = ["-c", "user.name=prueba", "-c", "user.email=prueba@example.invalid"]
        subprocess.run(["git", "init", "-q"], cwd=repo, check=True)
        subprocess.run(["git", *identidad, "add", "data"], cwd=repo, check=True)
        subprocess.run(["git", *identidad, "commit", "-q", "-m", "datos"], cwd=repo, check=True)
        archivo.write_text(linea(6, texto_en_arbol, "2026-12-29T00:00:00Z") + "\n", encoding="utf-8")
        return repo, archivo

    def correr(self, repo):
        salida = repo / "resumen.md"
        argv, cwd = sys.argv, os.getcwd()
        sys.argv = ["diff_datos.py", "--data", "data", "--out", str(salida)]
        os.chdir(repo)
        try:
            diff.main()
            return 0, salida
        except SystemExit as exc:
            return exc.code, salida
        finally:
            os.chdir(cwd)
            sys.argv = argv

    def test_re_wrap_no_abre_pr(self):
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = self.preparar_repo(tmp, TEXTO, TEXTO_REWRAP)
            codigo, salida = self.correr(repo)
        self.assertEqual(codigo, 3)  # 3 = sin cambios: el workflow no abre PR
        self.assertFalse(salida.exists())

    def test_cambio_real_abre_pr_con_el_detalle(self):
        cambiado = TEXTO.replace("20 del decreto-ley", "21 del decreto-ley")
        with tempfile.TemporaryDirectory() as tmp:
            repo, _ = self.preparar_repo(tmp, TEXTO, cambiado)
            codigo, salida = self.correr(repo)
            resumen = salida.read_text(encoding="utf-8")
        self.assertEqual(codigo, 0)
        self.assertIn("1 artículos modificados", resumen)
        self.assertIn("Art. 6", resumen)
        self.assertIn("decreto-ley", resumen)


if __name__ == "__main__":
    unittest.main()
