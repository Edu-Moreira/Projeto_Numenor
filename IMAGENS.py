"""
IMAGENS: fotografa site/cartao.html e grava os cartões das postagens, com 1200 x 627 pixels.

Uso, depois de PAGINA.py:
    python IMAGENS.py
"""
import shutil
import subprocess
import tempfile
from pathlib import Path

from FUNDO import PASTA

NAVEGADORES = ["google-chrome", "chromium", "chrome", r"C:\Program Files\Google\Chrome\Application\chrome.exe"]


def main(site=PASTA / "site"):
    chrome = next((c for c in map(shutil.which, NAVEGADORES) if c), None)
    if not chrome:
        raise SystemExit("Chrome não encontrado: os cartões não foram gerados.")
    site = Path(site).resolve()
    (site / "imagens").mkdir(exist_ok=True)
    for tipo in ["cota", "carteira"]:
        destino = site / "imagens" / f"{tipo}.png"
        with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as perfil:
            subprocess.run([chrome, "--headless=new", "--disable-gpu", "--hide-scrollbars", f"--user-data-dir={perfil}",
                            "--window-size=1200,627", "--virtual-time-budget=8000", f"--screenshot={destino}",
                            f"{(site / 'cartao.html').as_uri()}?tipo={tipo}"], check=True, capture_output=True, timeout=90)
        print(destino.name, destino.stat().st_size // 1024, "KB")


if __name__ == "__main__":
    main()
