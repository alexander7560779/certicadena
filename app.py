"""Aplicacion web de certificados. Ejecutar con python app.py."""
import hashlib
import hmac
import json
import os
import re
import secrets
import time
import uuid
from datetime import timedelta
from functools import wraps
from io import BytesIO
from pathlib import Path
import sqlite3

from dotenv import load_dotenv
from eth_account import Account
from eth_account.messages import encode_defunct
from flask import Flask, abort, jsonify, render_template, request, send_file, session, redirect, send_from_directory
import pymysql
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import landscape, A4
from reportlab.pdfgen import canvas
from web3 import Web3
from web3.exceptions import TransactionNotFound
from web3.logs import DISCARD
from werkzeug.exceptions import HTTPException
import db

ROOT = Path(__file__).resolve().parent
load_dotenv(ROOT / '.env')
EN_VERCEL = os.getenv('VERCEL') == '1'
PDF_EN_SQL = os.getenv('PDF_STORAGE') == 'mysql'


def configuracion_pendiente():
    if not EN_VERCEL:
        return []
    faltan = [key for key in ['SECRET_KEY', 'DB_HOST', 'DB_USER', 'DB_PASSWORD', 'RPC_URL', 'CHAIN_CONFIG']
              if not os.getenv(key)]
    if os.getenv('DB_MOTOR') != 'mysql':
        faltan.append('DB_MOTOR=mysql')
    if not PDF_EN_SQL:
        faltan.append('PDF_STORAGE=mysql')
    if os.getenv('SECRET_KEY') and len(os.getenv('SECRET_KEY')) < 32:
        faltan.append('SECRET_KEY de al menos 32 caracteres')
    if os.getenv('RPC_URL', '').startswith(('http://127.0.0.1', 'http://localhost')):
        faltan.append('RPC_URL de una red accesible por Internet')
    return faltan


secret_key = os.getenv('SECRET_KEY')
if not EN_VERCEL:
    (ROOT / 'datos/pdf').mkdir(parents=True, exist_ok=True)
    secret_path = ROOT / 'datos/secreto.local'
    try:
        descriptor = os.open(secret_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        with os.fdopen(descriptor, 'w') as handle:
            handle.write(secrets.token_hex(32))
    except FileExistsError:
        pass
    secret_key = secret_key or secret_path.read_text()

app = Flask(__name__)
if EN_VERCEL:
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=0, x_proto=1, x_host=0, x_port=0, x_prefix=0)
app.config.update(SECRET_KEY=secret_key,
    MAX_CONTENT_LENGTH=4 * 1024 * 1024, SESSION_COOKIE_HTTPONLY=True,
    SESSION_COOKIE_SAMESITE='Strict', SESSION_COOKIE_SECURE=EN_VERCEL or os.getenv('COOKIE_SECURE') == '1',
    PERMANENT_SESSION_LIFETIME=timedelta(hours=1))
if not EN_VERCEL:
    db.inicializar()


def cadena():
    config = json.loads(os.getenv('CHAIN_CONFIG') or (ROOT / 'datos/despliegue.json').read_text())
    web3 = Web3(Web3.HTTPProvider(os.getenv('RPC_URL', 'http://127.0.0.1:8545'), request_kwargs={'timeout':15}))
    if web3.eth.chain_id != config['chain_id']:
        raise ValueError('La red RPC no coincide con el despliegue')
    artifact = json.loads((ROOT / 'contratos/compilado.json').read_text())
    contract = web3.eth.contract(address=Web3.to_checksum_address(config['address']), abi=artifact['abi'])
    if not web3.eth.get_code(contract.address):
        raise ValueError('Contrato ausente. Revise la red o despliegue de nuevo en el entorno local')
    return web3, contract, config


def autenticado(function):
    @wraps(function)
    def wrapper(*args, **kwargs):
        if not session.get('usuario_id'):
            abort(401, 'Conecte su billetera y firme el ingreso')
        return function(*args, **kwargs)
    return wrapper


def emisor(function):
    @autenticado
    @wraps(function)
    def wrapper(*args, **kwargs):
        _, _, config = cadena()
        if session['direccion'].lower() != config['owner'].lower():
            abort(403, 'Esta billetera permite consultar. La emision corresponde al propietario del contrato')
        return function(*args, **kwargs)
    return wrapper


