"""Pruebas integradas contra una EVM local. Requieren Ganache y contrato desplegado."""
import hashlib
import io
import json
import os
from pathlib import Path
import sys
import tempfile
import time
import unittest
import uuid

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from eth_account import Account
from eth_account.messages import encode_defunct
import app as modulo
import db
from web3 import Web3

# Las claves se proporcionan exclusivamente desde el entorno local de pruebas.
KEY = os.getenv('TEST_PRIVATE_KEY')
OTHER = os.getenv('TEST_OTHER_PRIVATE_KEY')
if not KEY or not OTHER:
    raise RuntimeError('Defina TEST_PRIVATE_KEY y TEST_OTHER_PRIVATE_KEY con dos cuentas de Ganache local para ejecutar estas pruebas.')


class Sistema(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        if os.getenv('DB_MOTOR','sqlite')!='mysql':
            os.environ['SQLITE_PATH']=self.temp.name+'/prueba.sqlite'
            db.inicializar()
        self.client=modulo.app.test_client()
        self.client.get('/')
        self.config=self.client.get('/api/config').get_json()
        self.csrf=self.config['csrf']
        self.web3,self.contract,_=modulo.cadena()
        assert self.web3.eth.chain_id==1337, 'Las pruebas usan exclusivamente Ganache local'
        self.suffix=uuid.uuid4().hex[:12]
        self.codigo=None

    def tearDown(self):
        self.temp.cleanup()

    def post(self,url,body):
        return self.client.post(url,json=body,headers={'X-CSRF-Token':self.csrf})

    def login(self,key=KEY):
        account=Account.from_key(key)
        challenge=self.post('/api/reto',{'direccion':account.address}).get_json()
        signature=Account.sign_message(encode_defunct(text=challenge['mensaje']),key).signature.hex()
        response=self.post('/api/ingresar',{'nonce':challenge['nonce'],'firma':signature})
        self.assertEqual(response.status_code,200,response.get_json())
        self.csrf=response.get_json()['csrf']
        return challenge,signature

    def preparar(self):
        self.login()
        a=self.post('/api/alumnos',{'carnet':self.suffix,'nombres':'Ana','apellidos':'Perez'})
        c=self.post('/api/cursos',{'nombre':'Python '+self.suffix,'horas':20})
        self.assertEqual(a.status_code,201,a.get_json());self.assertEqual(c.status_code,201,c.get_json())
        panel=self.client.get('/api/panel').get_json()
        alumno=next(x for x in panel['alumnos'] if x['carnet']==self.suffix)
        curso=next(x for x in panel['cursos'] if x['nombre']=='Python '+self.suffix)
        response=self.post('/api/certificados',{'alumno_id':alumno['id'],'curso_id':curso['id']})
        self.assertEqual(response.status_code,201,response.get_json())
        certificate=response.get_json();self.codigo=certificate['codigo']
        return certificate

    def emitir(self,cert):
        tx=self.contract.functions.registrar(bytes.fromhex(cert['codigo_hash'][2:]),bytes.fromhex(cert['documento_hash'][2:])).transact({'from':self.config['owner'],'value':int(self.config['tarifa'])})
        receipt=self.web3.eth.wait_for_transaction_receipt(tx)
        self.assertEqual(receipt.status,1)
        return Web3.to_hex(tx)

    def verificar(self,codigo,contenido):
        return self.client.post('/api/verificar',data={'codigo':codigo,'archivo':(io.BytesIO(contenido),'cert.pdf')},headers={'X-CSRF-Token':self.csrf})

    def test_01_inicio_y_configuracion(self):
        self.assertEqual(self.client.get('/').status_code,200)
        self.assertEqual(self.config['chain_id'],1337)
    def test_02_requiere_autenticacion(self):
        self.assertEqual(self.client.get('/api/panel').status_code,401)
    def test_03_requiere_csrf(self):
        self.assertEqual(self.client.post('/api/reto',json={'direccion':self.config['owner']}).status_code,403)
    def test_04_ingreso_firmado(self):
        self.login();self.assertEqual(self.client.get('/api/panel').status_code,200)
    def test_05_rechaza_firma_ajena(self):
        challenge=self.post('/api/reto',{'direccion':self.config['owner']}).get_json()
        firma=Account.sign_message(encode_defunct(text=challenge['mensaje']),OTHER).signature.hex()
        self.assertEqual(self.post('/api/ingresar',{'nonce':challenge['nonce'],'firma':firma}).status_code,401)
    def test_06_rechaza_reutilizacion_reto(self):
        challenge,signature=self.login()
        self.assertEqual(self.post('/api/ingresar',{'nonce':challenge['nonce'],'firma':signature}).status_code,401)
    def test_07_reto_vencido(self):
        reto=self.post('/api/reto',{'direccion':self.config['owner']}).get_json()
        with db.conexion() as connection: db.ejecutar(connection,'UPDATE retos SET expira=%s WHERE nonce=%s',(int(time.time())-1,reto['nonce']))
        self.assertEqual(self.post('/api/ingresar',{'nonce':reto['nonce'],'firma':'0x'}).status_code,401)
    def test_08_usuario_ajeno_sin_permiso_emision(self):
        self.login(OTHER)
        self.assertEqual(self.post('/api/cursos',{'nombre':'Curso ajeno','horas':10}).status_code,403)
    def test_09_datos_y_pdf_con_marca(self):
        cert=self.preparar();pdf=self.client.get('/api/certificados/'+cert['codigo']+'/pdf')
        self.assertEqual(pdf.status_code,200)
        self.assertEqual(hashlib.sha256(pdf.data).hexdigest(),cert['documento_hash'][2:])
        import fitz
        document=fitz.open(stream=pdf.data,filetype='pdf')
        self.assertIn('EMISOR',document[0].get_text())
    def test_10_carnet_duplicado(self):
        self.preparar()
        self.assertEqual(self.post('/api/alumnos',{'carnet':self.suffix,'nombres':'Ana','apellidos':'Perez'}).status_code,400)
    def test_11_curso_invalido(self):
        self.login();self.assertEqual(self.post('/api/cursos',{'nombre':'Error','horas':0}).status_code,400)
    def test_12_confirmacion_valida(self):
        cert=self.preparar();tx=self.emitir(cert)
        self.assertEqual(self.post('/api/certificados/'+cert['codigo']+'/confirmar',{'tx_hash':tx}).status_code,200)
        row=db.consultar('SELECT * FROM certificados WHERE codigo=%s',(cert['codigo'],),uno=True)
        self.assertEqual(row['estado'],'CONFIRMADO')
    def test_13_verificacion_original(self):
        cert=self.preparar();self.emitir(cert)
        pdf=self.client.get('/api/certificados/'+cert['codigo']+'/pdf').data
        self.assertTrue(self.verificar(cert['codigo'],pdf).get_json()['valido'])
    def test_14_archivo_alterado(self):
        cert=self.preparar();self.emitir(cert)
        pdf=self.client.get('/api/certificados/'+cert['codigo']+'/pdf').data
        self.assertFalse(self.verificar(cert['codigo'],pdf+b'alterado').get_json()['valido'])
    def test_15_confirmacion_idempotente(self):
        cert=self.preparar();tx=self.emitir(cert);url='/api/certificados/'+cert['codigo']+'/confirmar'
        self.assertEqual(self.post(url,{'tx_hash':tx}).status_code,200)
        self.assertEqual(self.post(url,{'tx_hash':tx}).status_code,200)
        rows=db.consultar("SELECT * FROM bitacora WHERE codigo=%s AND accion='CONFIRMAR'",(cert['codigo'],))
        self.assertEqual(len(rows),1)
    def test_16_rechaza_otro_recibo(self):
        cert=self.preparar()
        self.assertEqual(self.post('/api/certificados/'+cert['codigo']+'/confirmar',{'tx_hash':self.config['deployment_tx']}).status_code,400)
    def test_17_rechaza_codigo_duplicado_en_contrato(self):
        cert=self.preparar();self.emitir(cert)
        with self.assertRaises(Exception): self.emitir(cert)
    def test_18_rechaza_pago_incorrecto(self):
        cert=self.preparar()
        with self.assertRaises(Exception):
            self.contract.functions.registrar(bytes.fromhex(cert['codigo_hash'][2:]),bytes.fromhex(cert['documento_hash'][2:])).transact({'from':self.config['owner'],'value':0})
    def test_19_rechaza_emisor_ajeno_en_contrato(self):
        cert=self.preparar()
        with self.assertRaises(Exception):
            self.contract.functions.registrar(bytes.fromhex(cert['codigo_hash'][2:]),bytes.fromhex(cert['documento_hash'][2:])).transact({'from':Account.from_key(OTHER).address,'value':int(self.config['tarifa'])})
    def test_20_historial_y_bloques(self):
        cert=self.preparar();tx=self.emitir(cert)
        self.post('/api/certificados/'+cert['codigo']+'/confirmar',{'tx_hash':tx})
        self.assertEqual(len(self.client.get('/api/historial/'+cert['codigo']).get_json()),2)
        blocks=self.client.get('/api/bloques').get_json()['bloques']
        self.assertEqual(blocks[0]['anterior'],blocks[1]['hash'])
    def test_21_sql_impide_borrar_y_editar(self):
        cert=self.preparar();tx=self.emitir(cert)
        self.post('/api/certificados/'+cert['codigo']+'/confirmar',{'tx_hash':tx})
        for sql in ['DELETE FROM certificados WHERE codigo=%s',"UPDATE certificados SET documento_hash='abc' WHERE codigo=%s"]:
            with self.assertRaises(Exception):
                with db.conexion() as connection:db.ejecutar(connection,sql,(cert['codigo'],))
    def test_22_saldo_y_retiro(self):
        cert=self.preparar();self.emitir(cert)
        self.assertGreater(self.web3.eth.get_balance(self.contract.address),0)
        tx=self.contract.functions.retirar().transact({'from':self.config['owner']})
        self.web3.eth.wait_for_transaction_receipt(tx)
        self.assertEqual(self.web3.eth.get_balance(self.contract.address),0)
    def test_23_verificacion_publica_sin_sesion(self):
        cert=self.preparar();self.emitir(cert)
        pdf=self.client.get('/api/certificados/'+cert['codigo']+'/pdf').data
        self.post('/api/salir',{});self.config=self.client.get('/api/config').get_json();self.csrf=self.config['csrf']
        self.assertTrue(self.verificar(cert['codigo'],pdf).get_json()['valido'])
    def test_24_rechaza_origen_ajeno(self):
        response=self.client.post('/api/reto',json={'direccion':self.config['owner']},headers={'X-CSRF-Token':self.csrf,'Origin':'https://otro.example'})
        self.assertEqual(response.status_code,403)

if __name__=='__main__':
    unittest.main(verbosity=2)
