USE CertiCadena;
CREATE TABLE IF NOT EXISTS archivos_certificado (
 codigo VARCHAR(36) PRIMARY KEY,
 contenido LONGBLOB NOT NULL,
 CONSTRAINT fk_archivo_cert FOREIGN KEY (codigo) REFERENCES certificados(codigo)
);
