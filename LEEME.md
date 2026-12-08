# CertiCadena

Sistema académico para registrar y verificar certificados mediante un contrato inteligente. Autor de la entrega, Alexander Lazarte. El código usa Python, Flask, Solidity y SQL. La tarifa de emisión es 0,001 ETH más gas.

## Requisitos

- Windows, Linux o macOS con Python 3.12 o posterior y Node.js 22 LTS.
- Internet para instalar las dependencias la primera vez.
- Para la evaluación de base de datos, MySQL 8.0.16 o posterior, o MariaDB 10.4 o posterior. Las pruebas incluidas se ejecutaron con MariaDB 11.8 y SQLite.

## Inicio en Windows

1. Extraiga todo el ZIP en una carpeta.
2. Instale Python y Node.js, habilitando Python en PATH.
3. Ejecute INICIAR_WINDOWS.bat. La primera ejecución instala dependencias, compila el contrato y prepara la cadena.
4. Abra http://127.0.0.1:5000 y pulse Entrar al laboratorio.
5. Registre un alumno, un curso y prepare un certificado. Pulse Firmar y registrar.

El laboratorio utiliza cuentas públicas de desarrollo de Ganache y ETH de prueba. Conserve esos datos dentro del entorno local. En una red pública se utiliza la billetera del usuario.

## Inicio desde terminal

Abra la terminal dentro de la carpeta del proyecto y ejecute cada comando en una línea.

```sh
python -m venv .venv
```

Active el entorno. En Windows use `.venv\Scripts\activate`. En Linux o macOS use `source .venv/bin/activate`.

```sh
python -m pip install -r requirements.txt
npm install
npm run compilar
python iniciar.py
```

Abra http://127.0.0.1:5000. Ctrl+C detiene la aplicación y Ganache. La cadena se conserva en datos/cadena. El contrato se despliega en la primera ejecución. Un nuevo despliegue requiere una base de aplicación nueva o una migración explícita que mantenga separados los certificados por contrato.

## Base de datos MySQL para la evaluación

1. Inicie MySQL o MariaDB. En XAMPP, pulse Start junto a MySQL.
2. Abra phpMyAdmin, seleccione Importar y elija datos/esquema.sql. El archivo crea la base CertiCadena, seis tablas, cinco procedimientos y cuatro triggers.
3. Cree una cuenta local con permisos para esta base. Puede hacerlo en Privilegios de phpMyAdmin. Para desarrollo puede usar root de XAMPP según su configuración local.
4. Copie .env.ejemplo como .env. Cambie DB_MOTOR a mysql y complete DB_HOST, DB_PORT, DB_USER y DB_PASSWORD con sus valores.
5. Ejecute python iniciar.py y registre los datos desde la interfaz. Cada escritura de alumnos, cursos y certificados invoca el procedimiento correspondiente.

El modo SQLite permite practicar sin instalar un servidor SQL. La evaluación de procedimientos almacenados se realiza con DB_MOTOR=mysql.

## Demostración de cinco minutos

1. Ingrese con la billetera de laboratorio. El ingreso firma un reto de un solo uso.
2. Cree Ana Perez, carnet DEMO-001, y el curso Introduccion a Python, de 20 horas.
3. Prepare el certificado, revise el pago y firme el registro.
4. Descargue el PDF y copie su código.
5. Abra Verificar un PDF, cargue el archivo y consulte. Debe indicar Certificado válido.
6. Modifique una copia del archivo y vuelva a verificar. Debe informar una diferencia.
7. Muestre Historial y Explorador. Compare el hash anterior de un bloque con el hash de su predecesor.
8. En phpMyAdmin muestre las tablas, las relaciones y las rutinas. El informe contiene la normalización y el diccionario completo.

## Recuperar una operación interrumpida

Un certificado preparado conserva el PDF original. Si cancela la firma, puede volver a pulsar Registrar. Si la transacción ya se incluyó y falló la confirmación SQL, use Recuperar confirmación y pegue el hash original de su billetera. El navegador también conserva el hash enviado en localStorage bajo certicadena-CODIGO. Confirmar otra vez la misma transacción devuelve el mismo resultado y registra una sola confirmación en la bitácora.

## Billetera MetaMask

Para practicar con su propia extensión añada una red local con RPC http://127.0.0.1:8545, identificador 1337 y símbolo ETH. Importe una cuenta de prueba de Ganache. El emisor corresponde a la primera dirección de la frase de laboratorio que figura en package.json. También puede utilizar el botón Entrar al laboratorio sin instalar la extensión. Una segunda dirección puede ingresar y consultar, mientras que el contrato reserva la emisión a su propietario.

