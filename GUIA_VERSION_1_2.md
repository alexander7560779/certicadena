# CertiCadena 1.2 — guía de uso

## Abrir con enlace

Entre a https://certicadena.vercel.app/ y espere a que aparezca «Entrar al laboratorio».
1. Pulse Entrar al laboratorio. Se firma un reto con una cuenta de práctica.
2. Abra Alumnos, escriba carnet, nombres y apellidos y guarde.
3. Abra Cursos, escriba nombre y horas y guarde.
4. En Certificados, seleccione alumno y curso, prepare y pulse Firmar y registrar.
5. Descargue el PDF y copie su código.
6. En Verificar, pegue el código y seleccione el PDF original. El resultado debe ser válido. Un archivo cambiado se rechaza.
7. Revise Bloques y la bitácora. Descargue una copia JSON para conservar una evidencia de su práctica.

El laboratorio ejecuta el contrato Solidity original en una EVM Ganache dentro del navegador. Usa ETH de prueba sin valor monetario. Los registros y transacciones quedan en IndexedDB de ese navegador y perfil. No comparten datos entre computadoras. Borrar datos del sitio o usar modo privado puede eliminar la práctica. La copia JSON se exporta como evidencia; esta versión no tiene importación de copias. Use datos ficticios.

La cadena se reconstruye reproduciendo las transacciones firmadas guardadas. Se comprobó que sus hashes de bloque permanecen iguales después de recargar. La cuenta de práctica es pública y no debe recibir fondos reales.

## Sistema completo local

En Windows, instale Python 3.12 y Node.js 22 o una versión compatible, extraiga todo el ZIP y ejecute INICIAR_WINDOWS.bat. La primera instalación requiere Internet. Mantenga la ventana abierta. El navegador se abre cuando Flask responde en http://127.0.0.1:5000. Si falla, ejecute DIAGNOSTICO_WINDOWS.bat y conserve el mensaje.

Este modo mantiene Python/Flask, SQLite o MySQL, PDFs en servidor y Ganache como proceso separado. Para MySQL use las instrucciones SQL y configuración de LEEME.md. No borre datos/cadena ni datos/despliegue.json si quiere conservar los registros. Las mejoras de arranque se revisaron en Linux; el archivo BAT requiere comprobación en una computadora Windows.

## Red pública y MySQL remoto

La ruta /sistema conserva la modalidad completa del servidor. En Vercel requiere configurar SECRET_KEY, MySQL, RPC_URL y CHAIN_CONFIG según PUBLICAR_VERCEL.md. Actualmente esas conexiones remotas no están configuradas. El laboratorio del navegador permite la demostración académica, pero no constituye una red distribuida pública ni una base MySQL compartida. Los procedimientos almacenados y diagramas del proyecto corresponden al sistema completo.

## Cambios comprobados

Se mejoró el arranque, diagnóstico, prevención de pulsaciones repetidas, accesibilidad y adaptación móvil. Se añadió el laboratorio sin instalación con persistencia en el navegador, firma de ingreso, emisión PDF, transacción Solidity, verificación de integridad y exportación de evidencia.

El informe original describe la versión inicial. Use esta guía como anexo de actualización. Evidencias de esta revisión se incluyen en Comprobaciones.