@app.before_request
def proteger_peticion():
    if configuracion_pendiente() and request.path not in ('/', '/sistema', '/api/estado') and not request.path.startswith(('/static/', '/laboratorio/')):
        abort(503, 'Complete la configuracion de la base MySQL y la red de pruebas')
    if request.method == 'POST':
        supplied = request.headers.get('X-CSRF-Token', '')
        if not supplied or not hmac.compare_digest(supplied, session.get('csrf', '')):
            abort(403, 'Actualice la pagina e intente nuevamente')
        if request.headers.get('Origin') and request.headers['Origin'] != request.host_url.rstrip('/'):
            abort(403, 'Origen no autorizado')


@app.after_request
def cabeceras(response):
    response.headers['X-Content-Type-Options'] = 'nosniff'
    response.headers['X-Frame-Options'] = 'DENY'
    response.headers['Referrer-Policy'] = 'same-origin'
    response.headers['Content-Security-Policy'] = "default-src 'self'; script-src 'self'; style-src 'self'; img-src 'self' data:; connect-src 'self' http://127.0.0.1:8545; frame-ancestors 'none'; object-src 'none'; base-uri 'self'"
    if request.path.startswith('/laboratorio/'):
        response.headers['Content-Security-Policy'] = response.headers['Content-Security-Policy'].replace("script-src 'self'", "script-src 'self' 'unsafe-eval'").replace("connect-src 'self' http://127.0.0.1:8545", "connect-src 'self' data:")
    response.headers['Cache-Control'] = 'no-store'
    return response


@app.errorhandler(Exception)
def error_response(error):
    if isinstance(error, HTTPException):
        return jsonify(error=error.description), error.code
    if isinstance(error, (ValueError, KeyError, TypeError, sqlite3.IntegrityError, pymysql.IntegrityError)):
        return jsonify(error='Datos invalidos, duplicados o incompatibles. Revise los campos y el estado del registro.'), 400
    app.logger.exception('Operacion fallida')
    return jsonify(error='Servicio temporalmente no disponible. Revise la conexion con la base y la cadena.'), 503


def dato(nombre, limite):
    value = str(request.get_json().get(nombre, '')).strip()
    if not value or len(value) > limite or any(ord(ch) < 32 for ch in value):
        abort(400, 'Revise el campo ' + nombre)
    return value


@app.get('/')
def inicio():
    if EN_VERCEL and configuracion_pendiente():
        return redirect('/laboratorio/', code=302)
    pendientes = configuracion_pendiente()
    if pendientes:
        return render_template('configuracion.html', pendientes=pendientes), 503
    session.setdefault('csrf', secrets.token_hex(32))
    return render_template('index.html')


@app.get('/laboratorio/')
@app.get('/laboratorio/<path:archivo>')
def laboratorio(archivo='index.html'):
    if archivo == 'compilado.json':
        return send_from_directory(ROOT / 'contratos', archivo)
    return send_from_directory(ROOT / 'laboratorio', archivo)


@app.get('/sistema')
def sistema():
    pendientes = configuracion_pendiente()
    if pendientes:
        return render_template('configuracion.html', pendientes=pendientes), 503
    session.setdefault('csrf', secrets.token_hex(32))
    return render_template('index.html')


@app.get('/api/estado')
def estado():
    pendientes = configuracion_pendiente()
    return jsonify(listo=not bool(pendientes), pendiente=pendientes), 503 if pendientes else 200


@app.get('/api/config')
def configuracion():
    session.setdefault('csrf', secrets.token_hex(32))
    web3, contract, config = cadena()
    artifact = json.loads((ROOT/'contratos/compilado.json').read_text())
    return jsonify(**config, abi=artifact['abi'], tarifa=str(contract.functions.tarifa().call()),
        csrf=session['csrf'], direccion=session.get('direccion'),
        saldo=str(web3.eth.get_balance(session.get('direccion') or config['owner'])),
        modo='Laboratorio local' if config['chain_id']==1337 else 'Red publica de pruebas')


