# Publicación de CertiCadena

La versión 1.1 prepara el mismo sistema de certificados para GitHub y Vercel. La aplicación requiere MySQL/MariaDB accesible por Internet y un contrato desplegado en una red Ethereum de pruebas. Las cuentas y ETH del laboratorio local se usan en Ganache.

## Cambios de esta versión

- En Vercel la clave de sesión se recibe de SECRET_KEY y el inicio evita escribir archivos en el directorio de la aplicación.
- Los PDF se guardan en MySQL mediante archivos_certificado. El registro del certificado y su archivo se confirman en una misma transacción.
- Las cookies del despliegue requieren HTTPS y las conexiones MySQL permiten TLS con verificación de certificado.
- La configuración de red y contrato se recibe mediante CHAIN_CONFIG y RPC_URL.
- Los archivos estáticos se copian a public/static durante la compilación.
- /api/estado indica si se completaron las variables requeridas. Mientras falten, la página inicial informa la configuración pendiente.

## Preparar los servicios

1. Cree o utilice una base MySQL/MariaDB remota que admita procedimientos almacenados, triggers, claves foráneas y CHECK.
2. Importe datos/esquema.sql y después datos/migracion_nube.sql. Si su proveedor asigna otro nombre a la base, ajuste CREATE DATABASE y USE antes de importar.
3. Configure el usuario de la aplicación para conectarse a esa base. Habilite TLS según las instrucciones del proveedor.
4. Despliegue contratos/Certificados.sol desde su billetera en la red de pruebas elegida. Utilice Solidity 0.8.30, EVM Shanghai y tarifaWei igual a 1000000000000000.
5. Guarde los datos públicos de ese despliegue y un RPC HTTPS de la misma red. La aplicación emite desde la dirección que desplegó el contrato.

## GitHub

Cree el repositorio certicadena y suba los archivos de esta carpeta conservando su estructura. Revise .gitignore antes de confirmar. Los archivos .env, las claves privadas, los secretos de sesión y los datos locales permanecen en el equipo donde se ejecuta el laboratorio.

## Vercel

Importe el repositorio desde su equipo de Vercel y utilice el directorio raíz del repositorio. El archivo vercel.json indica el framework Flask. Las dependencias Python se instalan desde requirements.txt y el paso de compilación ejecuta scripts/preparar_vercel.py.

Configure estas variables en Settings → Environment Variables. Introduzca los valores privados directamente en Vercel.

| Variable | Valor requerido |
| --- | --- |
| SECRET_KEY | Valor aleatorio privado de al menos 32 caracteres |
| DB_MOTOR | mysql |
| PDF_STORAGE | mysql |
| DB_HOST | Servidor del proveedor MySQL |
| DB_PORT | Puerto del proveedor, normalmente 3306 |
| DB_NAME | Nombre real de la base |
| DB_USER | Usuario de la aplicación |
| DB_PASSWORD | Contraseña de ese usuario |
| DB_SSL | 1 para verificar el certificado TLS del servidor |
| RPC_URL | RPC HTTPS de la red Ethereum de pruebas |
| CHAIN_CONFIG | JSON con el despliegue real de su contrato |
| CONFIRMACIONES | Cantidad mínima de bloques, por ejemplo 3 en una prueba pública |

CHAIN_CONFIG contiene datos públicos del contrato. El ejemplo siguiente muestra la estructura y debe reemplazarse por los valores del despliegue real.

```json
{
  "chain_id": 560048,
  "address": "DIRECCION_DEL_CONTRATO",
  "owner": "DIRECCION_DE_LA_BILLETERA_EMISORA",
  "deployment_tx": "HASH_DEL_DESPLIEGUE",
  "deployment_block": 12345
}
```

Si su proveedor utiliza una autoridad de certificación privada, coloque el certificado público de esa autoridad en un archivo del despliegue y configure DB_SSL_CA con su ruta. Mantenga la verificación TLS activada.

## Comprobación pública

1. Abra la URL que entrega Vercel. La página debe mostrar la interfaz de CertiCadena.
2. Conecte MetaMask a la misma red del contrato y firme el ingreso.
3. Registre un alumno y un curso de prueba, prepare un certificado y firme el registro.
4. Descargue el PDF y verifique el original y una copia modificada.
5. Consulte la transacción desde el explorador público y otro cliente de red independiente.
6. Compruebe que el PDF sigue disponible después de un despliegue nuevo. El archivo se conserva en MySQL.

Un despliegue que muestra Configuración pendiente todavía requiere completar sus servicios. El enlace público se considera funcional al completar este recorrido con los servicios reales.

## Relación con el informe académico

El informe de la versión 1.0 documenta seis tablas y PDF locales. Esta ampliación agrega la relación archivos_certificado, con clave primaria y foránea codigo, y contenido LONGBLOB obligatorio. La cardinalidad con certificados es uno a uno para los documentos guardados en SQL. El contenido depende de la clave completa codigo. La huella del PDF permanece en certificados y los procedimientos existentes continúan operando.
