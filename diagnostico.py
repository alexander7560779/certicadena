"""Diagnostico local sin contrasenas, claves privadas ni cambios de datos."""
import platform
from pathlib import Path
import shutil
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
print('DIAGNOSTICO CERTICADENA')
print('Sistema', platform.system())
print('Python', platform.python_version())
print('Carpeta', ROOT)
node = shutil.which('node')
print('Node.js', subprocess.check_output([node, '--version'],text=True).strip() if node else 'FALTA INSTALAR')
for filename in ['app.py','db.py','contratos/compilado.json','static/ethers.umd.min.js','node_modules/ganache/dist/node/cli.js']:
    print(filename, 'OK' if (ROOT/filename).exists() else 'PENDIENTE')
if (ROOT/'datos/despliegue.json').exists():
    print('Configuracion de cadena local guardada')
else:
    print('El primer inicio creara la configuracion de cadena')
print('Para usar el enlace de Internet abra https://certicadena.vercel.app/laboratorio/')
print('El laboratorio web guarda los registros en el navegador.')
