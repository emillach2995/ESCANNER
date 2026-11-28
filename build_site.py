"""Arma la carpeta _site/ para GitHub Pages a partir de web/.

La página web/index.html está escrita para claude.ai (sin <html>/<head>); aquí se
envuelve en un documento completo. Uso: python export_web.py --portafolio ninguno && python build_site.py
"""
import shutil
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SITE = ROOT / "_site"

HEAD = ('<!doctype html><html lang="es"><head><meta charset="utf-8">'
        '<meta name="viewport" content="width=device-width,initial-scale=1,viewport-fit=cover">'
        '<meta name="description" content="Escáner de sentimiento del dólar con datos de FRED y noticias.">'
        '<style>body{margin:0}[hidden]{display:none!important}</style></head><body>')


def main():
    if SITE.exists():
        shutil.rmtree(SITE)
    SITE.mkdir()
    page = (ROOT / "web" / "index.html").read_text(encoding="utf-8")
    (SITE / "index.html").write_text(HEAD + page + "</body></html>", encoding="utf-8")
    shutil.copy(ROOT / "web" / "data.json", SITE / "data.json")
    pdf = ROOT / "docs" / "Informe_investigacion_dolar.pdf"
    if pdf.exists():
        shutil.copy(pdf, SITE / pdf.name)
    (SITE / ".nojekyll").write_text("")
    print(f"Sitio listo en {SITE}")


if __name__ == "__main__":
    main()
