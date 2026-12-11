"""Comprueba las versiones instaladas antes de acceder a Internet."""
from importlib.metadata import PackageNotFoundError, version
from pathlib import Path
import sys

requirements = Path(__file__).resolve().parents[1] / 'requirements.txt'
for line in requirements.read_text().splitlines():
    if not line.strip() or line.startswith('#'):
        continue
    package, required = line.strip().split('==')
    try:
        if version(package) != required:
            raise SystemExit(1)
    except PackageNotFoundError:
        raise SystemExit(1)
sys.exit(0)