@app.post('/api/reto')
def reto():
    address = Web3.to_checksum_address(dato('direccion',42))
    nonce = secrets.token_hex(32)
    expira = int(time.time()) + 300
    _, _, config = cadena()
    message = (f'Ingreso a CertiCadena\nOrigen {request.host_url.rstrip("/")}\n'
               f'Direccion {address}\nRed {config["chain_id"]}\nNonce {nonce}\nExpira {expira}')
    with db.conexion() as connection:
        db.ejecutar(connection, 'DELETE FROM retos WHERE expira < %s', (int(time.time())-600,))
        db.ejecutar(connection, 'INSERT INTO retos(nonce,direccion,mensaje,expira) VALUES(%s,%s,%s,%s)', (nonce,address,message,expira))
    return jsonify(nonce=nonce,mensaje=message)


@app.post('/api/ingresar')
def ingresar():
    body = request.get_json()
    row = db.consultar('SELECT * FROM retos WHERE nonce=%s', (body.get('nonce',''),), uno=True)
    if not row or row['usado'] or row['expira'] < time.time():
        abort(401, 'Reto vencido o utilizado')
    recovered = Account.recover_message(encode_defunct(text=row['mensaje']), signature=body.get('firma',''))
    if recovered.lower() != row['direccion'].lower():
        abort(401, 'La firma no corresponde a la billetera')
    with db.conexion() as connection:
        cursor = db.ejecutar(connection, 'UPDATE retos SET usado=1 WHERE nonce=%s AND usado=0', (row['nonce'],))
        if cursor.rowcount != 1:
            abort(401, 'Reto utilizado')
        user = db.ejecutar(connection, 'SELECT * FROM usuarios WHERE direccion=%s', (recovered,)).fetchone()
        if user is None:
            # Insercion idempotente incluso en ingresos simultaneos de una misma direccion.
            syntax = 'INSERT IGNORE' if os.getenv('DB_MOTOR','sqlite')=='mysql' else 'INSERT OR IGNORE'
            db.ejecutar(connection, syntax+' INTO usuarios(direccion,nombre) VALUES(%s,%s)', (recovered,'Usuario '+recovered[-6:]))
            user = db.ejecutar(connection, 'SELECT * FROM usuarios WHERE direccion=%s', (recovered,)).fetchone()
        user_id = user['id']
        db.ejecutar(connection, 'INSERT INTO bitacora(usuario_id,accion,detalle) VALUES(%s,%s,%s)', (user_id,'INGRESAR','Firma digital del reto validada'))
    session.clear()
    session.update(usuario_id=user_id, direccion=recovered, csrf=secrets.token_hex(32))
    session.permanent=True
    return jsonify(direccion=recovered,csrf=session['csrf'])


@app.post('/api/salir')
def salir():
    session.clear()
    return jsonify(ok=True)


@app.get('/api/panel')
@autenticado
def panel():
    return jsonify(alumnos=db.consultar('SELECT * FROM alumnos ORDER BY id DESC'),
        cursos=db.consultar('SELECT * FROM cursos ORDER BY id DESC'),
        certificados=db.consultar('SELECT c.*,a.nombres,a.apellidos,k.nombre AS curso FROM certificados c JOIN alumnos a ON a.id=c.alumno_id JOIN cursos k ON k.id=c.curso_id ORDER BY c.creado DESC'),
        bitacora=db.consultar('SELECT b.*,u.direccion FROM bitacora b JOIN usuarios u ON u.id=b.usuario_id ORDER BY b.id DESC LIMIT 100'))


@app.post('/api/alumnos')
@emisor
def alumnos():
    params = (dato('carnet',25),dato('nombres',100),dato('apellidos',100))
    with db.conexion() as connection:
        db.procedimiento(connection,'sp_registrar_alumno',params)
        db.ejecutar(connection,'INSERT INTO bitacora(usuario_id,accion,detalle) VALUES(%s,%s,%s)',(session['usuario_id'],'CREAR_ALUMNO','Alumno registrado'))
    return jsonify(ok=True),201


@app.post('/api/cursos')
@emisor
def cursos():
    nombre = dato('nombre',120)
    horas = int(request.get_json().get('horas',0))
    if not 1 <= horas <= 2000:
        abort(400,'Las horas deben estar entre 1 y 2000')
    with db.conexion() as connection:
        db.procedimiento(connection,'sp_registrar_curso',(nombre,horas))
        db.ejecutar(connection,'INSERT INTO bitacora(usuario_id,accion,detalle) VALUES(%s,%s,%s)',(session['usuario_id'],'CREAR_CURSO','Curso registrado'))
    return jsonify(ok=True),201


