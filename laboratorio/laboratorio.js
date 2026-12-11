'use strict';

// Laboratorio EVM aislado por navegador. Los fondos son de desarrollo.
window.CertiLab = (() => {
  const databaseName = 'certicadena-laboratorio-v2';
  const mnemonic = 'test test test test test test test test test test test junk';
  const sessionKey = 'certicadena-laboratorio-usuario';
  let database;
  let state;
  let rpc;
  let provider;
  let artifact;
  let chainTransactions = [];
  let initialisation;
  const pdfUrls = new Map();

  function openDatabase() {
    return new Promise((resolve, reject) => {
      const opening = indexedDB.open(databaseName, 1);
      opening.onupgradeneeded = () => opening.result.createObjectStore('estado');
      opening.onsuccess = () => resolve(opening.result);
      opening.onerror = () => reject(new Error('El navegador no permite guardar datos. Abre una ventana normal de Chrome o Edge.'));
    });
  }

  function readState() {
    return new Promise((resolve, reject) => {
      const reading = database.transaction('estado').objectStore('estado').get('principal');
      reading.onsuccess = () => resolve(reading.result);
      reading.onerror = () => reject(new Error('No se pudieron leer los datos guardados.'));
    });
  }

  function saveState() {
    return new Promise((resolve, reject) => {
      const transaction = database.transaction('estado', 'readwrite');
      transaction.objectStore('estado').put(state, 'principal');
      transaction.oncomplete = () => resolve();
      transaction.onerror = () => reject(new Error('No se pudieron guardar los datos. Descarga una copia de seguridad y revisa el espacio del navegador.'));
      transaction.onabort = transaction.onerror;
    });
  }

  async function locked(action) {
    if (!navigator.locks) throw new Error('Actualiza Chrome o Edge para usar el laboratorio con guardado seguro.');
    return navigator.locks.request('certicadena-laboratorio', action);
  }

  async function rebuildChain() {
    if (rpc?.disconnect) await rpc.disconnect();
    rpc = Ganache.provider({
      wallet: {mnemonic, totalAccounts: 2, defaultBalance: 1000},
      chain: {chainId: 1337, networkId: 1337, hardfork: 'shanghai', time: new Date(state.inicio)},
      miner: {timestampIncrement: 1},
      logging: {quiet: true}
    });
    for (const raw of state.transacciones) {
      await rpc.request({method: 'eth_sendRawTransaction', params: [raw]});
    }
    chainTransactions = [...state.transacciones];
    const gateway = {
      request: async request => {
        if (request.method !== 'eth_sendRawTransaction') return rpc.request(request);
        return write(async () => {
          const hash = await rpc.request(request);
          if (!state.transacciones.includes(request.params[0])) state.transacciones.push(request.params[0]);
          chainTransactions = [...state.transacciones];
          return hash;
        });
      }
    };
    provider = new ethers.BrowserProvider(gateway, 'any', {cacheTimeout: -1});
  }

  async function refreshState() {
    const saved = await readState();
    if (saved) state = saved;
    if (!rpc || JSON.stringify(chainTransactions) !== JSON.stringify(state.transacciones)) await rebuildChain();
  }

  async function write(action) {
    return locked(async () => {
      await refreshState();
      try {
        const result = await action();
        await saveState();
        return result;
      } catch (error) {
        const saved = await readState();
        if (saved) state = saved;
        await rebuildChain();
        throw error;
      }
    });
  }

  function account() {
    return ethers.HDNodeWallet.fromPhrase(mnemonic).connect(provider);
  }

  function contract() {
    return new ethers.Contract(state.contrato, artifact.abi, provider);
  }

  async function initialise() {
    database = await openDatabase();
    const response = await fetch('/laboratorio/compilado.json');
    if (!response.ok) throw new Error('No se pudo cargar el contrato. Actualiza la página.');
    artifact = await response.json();
    await locked(async () => {
      state = await readState();
      if (!state) {
        state = {version: 2, inicio: new Date().toISOString(), contrato: null, despliegue: null,
          transacciones: [], alumnos: [], cursos: [], certificados: [], bitacora: []};
      }
      await rebuildChain();
      if (!state.contrato) {
        const wallet = account();
        const factory = new ethers.ContractFactory(artifact.abi, artifact.bytecode);
        const transaction = await factory.getDeployTransaction(ethers.parseEther('0.001'));
        const raw = await wallet.signTransaction({...transaction, nonce: 0, chainId: 1337,
          gasLimit: 3500000n, gasPrice: 2000000000n, type: 0});
        const hash = await rpc.request({method: 'eth_sendRawTransaction', params: [raw]});
        const receipt = await rpc.request({method: 'eth_getTransactionReceipt', params: [hash]});
        if (receipt.status !== '0x1') throw new Error('No se pudo preparar el contrato del laboratorio.');
        state.contrato = receipt.contractAddress;
        state.despliegue = hash;
        state.transacciones.push(raw);
        chainTransactions = [...state.transacciones];
        await saveState();
      }
    });
    return true;
  }

  function authenticated() {
    const address = sessionStorage.getItem(sessionKey);
    if (!address) throw new Error('Pulsa Entrar al laboratorio para registrar información.');
    return address;
  }

  function field(body, name, limit) {
    const value = String(body[name] ?? '').trim();
    if (!value || value.length > limit || /[\u0000-\u001f]/.test(value)) throw new Error('Revisa el campo '+name+'.');
    return value;
  }

  function log(action, detail, code = null) {
    state.bitacora.push({id: state.bitacora.length+1, accion: action, detalle: detail, codigo: code,
      direccion: account().address, creado: new Date().toISOString()});
  }

  async function makePdf(certificate, student, course) {
    const {PDFDocument, StandardFonts, rgb, degrees} = PDFLib;
    const document = await PDFDocument.create();
    const regular = await document.embedFont(StandardFonts.Helvetica);
    const bold = await document.embedFont(StandardFonts.HelveticaBold);
    const page = document.addPage([842,595]);
    const ink = rgb(0.09,0.23,0.24);
    const centered = (text, y, size, font = regular) => {
      const fitted = Math.min(size, 730 / Math.max(font.widthOfTextAtSize(text,1),1));
      page.drawText(text,{x:(842-font.widthOfTextAtSize(text,fitted))/2,y,size:fitted,font,color:ink});
    };
    page.drawRectangle({x:28,y:28,width:786,height:539,borderWidth:1,borderColor:ink});
    page.drawText('EMISOR '+account().address.slice(-10),{x:250,y:185,size:32,font:bold,rotate:degrees(25),color:rgb(.88,.92,.9)});
    centered('CERTIFICADO DE PARTICIPACIÓN',440,28,bold);
    centered('Se otorga el presente certificado a',387,14);
    centered(student.nombres+' '+student.apellidos,342,25,bold);
    centered('Por su participación en el curso',294,14);
    centered(course.nombre,259,21,bold);
    centered(course.horas+' horas académicas',224,12);
    page.drawText('Código '+certificate.codigo,{x:55,y:116,size:10,font:regular,color:ink});
    page.drawText('Emisor '+account().address,{x:55,y:96,size:9,font:regular,color:ink});
    page.drawText('Práctica académica. Verifica la huella del PDF en este laboratorio.',{x:55,y:76,size:10,font:regular,color:ink});
    document.setTitle('Certificado '+certificate.codigo);
    document.setAuthor('CertiCadena — Laboratorio');
    return document.save();
  }

  async function api(url, options = {}) {
    initialisation ||= initialise();
    await initialisation;
    await refreshState();
    const body = options.body || {};
    if (url === '/api/config') {
      const owner = account().address;
      return {modo_browser: true, chain_id: 1337, address: state.contrato, owner,
        deployment_tx: state.despliegue, abi: artifact.abi, tarifa: '1000000000000000',
        csrf: 'laboratorio', direccion: sessionStorage.getItem(sessionKey),
        saldo: await rpc.request({method:'eth_getBalance',params:[owner,'latest']}), modo:'Práctica en este navegador'};
    }
    if (url === '/api/reto') {
      const nonce = crypto.randomUUID();
      const challenge = {nonce, expira:Date.now()+300000, direccion: body.direccion, mensaje: 'Ingreso de práctica a CertiCadena\n'+location.origin+'\n'+nonce};
      sessionStorage.setItem('certicadena-reto',JSON.stringify(challenge));
      return challenge;
    }
    if (url === '/api/ingresar') {
      const challenge = JSON.parse(sessionStorage.getItem('certicadena-reto') || 'null');
      if (!challenge || Date.now()>challenge.expira || body.nonce !== challenge.nonce) throw new Error('El reto de ingreso ya se usó. Vuelve a ingresar.');
      const recovered = ethers.verifyMessage(challenge.mensaje, body.firma);
      if (recovered.toLowerCase() !== challenge.direccion.toLowerCase() || recovered.toLowerCase() !== account().address.toLowerCase()) {
        throw new Error('La firma de ingreso no coincide con la billetera de práctica.');
      }
      sessionStorage.removeItem('certicadena-reto');
      sessionStorage.setItem(sessionKey,recovered);
      await write(async () => log('INGRESAR','Firma de ingreso comprobada'));
      return {direccion: recovered,csrf:'laboratorio'};
    }
    if (url === '/api/salir') {
      sessionStorage.removeItem(sessionKey);
      return {ok:true};
    }
    if (url === '/api/verificar') {
      const code = body.get('codigo')?.trim();
      const file = body.get('archivo');
      if (!/^[0-9a-fA-F-]{36}$/.test(code || '') || !(file instanceof File) || !file.size) throw new Error('Escribe el código completo y selecciona el PDF.');
      if (file.size > 4*1024*1024) throw new Error('El archivo debe tener un máximo de 4 MB.');
      const hash = ethers.sha256(new Uint8Array(await file.arrayBuffer()));
      const record = await contract().certificados(ethers.sha256(ethers.toUtf8Bytes(code)));
      return {existe: record.fecha !== 0n, valido: record.fecha !== 0n && record.documento.toLowerCase() === hash.toLowerCase(),
        emisor:record.emisor, fecha:Number(record.fecha),documento_hash:hash.slice(2)};
    }
    if (url === '/api/bloques') {
      const last = Number(BigInt(await rpc.request({method:'eth_blockNumber',params:[]})));
      const blocks = [];
      for (let number=last; number>=Math.max(0,last-14); number--) {
        const block = await rpc.request({method:'eth_getBlockByNumber',params:['0x'+number.toString(16),false]});
        blocks.push({numero:number, hash:block.hash, anterior:block.parentHash, fecha:Number(BigInt(block.timestamp)),transacciones:block.transactions});
      }
      return {bloques:blocks,red:1337};
    }
    authenticated();
    if (url === '/api/panel') {
      return {alumnos:[...state.alumnos].reverse(),cursos:[...state.cursos].reverse(),
        certificados:[...state.certificados].reverse(),bitacora:[...state.bitacora].reverse()};
    }
    return write(async () => {
      if (url === '/api/alumnos') {
        const carnet=field(body,'carnet',25), nombres=field(body,'nombres',100), apellidos=field(body,'apellidos',100);
        if (state.alumnos.some(student=>student.carnet.toLocaleLowerCase()===carnet.toLocaleLowerCase())) throw new Error('Ese carnet ya está registrado.');
        state.alumnos.push({id:state.alumnos.length+1,carnet,nombres,apellidos});
        log('CREAR_ALUMNO','Alumno registrado');
        return {ok:true};
      }
      if (url === '/api/cursos') {
        const nombre=field(body,'nombre',120), horas=Number(body.horas);
        if (!Number.isInteger(horas) || horas<1 || horas>2000) throw new Error('Las horas deben estar entre 1 y 2000.');
        if (state.cursos.some(course=>course.nombre.toLocaleLowerCase()===nombre.toLocaleLowerCase())) throw new Error('Ese curso ya está registrado.');
        state.cursos.push({id:state.cursos.length+1,nombre,horas});
        log('CREAR_CURSO','Curso registrado');
        return {ok:true};
      }
      if (url === '/api/certificados') {
        const student=state.alumnos.find(item=>item.id===Number(body.alumno_id));
        const course=state.cursos.find(item=>item.id===Number(body.curso_id));
        if (!student || !course) throw new Error('Selecciona un alumno y un curso.');
        const certificate={codigo:crypto.randomUUID(),alumno_id:student.id,curso_id:course.id,usuario_id:1,
          nombres:student.nombres,apellidos:student.apellidos,curso:course.nombre,estado:'PREPARADO',
          tx_hash:null,bloque:null,creado:new Date().toISOString()};
        const pdf=await makePdf(certificate,student,course);
        certificate.pdf=pdf;
        certificate.documento_hash=ethers.sha256(pdf).slice(2);
        state.certificados.push(certificate);
        log('PREPARAR','PDF guardado y huella SHA-256 calculada',certificate.codigo);
        return {codigo:certificate.codigo,codigo_hash:ethers.sha256(ethers.toUtf8Bytes(certificate.codigo)),documento_hash:'0x'+certificate.documento_hash};
      }
      const match=url.match(/^\/api\/certificados\/([a-f0-9-]{36})\/confirmar$/);
      if (match) {
        const certificate=state.certificados.find(item=>item.codigo===match[1]);
        if (!certificate) throw new Error('El certificado no existe.');
        const receipt=await provider.getTransactionReceipt(body.tx_hash);
        if (!receipt || receipt.status!==1 || receipt.to?.toLowerCase()!==state.contrato.toLowerCase()) throw new Error('La transacción no pertenece al contrato del laboratorio.');
        const events=receipt.logs.filter(item=>item.address.toLowerCase()===state.contrato.toLowerCase()).map(item=>contract().interface.parseLog(item));
        const codeHash=ethers.sha256(ethers.toUtf8Bytes(certificate.codigo));
        const event=events.find(item=>item?.name==='CertificadoRegistrado' && item.args.codigo===codeHash && item.args.documento==='0x'+certificate.documento_hash && item.args.emisor.toLowerCase()===account().address.toLowerCase());
        if (!event) throw new Error('La transacción no corresponde a este certificado.');
        if (certificate.estado==='CONFIRMADO' && certificate.tx_hash!==body.tx_hash) throw new Error('El certificado tiene otra confirmación.');
        if (certificate.estado==='PREPARADO') {
          certificate.estado='CONFIRMADO';certificate.tx_hash=body.tx_hash;certificate.bloque=receipt.blockNumber;
          log('CONFIRMAR',body.tx_hash,certificate.codigo);
        }
        return {ok:true,bloque:receipt.blockNumber};
      }
      throw new Error('Operación no disponible en el laboratorio.');
    });
  }

  async function signer() {
    await api('/api/config');
    return account();
  }

  function pdfUrl(code) {
    if (!pdfUrls.has(code)) {
      const certificate=state.certificados.find(item=>item.codigo===code);
      if (!certificate) throw new Error('El PDF no existe.');
      pdfUrls.set(code,URL.createObjectURL(new Blob([certificate.pdf],{type:'application/pdf'})));
    }
    return pdfUrls.get(code);
  }

  async function backup() {
    await api('/api/config');
    const serializable={...state,certificados:state.certificados.map(item=>({...item,pdf:Array.from(item.pdf)}))};
    const link=document.createElement('a');
    const url=URL.createObjectURL(new Blob([JSON.stringify(serializable)],{type:'application/json'}));
    link.href=url;link.download='CertiCadena_respaldo_'+new Date().toISOString().slice(0,10)+'.json';link.click();
    setTimeout(()=>URL.revokeObjectURL(url),10000);
  }

  return {api,signer,pdfUrl,backup};
})();
