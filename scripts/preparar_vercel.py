from pathlib import Path
import shutil
root = Path(__file__).resolve().parents[1]
publico = root / 'public/static'
publico.mkdir(parents=True, exist_ok=True)
for archivo in (root / 'static').iterdir():
    if archivo.is_file():
        shutil.copyfile(archivo, publico / archivo.name)

laboratorio = root / 'public/laboratorio'
shutil.copytree(root / 'laboratorio', laboratorio, dirs_exist_ok=True)
shutil.copyfile(root / 'contratos/compilado.json', laboratorio / 'compilado.json')
