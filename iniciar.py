"""Inicia el laboratorio local con estado persistente y comprobacion de disponibilidad."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import threading
import time
import urllib.request
import webbrowser
from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT/'.env')
os.chdir(ROOT)
(ROOT/'datos').mkdir(exist_ok=True)
processes = []
log_handle = None


def rpc_request(url, method, params):
    payload = json.dumps({'jsonrpc':'2.0','method':method,'params':params,'id':1}).encode()
    request = urllib.request.Request(url,data=payload,headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(request,timeout=2) as response:
        body = json.load(response)
    if body.get('error'):
        raise RuntimeError(body['error'].get('message','Error de la cadena'))
    return body.get('result')


def open_when_ready(url):
    for _ in range(100):
        try:
            with urllib.request.urlopen(url,timeout=1) as response:
                if response.status == 200:
                    webbrowser.open(url)
                    return
        except OSError:
            time.sleep(.3)


try:
    rpc = os.getenv('RPC_URL','http://127.0.0.1:8545')
    if rpc == 'http://127.0.0.1:8545':
        try:
            ready = rpc_request(rpc,'eth_chainId',[]) == '0x539'
        except OSError:
            ready = False
        if not ready:
            node = shutil.which('node')
            cli = ROOT/'node_modules/ganache/dist/node/cli.js'
            if not node or not cli.exists():
                raise RuntimeError('Instale Node.js y ejecute INICIAR_WINDOWS.bat o npm ci en esta carpeta.')
            log_handle = open(ROOT/'datos/cadena.log','a')
            child = subprocess.Popen([node,str(cli),'--wallet.mnemonic',
                'test test test test test test test test test test test junk',
                '--chain.chainId','1337','--server.host','127.0.0.1',
                '--database.dbPath','datos/cadena','--logging.quiet'],stdout=log_handle,stderr=log_handle)
            processes.append(child)
            for _ in range(80):
                if child.poll() is not None:
                    raise RuntimeError('Ganache no pudo iniciar. Revise datos/cadena.log y el puerto 8545.')
                try:
                    ready = rpc_request(rpc,'eth_chainId',[]) == '0x539'
                    if ready:
                        break
                except OSError:
                    time.sleep(.25)
            if not ready:
                raise RuntimeError('La cadena local no responde. Revise datos/cadena.log.')
        deployment = ROOT/'datos/despliegue.json'
        if not deployment.exists():
            subprocess.run([shutil.which('node'),'scripts/desplegar.cjs'],check=True)
        config = json.loads(deployment.read_text())
        code = rpc_request(rpc,'eth_getCode',[config['address'],'latest'])
        if code in ('0x','0x0',None):
            raise RuntimeError('La cadena no contiene el contrato guardado. Restaure datos/cadena y datos/despliegue.json de una misma copia de seguridad, o extraiga el programa en otra carpeta para iniciar una practica nueva.')
    import app
    host = os.getenv('APP_HOST','127.0.0.1')
    port = int(os.getenv('APP_PORT','5000'))
    url = f'http://127.0.0.1:{port}/'
    print('CertiCadena listo en '+url,flush=True)
    if os.getenv('CERTICADENA_ABRIR_NAVEGADOR','1') == '1':
        threading.Thread(target=open_when_ready,args=(url,),daemon=True).start()
    app.app.run(host=host,port=port,debug=False)
except KeyboardInterrupt:
    print('\nLaboratorio detenido.')
except Exception as error:
    print('No se pudo iniciar. '+str(error),flush=True)
    raise SystemExit(1)
finally:
    for child in processes:
        child.terminate()
        try:
            child.wait(timeout=10)
        except subprocess.TimeoutExpired:
            child.kill()
    if log_handle:
        log_handle.close()