def crear_pdf(codigo, alumno, curso, direccion):
    buffer=BytesIO()
    pdf=canvas.Canvas(buffer,pagesize=landscape(A4), invariant=1)
    width,height=landscape(A4)
    pdf.setTitle('Certificado '+codigo)
    pdf.setAuthor('CertiCadena')
    pdf.setStrokeColor(HexColor('#193e40'))
    pdf.rect(28,28,width-56,height-56)
    pdf.saveState()
    pdf.translate(width/2,height/2)
    pdf.rotate(25)
    pdf.setFillColor(HexColor('#e1e8e5'))
    pdf.setFont('Helvetica-Bold',28)
    pdf.drawCentredString(0,0,'EMISOR '+direccion[-10:])
    pdf.restoreState()
    pdf.setFillColor(HexColor('#193e40'))
    pdf.setFont('Helvetica-Bold',29)
    pdf.drawCentredString(width/2,440,'CERTIFICADO DE PARTICIPACION')
    pdf.setFont('Helvetica',14)
    pdf.drawCentredString(width/2,387,'Se otorga el presente certificado a')
    nombre=alumno['nombres']+' '+alumno['apellidos']
    font_size=min(25,690/max(len(nombre)*0.6,1))
    pdf.setFont('Helvetica-Bold',font_size)
    pdf.drawCentredString(width/2,342,nombre)
    pdf.setFont('Helvetica',14)
    pdf.drawCentredString(width/2,294,'Por su participacion en el curso')
    pdf.setFont('Helvetica-Bold',min(21,690/max(len(curso['nombre'])*0.6,1)))
    pdf.drawCentredString(width/2,259,curso['nombre'])
    pdf.setFont('Helvetica',12)
    pdf.drawCentredString(width/2,224,str(curso['horas'])+' horas academicas')
    pdf.setFont('Helvetica',9)
    pdf.drawString(55,116,'Codigo '+codigo)
    pdf.drawString(55,96,'Emisor '+direccion)
    pdf.drawString(55,76,'Verifique este archivo en CertiCadena. La huella SHA-256 se registra en el contrato.')
    pdf.save()
    return buffer.getvalue()


@app.post('/api/certificados')
@emisor
def preparar():
    body=request.get_json()
    alumno=db.consultar('SELECT * FROM alumnos WHERE id=%s',(int(body.get('alumno_id',0)),),uno=True)
    curso=db.consultar('SELECT * FROM cursos WHERE id=%s',(int(body.get('curso_id',0)),),uno=True)
    if not alumno or not curso:
        abort(400,'Seleccione un alumno y un curso existentes')
    codigo=str(uuid.uuid4())
    contenido=crear_pdf(codigo,alumno,curso,session['direccion'])
    huella=hashlib.sha256(contenido).hexdigest()
    if PDF_EN_SQL:
        with db.conexion() as connection:
            db.procedimiento(connection,'sp_preparar_certificado',(codigo,alumno['id'],curso['id'],session['usuario_id'],huella))
            db.ejecutar(connection, 'INSERT INTO archivos_certificado(codigo,contenido) VALUES(%s,%s)', (codigo,contenido))
    else:
        path=ROOT/'datos/pdf'/f'{codigo}.pdf'
        path.write_bytes(contenido)
        try:
            with db.conexion() as connection:
                db.procedimiento(connection,'sp_preparar_certificado',(codigo,alumno['id'],curso['id'],session['usuario_id'],huella))
        except Exception:
            path.unlink(missing_ok=True)
            raise
    return jsonify(codigo=codigo,codigo_hash='0x'+hashlib.sha256(codigo.encode()).hexdigest(),documento_hash='0x'+huella),201


