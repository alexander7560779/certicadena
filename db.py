"""Persistencia SQL. MySQL usa procedimientos almacenados en las escrituras del dominio."""
import os
import sqlite3
from contextlib import contextmanager
from pathlib import Path
import pymysql

ROOT = Path(__file__).resolve().parent

@contextmanager
def conexion():
    if os.getenv('DB_MOTOR', 'sqlite') == 'mysql':
        tls = None
        if os.getenv('DB_SSL') == '1':
            import ssl
            tls = ssl.create_default_context(cafile=os.getenv('DB_SSL_CA') or None)
        connection = pymysql.connect(host=os.getenv('DB_HOST', '127.0.0.1'),
            port=int(os.getenv('DB_PORT', '3306')), user=os.getenv('DB_USER', 'certicadena'),
            password=os.getenv('DB_PASSWORD', ''), database=os.getenv('DB_NAME', 'CertiCadena'),
            cursorclass=pymysql.cursors.DictCursor, autocommit=False,
            connect_timeout=8, read_timeout=15, write_timeout=15, ssl=tls)
    else:
        connection = sqlite3.connect(os.getenv('SQLITE_PATH', str(ROOT / 'datos/app.sqlite')), timeout=20)
        connection.row_factory = sqlite3.Row
        connection.execute('PRAGMA foreign_keys=ON')
    try:
        yield connection
        connection.commit()
    except Exception:
        connection.rollback()
        raise
    finally:
        connection.close()


def ejecutar(connection, sql, params=()):
    cursor = connection.cursor()
    if isinstance(connection, sqlite3.Connection):
        sql = sql.replace('%s', '?')
    cursor.execute(sql, params)
    return cursor


def consultar(sql, params=(), uno=False):
    with conexion() as connection:
        cursor = ejecutar(connection, sql, params)
        if uno:
            row = cursor.fetchone()
            return dict(row) if row else None
        return [dict(row) for row in cursor.fetchall()]


def procedimiento(connection, nombre, params):
    if not isinstance(connection, sqlite3.Connection):
        cursor = connection.cursor()
        cursor.callproc(nombre, params)
        rows = cursor.fetchall()
        while cursor.nextset():
            pass
        return rows
    # El modo portatil conserva las mismas operaciones y transacciones.
    if nombre == 'sp_registrar_alumno':
        ejecutar(connection, 'INSERT INTO alumnos(carnet,nombres,apellidos) VALUES(%s,%s,%s)', params)
    elif nombre == 'sp_registrar_curso':
        ejecutar(connection, 'INSERT INTO cursos(nombre,horas) VALUES(%s,%s)', params)
    elif nombre == 'sp_preparar_certificado':
        codigo, alumno, curso, usuario, huella = params
        ejecutar(connection, 'INSERT INTO certificados(codigo,alumno_id,curso_id,usuario_id,documento_hash) VALUES(%s,%s,%s,%s,%s)', params)
        ejecutar(connection, 'INSERT INTO bitacora(usuario_id,codigo,accion,detalle) VALUES(%s,%s,%s,%s)',
                 (usuario, codigo, 'PREPARAR', 'PDF generado y huella SHA-256 calculada'))
    elif nombre == 'sp_confirmar_certificado':
        codigo, tx, bloque, usuario = params
        cursor = ejecutar(connection, "UPDATE certificados SET estado='CONFIRMADO',tx_hash=%s,bloque=%s WHERE codigo=%s AND usuario_id=%s AND estado='PREPARADO'", (tx,bloque,codigo,usuario))
        if cursor.rowcount:
            ejecutar(connection, 'INSERT INTO bitacora(usuario_id,codigo,accion,detalle) VALUES(%s,%s,%s,%s)', (usuario,codigo,'CONFIRMAR',tx))
        else:
            row = ejecutar(connection, 'SELECT tx_hash FROM certificados WHERE codigo=%s AND usuario_id=%s', (codigo,usuario)).fetchone()
            if row is None or row['tx_hash'] != tx:
                raise ValueError('Confirmacion incompatible')
    elif nombre == 'sp_consultar_historial':
        return [dict(r) for r in ejecutar(connection, 'SELECT b.id,b.accion,b.detalle,b.creado,u.direccion FROM bitacora b JOIN usuarios u ON u.id=b.usuario_id WHERE b.codigo=%s ORDER BY b.id', params).fetchall()]
    return []


def inicializar():
    if os.getenv('DB_MOTOR', 'sqlite') == 'mysql':
        return  # Importar datos/esquema.sql antes de iniciar.
    with conexion() as connection:
        sql = (ROOT / 'datos/esquema.sql').read_text()
        sql = sql[sql.index('CREATE TABLE'):sql.index('DELIMITER $$')]
        sql = sql.replace('INT AUTO_INCREMENT PRIMARY KEY', 'INTEGER PRIMARY KEY AUTOINCREMENT')
        connection.executescript(sql.replace('CREATE INDEX ', 'CREATE INDEX IF NOT EXISTS '))
        connection.executescript("""
        CREATE TRIGGER IF NOT EXISTS proteger_certificado_update BEFORE UPDATE ON certificados
        WHEN OLD.estado='CONFIRMADO' OR NEW.codigo<>OLD.codigo OR NEW.documento_hash<>OLD.documento_hash
        OR NEW.alumno_id<>OLD.alumno_id OR NEW.curso_id<>OLD.curso_id OR NEW.usuario_id<>OLD.usuario_id
        BEGIN SELECT RAISE(ABORT,'Registro protegido'); END;
        CREATE TRIGGER IF NOT EXISTS proteger_certificado_delete BEFORE DELETE ON certificados
        BEGIN SELECT RAISE(ABORT,'Historial permanente'); END;
        CREATE TRIGGER IF NOT EXISTS proteger_bitacora_update BEFORE UPDATE ON bitacora
        BEGIN SELECT RAISE(ABORT,'Bitacora de solo adicion'); END;
        CREATE TRIGGER IF NOT EXISTS proteger_bitacora_delete BEFORE DELETE ON bitacora
        BEGIN SELECT RAISE(ABORT,'Bitacora de solo adicion'); END;
        """)