## Red pública de pruebas

La entrega incluye ejecución y capturas locales. El despliegue público queda pendiente de una billetera de pruebas y acceso a RPC. El informe presenta las pruebas de descentralización como pendientes hasta aportar evidencia de nodos y transacciones públicas.

1. Elija la red de pruebas que acepte el docente. Hoodi admite validadores abiertos y está orientada a pruebas de infraestructura. Sepolia está orientada a aplicaciones y tiene validadores permisionados. Esa diferencia importa para el criterio de acceso abierto del docente.
2. Obtenga ETH de prueba de una fuente oficial de la red elegida y configure la red en su billetera.
3. Abra Remix en https://remix.ethereum.org, cargue contratos/Certificados.sol, compile con Solidity 0.8.30 y EVM Shanghai. Despliegue desde su billetera con tarifaWei igual a 1000000000000000.
4. Cree datos/despliegue.json con chain_id, address, owner, deployment_tx y deployment_block reales. Hay un ejemplo estructural en evidencias/despliegue_verificado.json que corresponde al laboratorio.
5. En .env configure RPC_URL para la misma red y use una base nueva. Inicie python app.py, conecte MetaMask y emita un certificado.
6. Revise el contrato y la transacción en el explorador público. La interfaz muestra un enlace para Hoodi o Sepolia.
7. Para probar independencia, consulte el registro desde dos nodos de operadores distintos. Apague su aplicación y compruebe el registro desde Remix o un explorador independiente. Registre quién opera cada nodo, ubicación, hash de bloque y hora. Las evidencias locales adjuntas permiten evaluar la lógica y la interfaz.

También puede desplegar desde terminal con RPC_URL y DEPLOY_PRIVATE_KEY como variables temporales del proceso y ejecutar npm run desplegar. El script permite únicamente Ganache, Hoodi y Sepolia. Al terminar elimine la variable temporal. La aplicación firma en la billetera del usuario.

## Pruebas automáticas

Instale requirements-pruebas.txt y mantenga Ganache iniciado con un contrato recién desplegado. Las pruebas envían transacciones exclusivamente a la red 1337.

```sh
python -m unittest discover -s tests -v
```

Para comprobar MySQL use una base desechable, importe el esquema y configure DB_MOTOR y DB_NAME. Las pruebas crean registros y conservan su historial. Los resultados ejecutados se entregan en evidencias/pruebas_sqlite.txt y evidencias/pruebas_mysql.txt.

## Respaldo y restauración

Con la aplicación detenida, copie datos/app.sqlite si usa SQLite, datos/pdf, datos/despliegue.json y datos/secreto.local a un lugar privado. Para MySQL exporte la estructura, los datos, los procedimientos y los triggers desde phpMyAdmin. Para Ganache, detenga el proceso antes de copiar datos/cadena. Restaure el conjunto de una misma fecha y compruebe un certificado. En red pública preserve los PDF y la base local, y consulte las huellas que ya existen en la red.

## Organización del código

- app.py contiene rutas HTTP, autenticación, PDF y validación de recibos.
- db.py contiene conexiones, transacciones y llamadas a procedimientos.
- contratos contiene Solidity, ABI y bytecode compilado.
- datos/esquema.sql contiene las tablas, procedimientos y triggers.
- templates y static contienen la interfaz y la biblioteca ethers.
- diagramas contiene los 14 diagramas UML y el modelo entidad-relación como PNG y PlantUML editable.
- evidencias contiene capturas reales, registros de pruebas y un certificado de ejemplo.
- scripts contiene compilación y despliegue reproducibles.

## Estado de la entrega

La lógica, el contrato y la aplicación se verificaron en Ganache con MySQL/MariaDB y SQLite. El despliegue público, la independencia real de operadores, los incentivos económicos de una red real y la publicación del repositorio requieren ejecución externa adicional. La aplicación web y los PDF dependen de su servidor y sus respaldos. El anclaje de huellas aprovecha la disponibilidad de la red seleccionada.

## Repetir la prueba visual

Con la aplicación y Ganache activos, una base de aplicación vacía y las dependencias de requirements-pruebas.txt instaladas, ejecute los comandos siguientes desde la carpeta del proyecto.

```sh
python -m playwright install chromium
python tests/recorrido_web.py
```

El recorrido crea DEMO-001 y el curso Introduccion a Python, emite un certificado, verifica original y alterado y guarda capturas en evidencias. Para repetirlo utilice otra base vacía, manteniendo respaldos de la anterior. Las pruebas incluidas se ejecutaron en Linux. El archivo de inicio de Windows se proporciona para ejecutar la demostración en ese sistema.
