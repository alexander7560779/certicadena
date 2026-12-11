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
    const {PDFDocument, StandardFonts, rgb} = PDFLib;
    const document = await PDFDocument.create();
    const regular = await document.embedFont(StandardFonts.Helvetica);
    const bold = await document.embedFont(StandardFonts.HelveticaBold);
    const serif = await document.embedFont(StandardFonts.TimesRomanBold);
    const page = document.addPage([842,595]);
    const color = hex => rgb(parseInt(hex.slice(1,3),16)/255,parseInt(hex.slice(3,5),16)/255,parseInt(hex.slice(5,7),16)/255);
    const navy=color('#073574'), ink=color('#122D55'), gold=color('#EBC444'), gray=color('#58667A');
    const rect=(x,y,width,height,fill)=>page.drawRectangle({x,y,width,height,color:fill});
    const text=(value,x,y,size=12,font=regular,fill=ink)=>page.drawText(String(value),{x,y,size,font,color:fill});
    const center=(value,y,size=12,font=regular,fill=ink)=>text(value,475-font.widthOfTextAtSize(String(value),size)/2,y,size,font,fill);
    const line=(x1,y1,x2,y2,fill=gold,width=.7)=>page.drawLine({start:{x:x1,y:y1},end:{x:x2,y:y2},color:fill,thickness:width});
    const image = async filename => {
      const response = await fetch('/static/certificados/'+filename);
      if (!response.ok) throw new Error('No se pudo cargar el diseño del certificado. Actualiza la página e intenta de nuevo.');
      return document.embedJpg(await response.arrayBuffer());
    };
    const identity = await image('ubi_identidad.jpg');
    rect(0,0,842,595,color('#FCFBF7'));rect(0,0,112,595,navy);
    for(const y of [75,190,305])page.drawImage(identity,{x:0,y,width:112,height:112,opacity:.10});
    page.drawImage(identity,{x:12,y:463,width:88,height:88});rect(110,0,3,595,gold);
    text('UBI LA PAZ',56-bold.widthOfTextAtSize('UBI LA PAZ',10)/2,443,10,bold,rgb(1,1,1));
    page.drawText('CONOCIMIENTO  /  TECNOLOGÍA  /  INTEGRIDAD',{x:57,y:110,size:8,font:regular,color:rgb(1,1,1),rotate:PDFLib.degrees(90)});
    page.drawRectangle({x:133,y:84,width:687,height:489,borderColor:gold,borderWidth:.65});
    page.drawRectangle({x:139,y:90,width:675,height:477,borderColor:color('#E4E8ED'),borderWidth:.5});
    text('UNIVERSIDAD BOLIVIANA',157,541,14,bold);text('DE INFORMÁTICA',157,521,14,bold);
    text('LA PAZ  |  FORMACIÓN Y TECNOLOGÍA',157,501,9,regular,gray);
    text('CERTIFICADO',157,439,43,serif);text('D E   P A R T I C I P A C I Ó N',160,414,15);
    rect(157,397,630,2,gold);page.drawImage(identity,{x:388,y:208,width:170,height:170,opacity:.035});
    function block(value,y,size,font,maxWidth=610){
      const words=String(value).trim().split(/\s+/);let lines=[],current='';
      for(const word of words){const candidate=(current+' '+word).trim();if(font.widthOfTextAtSize(candidate,size)>maxWidth&&current){lines.push(current);current=word;}else current=candidate;}
      if(current)lines.push(current);
      if(lines.length>2||lines.some(x=>font.widthOfTextAtSize(x,size)>maxWidth)){lines=[words.join(' ')];size=Math.min(size,maxWidth/Math.max(font.widthOfTextAtSize(lines[0],1),1));}
      lines.forEach((value,index)=>center(value,y+(lines.length-1)*size*.54-index*size*1.08,size,font));
    }
    center('Se otorga el presente certificado a',372,12,regular,gray);
    const name=(student.nombres+' '+student.apellidos).trim().toLocaleLowerCase('es').replace(/(^|\s)\p{L}/gu,part=>part.toLocaleUpperCase('es'));
    block(name,330,29,serif);line(276,304,674,304);
    center('Por su participación en el curso',282,12,regular,gray);block(course.nombre,252,21,bold);
    rect(371,200,208,28,color('#EFF3F9'));center(course.horas+' HORAS ACADÉMICAS',210,10,bold);
    line(157,180,787,180,color('#D5DDE8'));
    text('REGISTRO DIGITAL VERIFICABLE',157,157,10,bold);
    text('La huella SHA-256 del PDF se registra en el contrato inteligente.',157,141,9,regular,gray);
    text('Comprueba el archivo original y su código en CertiCadena.',157,127,9,regular,gray);
    text('Proyecto académico · Diseño institucional de referencia · CertiCadena',157,106,8,regular,gray);
    page.drawCircle({x:752,y:140,size:25,borderColor:gold,borderWidth:1.3});
    text('SHA',752-bold.widthOfTextAtSize('SHA',10)/2,143,10,bold);text('256',752-regular.widthOfTextAtSize('256',10)/2,130,10);
    rect(112,0,730,65,navy);text('CÓDIGO DE CERTIFICADO',157,45,7.5,bold,gold);text(certificate.codigo,285,45,8,regular,rgb(1,1,1));
    text('BILLETERA DEL EMISOR: '+account().address,157,29,7.5,regular,rgb(1,1,1));
    text('Conserva el PDF original. Cualquier modificación cambia su huella digital.',157,15,7,regular,color('#C8D6EC'));
    document.setTitle('Certificado de participación - '+certificate.codigo);
    document.setAuthor('CertiCadena - Proyecto académico');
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