@app.post('/api/certificados/<codigo>/confirmar')
@emisor
def confirmar(codigo):
    row=db.consultar('SELECT * FROM certificados WHERE codigo=%s AND usuario_id=%s',(codigo,session['usuario_id']),uno=True)
    if not row:
        abort(404,'Certificado inexistente')
    web3,contract,_=cadena()
    tx_hash=dato('tx_hash',66)
    if not re.fullmatch(r'0x[0-9a-fA-F]{64}',tx_hash):
        abort(400,'Hash de transaccion invalido')
    try:
        receipt=web3.eth.get_transaction_receipt(tx_hash)
    except TransactionNotFound:
        abort(409,'Transaccion pendiente o inexistente. Espere y vuelva a confirmar')
    if receipt['status'] != 1 or (receipt['to'] or '').lower()!=contract.address.lower():
        abort(400,'La transaccion fallo o pertenece a otro contrato')
    transaction=web3.eth.get_transaction(tx_hash)
    events=contract.events.CertificadoRegistrado().process_receipt(receipt,errors=DISCARD)
    expected=hashlib.sha256(codigo.encode()).digest()
    matching=[event for event in events if bytes(event['args']['codigo'])==expected
        and bytes(event['args']['documento']).hex()==row['documento_hash']
        and event['args']['emisor'].lower()==session['direccion'].lower()]
    if not matching or transaction['from'].lower()!=session['direccion'].lower():
        abort(400,'La transaccion no corresponde al documento ni al emisor')
    required=int(os.getenv('CONFIRMACIONES','1'))
    if web3.eth.block_number-receipt['blockNumber']+1 < required:
        abort(409,'Faltan confirmaciones. Vuelva a intentar mas tarde')
    with db.conexion() as connection:
        db.procedimiento(connection,'sp_confirmar_certificado',(codigo,tx_hash,receipt['blockNumber'],session['usuario_id']))
    return jsonify(ok=True,bloque=receipt['blockNumber'])


@app.get('/api/certificados/<codigo>/pdf')
@autenticado
def descargar_pdf(codigo):
    row=db.consultar('SELECT * FROM certificados WHERE codigo=%s',(codigo,),uno=True)
    if not row:
        abort(404)
    if PDF_EN_SQL:
        archivo = db.consultar('SELECT contenido FROM archivos_certificado WHERE codigo=%s', (row['codigo'],), uno=True)
        if not archivo:
            abort(404, 'El archivo original no esta disponible en el almacenamiento SQL')
        contenido = archivo['contenido']
    else:
        path=ROOT/'datos/pdf'/f'{row["codigo"]}.pdf'
        if not path.exists():
            abort(404,'Recupere el PDF desde su copia de seguridad')
        contenido = path.read_bytes()
    if hashlib.sha256(contenido).hexdigest() != row['documento_hash']:
        abort(409, 'La copia almacenada no coincide con la huella del certificado')
    return send_file(BytesIO(contenido),mimetype='application/pdf',as_attachment=True,download_name=f'Certificado_{row["codigo"]}.pdf')



@app.post('/api/verificar')
def verificar():
    codigo=request.form.get('codigo','').strip()
    if not re.fullmatch(r'[0-9a-fA-F-]{36}',codigo):
        abort(400,'Ingrese el codigo completo del certificado')
    archivo=request.files.get('archivo')
    if not archivo:
        abort(400,'Seleccione el PDF que desea comprobar')
    contenido=archivo.read()
    huella=hashlib.sha256(contenido).digest()
    _,contract,config=cadena()
    codigo_hash=hashlib.sha256(codigo.encode()).digest()
    registro=contract.functions.certificados(codigo_hash).call()
    existe=registro[2] != 0
    coincide=existe and bytes(registro[0])==huella
    return jsonify(existe=existe,valido=coincide,documento_hash=huella.hex(),emisor=registro[1],
        fecha=registro[2],contrato=config['address'],red=config['chain_id'])


@app.get('/api/bloques')
def bloques():
    web3,_,config=cadena()
    rows=[]
    for number in range(web3.eth.block_number,max(-1,web3.eth.block_number-15),-1):
        block=web3.eth.get_block(number)
        rows.append(dict(numero=number,hash=Web3.to_hex(block['hash']),anterior=Web3.to_hex(block['parentHash']),
            fecha=block['timestamp'],transacciones=[Web3.to_hex(tx) for tx in block['transactions']]))
    return jsonify(bloques=rows,red=config['chain_id'])


@app.get('/api/historial/<codigo>')
@autenticado
def historial(codigo):
    with db.conexion() as connection:
        return jsonify(db.procedimiento(connection,'sp_consultar_historial',(codigo,)))


if __name__=='__main__':
    app.run(host=os.getenv('APP_HOST','127.0.0.1'),port=int(os.getenv('APP_PORT','5000')),debug=False)
