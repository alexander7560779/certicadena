CREATE DATABASE IF NOT EXISTS CertiCadena;
USE CertiCadena;
CREATE TABLE IF NOT EXISTS usuarios (
 id INT AUTO_INCREMENT PRIMARY KEY,
 direccion VARCHAR(42) NOT NULL UNIQUE,
 nombre VARCHAR(100) NOT NULL,
 creado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS alumnos (
 id INT AUTO_INCREMENT PRIMARY KEY,
 carnet VARCHAR(25) NOT NULL UNIQUE,
 nombres VARCHAR(100) NOT NULL,
 apellidos VARCHAR(100) NOT NULL
);
CREATE TABLE IF NOT EXISTS cursos (
 id INT AUTO_INCREMENT PRIMARY KEY,
 nombre VARCHAR(120) NOT NULL UNIQUE,
 horas INT NOT NULL CHECK (horas BETWEEN 1 AND 2000)
);
CREATE TABLE IF NOT EXISTS certificados (
 codigo VARCHAR(36) PRIMARY KEY,
 alumno_id INT NOT NULL,
 curso_id INT NOT NULL,
 usuario_id INT NOT NULL,
 documento_hash VARCHAR(64) NOT NULL,
 estado VARCHAR(12) NOT NULL DEFAULT 'PREPARADO',
 tx_hash VARCHAR(66) UNIQUE,
 bloque BIGINT,
 creado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_cert_alumno FOREIGN KEY (alumno_id) REFERENCES alumnos(id),
 CONSTRAINT fk_cert_curso FOREIGN KEY (curso_id) REFERENCES cursos(id),
 CONSTRAINT fk_cert_usuario FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
 CONSTRAINT ck_cert_estado CHECK (estado IN ('PREPARADO','CONFIRMADO')),
 CONSTRAINT ck_cert_confirmacion CHECK (
  (estado='PREPARADO' AND tx_hash IS NULL AND bloque IS NULL) OR
  (estado='CONFIRMADO' AND tx_hash IS NOT NULL AND bloque IS NOT NULL))
);
CREATE TABLE IF NOT EXISTS bitacora (
 id INT AUTO_INCREMENT PRIMARY KEY,
 usuario_id INT NOT NULL,
 codigo VARCHAR(36),
 accion VARCHAR(40) NOT NULL,
 detalle VARCHAR(255) NOT NULL,
 creado DATETIME NOT NULL DEFAULT CURRENT_TIMESTAMP,
 CONSTRAINT fk_log_usuario FOREIGN KEY (usuario_id) REFERENCES usuarios(id),
 CONSTRAINT fk_log_cert FOREIGN KEY (codigo) REFERENCES certificados(codigo)
);
CREATE TABLE IF NOT EXISTS retos (
 nonce VARCHAR(64) PRIMARY KEY,
 direccion VARCHAR(42) NOT NULL,
 mensaje TEXT NOT NULL,
 expira BIGINT NOT NULL,
 usado INT NOT NULL DEFAULT 0 CHECK (usado IN (0,1))
);

DELIMITER $$
DROP PROCEDURE IF EXISTS sp_registrar_alumno$$
CREATE PROCEDURE sp_registrar_alumno(IN p_carnet VARCHAR(25), IN p_nombres VARCHAR(100), IN p_apellidos VARCHAR(100))
BEGIN
 IF LENGTH(TRIM(p_carnet))=0 OR LENGTH(TRIM(p_nombres))=0 OR LENGTH(TRIM(p_apellidos))=0 THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Complete los datos del alumno';
 END IF;
 INSERT INTO alumnos(carnet,nombres,apellidos) VALUES(TRIM(p_carnet),TRIM(p_nombres),TRIM(p_apellidos));
END$$
DROP PROCEDURE IF EXISTS sp_registrar_curso$$
CREATE PROCEDURE sp_registrar_curso(IN p_nombre VARCHAR(120), IN p_horas INT)
BEGIN
 IF LENGTH(TRIM(p_nombre))=0 OR p_horas < 1 OR p_horas > 2000 THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Nombre u horas invalidos';
 END IF;
 INSERT INTO cursos(nombre,horas) VALUES(TRIM(p_nombre),p_horas);
END$$
DROP PROCEDURE IF EXISTS sp_preparar_certificado$$
CREATE PROCEDURE sp_preparar_certificado(IN p_codigo VARCHAR(36), IN p_alumno INT,
 IN p_curso INT, IN p_usuario INT, IN p_hash VARCHAR(64))
BEGIN
 INSERT INTO certificados(codigo,alumno_id,curso_id,usuario_id,documento_hash)
 VALUES(p_codigo,p_alumno,p_curso,p_usuario,p_hash);
 INSERT INTO bitacora(usuario_id,codigo,accion,detalle)
 VALUES(p_usuario,p_codigo,'PREPARAR','PDF generado y huella SHA-256 calculada');
END$$
DROP PROCEDURE IF EXISTS sp_confirmar_certificado$$
CREATE PROCEDURE sp_confirmar_certificado(IN p_codigo VARCHAR(36), IN p_tx VARCHAR(66),
 IN p_bloque BIGINT, IN p_usuario INT)
BEGIN
 DECLARE v_estado VARCHAR(12);
 DECLARE v_tx VARCHAR(66);
 SELECT estado,tx_hash INTO v_estado,v_tx FROM certificados
 WHERE codigo=p_codigo AND usuario_id=p_usuario FOR UPDATE;
 IF v_estado IS NULL THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Certificado inexistente';
 END IF;
 IF v_estado='CONFIRMADO' AND v_tx<>p_tx THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Otra transaccion ya fue registrada';
 END IF;
 IF v_estado='PREPARADO' THEN
  UPDATE certificados SET estado='CONFIRMADO',tx_hash=p_tx,bloque=p_bloque WHERE codigo=p_codigo;
  INSERT INTO bitacora(usuario_id,codigo,accion,detalle) VALUES(p_usuario,p_codigo,'CONFIRMAR',p_tx);
 END IF;
END$$
DROP PROCEDURE IF EXISTS sp_consultar_historial$$
CREATE PROCEDURE sp_consultar_historial(IN p_codigo VARCHAR(36))
BEGIN
 SELECT b.id,b.accion,b.detalle,b.creado,u.direccion
 FROM bitacora b JOIN usuarios u ON u.id=b.usuario_id
 WHERE b.codigo=p_codigo ORDER BY b.id;
END$$
DROP TRIGGER IF EXISTS proteger_certificado_update$$
CREATE TRIGGER proteger_certificado_update BEFORE UPDATE ON certificados FOR EACH ROW
BEGIN
 IF OLD.estado='CONFIRMADO' OR NEW.codigo<>OLD.codigo OR NEW.documento_hash<>OLD.documento_hash
 OR NEW.alumno_id<>OLD.alumno_id OR NEW.curso_id<>OLD.curso_id OR NEW.usuario_id<>OLD.usuario_id THEN
  SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Registro protegido';
 END IF;
END$$
DROP TRIGGER IF EXISTS proteger_certificado_delete$$
CREATE TRIGGER proteger_certificado_delete BEFORE DELETE ON certificados FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='El historial de certificados es permanente'; END$$
DROP TRIGGER IF EXISTS proteger_bitacora_update$$
CREATE TRIGGER proteger_bitacora_update BEFORE UPDATE ON bitacora FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Bitacora de solo adicion'; END$$
DROP TRIGGER IF EXISTS proteger_bitacora_delete$$
CREATE TRIGGER proteger_bitacora_delete BEFORE DELETE ON bitacora FOR EACH ROW
BEGIN SIGNAL SQLSTATE '45000' SET MESSAGE_TEXT='Bitacora de solo adicion'; END$$
DELIMITER ;
