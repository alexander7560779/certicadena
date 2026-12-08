"""Inicia el laboratorio y la aplicacion. Conserva la cadena entre ejecuciones."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import time
import urllib.request
from dotenv import load_dotenv

ROOT=Path(__file__).resolve().parent
load_dotenv(ROOT/'.env')
os.chdir(ROOT)
processes=[]
try:
    rpc=os.getenv('RPC_URL','http://127.0.0.1:8545')
    if rpc=='http://127.0.0.1:8545':
        node=shutil.which('node')
        cli=ROOT/'node_modules/ganache/dist/node/cli.js'
        if not node or not cli.exists():
            raise RuntimeError('Instale Node.js y ejecute npm install en esta carpeta.')
        log=open(ROOT/'datos/cadena.log','a')
        child=subprocess.Popen([node,str(cli),'--wallet.mnemonic',
            'test test test test test test test test test test test junk',
            '--chain.chainId','1337','--server.host','127.0.0.1',
            '--database.dbPath','datos/cadena','--logging.quiet'],stdout=log,stderr=log)
        processes.append(child)
        ready=False
        for _ in range(60):
            if child.poll() is not None:
                raise RuntimeError('Ganache no pudo iniciar. Revise datos/cadena.log y el puerto 8545.')
            try:
                payload=json.dumps({'jsonrpc':'2.0','method':'eth_chainId','params':[],'id':1}).encode()
                request=urllib.request.Request(rpc,data=payload,headers={'Content-Type':'application/json'})
                with urllib.request.urlopen(request,timeout=1) as response:
                    if json.load(response).get('result')=='0x539':ready=True;break
            except OSError:
                time.sleep(.5)
        if not ready:raise RuntimeError('La cadena local no responde.')
        if not (ROOT/'datos/despliegue.json').exists():
            subprocess.run([node,'scripts/desplegar.cjs'],check=True)
    import app
    app.app.run(host=os.getenv('APP_HOST','127.0.0.1'),port=int(os.getenv('APP_PORT','5000')),debug=False)
except KeyboardInterrupt:
    print('\nLaboratorio detenido.')
except Exception as error:
    print('No se pudo iniciar. '+str(error))
    raise SystemExit(1)
finally:
    for child in processes:
        child.terminate()
        try:child.wait(timeout=10)
        except subprocess.TimeoutExpired:child.kill()
