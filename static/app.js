'use strict';
let config;
let signer;
let certificates = [];
let selectedCertificate;
const byId = id => document.getElementById(id);
function status(message) { byId('status').textContent = message; }
async function api(url, options = {}) {
  if (window.CertiLab) return window.CertiLab.api(url, options);
  options.headers = {...options.headers, 'X-CSRF-Token': config?.csrf || ''};
  if (options.body && !(options.body instanceof FormData)) {
    options.headers['Content-Type'] = 'application/json';
    options.body = JSON.stringify(options.body);
  }
  const response = await fetch(url, options);
  const result = await response.json();
  if (!response.ok) throw new Error(result.error || 'No se pudo completar la operación');
  return result;
}
function node(tag, text, className) {
  const element = document.createElement(tag);
  element.textContent = text;
  if (className) element.className = className;
  return element;
}
let pendingAction = false;
async function safe(action) {
  if (pendingAction) return;
  pendingAction = true;
  const buttons = [...document.querySelectorAll('button:not([data-tab])')];
  const disabled = buttons.map(button => button.disabled);
  buttons.forEach(button => button.disabled = true);
  document.body.setAttribute('aria-busy', 'true');
  try { await action(); } catch (error) { status(error.shortMessage || error.message); }
  finally {
    buttons.forEach((button,index) => button.disabled = disabled[index]);
    document.body.setAttribute('aria-busy', 'false');
    pendingAction = false;
  }
}
async function initialize() {
  config = await api('/api/config');
  byId('network').textContent = config.modo + ' · Red ' + config.chain_id;
  byId('footer-network').textContent = config.modo;
  byId('demo').hidden = config.chain_id !== 1337;
  byId('connect').hidden = Boolean(config.modo_browser);
  if (config.modo_browser && config.direccion) signer = await window.CertiLab.signer();
  byId('logout').hidden = !config.direccion;
  byId('account').textContent = config.direccion ? 'Billetera ' + config.direccion + ' · Saldo ' + ethers.formatEther(config.saldo) + ' ETH' : '';
  if (config.direccion) await refresh();
}
async function login(demo) {
  if (demo) {
    if (config.chain_id !== 1337) throw new Error('El laboratorio funciona únicamente en la red local 1337');
    const provider = config.modo_browser ? (await window.CertiLab.signer()).provider : new ethers.JsonRpcProvider('http://127.0.0.1:8545');
    if ((await provider.getNetwork()).chainId !== 1337n) throw new Error('Red local incorrecta');
    signer = ethers.HDNodeWallet.fromPhrase('test test test test test test test test test test test junk').connect(provider);
  } else {
    if (!window.ethereum) throw new Error('Instala MetaMask para conectar tu billetera o utiliza el laboratorio local');
    const provider = new ethers.BrowserProvider(window.ethereum);
    await provider.send('eth_requestAccounts', []);
    if ((await provider.getNetwork()).chainId !== BigInt(config.chain_id)) throw new Error('Selecciona en MetaMask la red ' + config.chain_id);
    signer = await provider.getSigner();
  }
  const direccion = await signer.getAddress();
  const challenge = await api('/api/reto', {method:'POST', body:{direccion}});
  const firma = await signer.signMessage(challenge.mensaje);
  const result = await api('/api/ingresar', {method:'POST', body:{nonce:challenge.nonce,firma}});
  config.csrf = result.csrf;
  await initialize();
  status('Ingreso firmado correctamente. Puedes registrar alumnos, cursos y certificados con la billetera emisora.');
}
function renderOptions(id, items, label) {
  const select = byId(id);
  select.replaceChildren(node('option', 'Seleccione una opción'));
  select.firstChild.value = '';
  for (const item of items) {
    const option = node('option', label(item)); option.value = item.id; select.append(option);
  }
}
function renderList(id, items, describe) {
  const list = byId(id); list.replaceChildren();
  if (!items.length) list.append(node('p', 'Todavía no hay registros.'));
  for (const item of items) {
    const article = node('article','');
    for (const line of describe(item)) article.append(node('p',line));
    list.append(article);
  }
}
async function refresh() {
  const data = await api('/api/panel'); certificates = data.certificados;
  renderOptions('student-select',data.alumnos,item => item.nombres+' '+item.apellidos);
  renderOptions('course-select',data.cursos,item => item.nombre);
  renderList('student-list',data.alumnos,item => [item.nombres+' '+item.apellidos,'Carnet '+item.carnet]);
  renderList('course-list',data.cursos,item => [item.nombre,item.horas+' horas académicas']);
  renderList('audit-list',data.bitacora,item => [item.accion+' · '+item.creado,item.detalle,'Usuario '+item.direccion]);
  const tbody = byId('cert-list'); tbody.replaceChildren();
  for (const certificate of certificates) {
    const row = node('tr','');
    const description = node('td',certificate.nombres+' '+certificate.apellidos);
    description.append(node('small',certificate.curso));row.append(description);
    row.append(node('td',certificate.codigo,'mono'));
    row.append(node('td',certificate.estado));
    const actions = node('td','');
    const download = node('a','Descargar PDF');
    download.href = config.modo_browser ? window.CertiLab.pdfUrl(certificate.codigo) : '/api/certificados/'+certificate.codigo+'/pdf';
    download.download = 'Certificado_'+certificate.codigo+'.pdf';
    actions.append(download);
    if (certificate.estado==='PREPARADO') {
      const register = node('button','Registrar');register.addEventListener('click',()=>showConfirmation(certificate));actions.append(register);
      const recover = node('button','Recuperar confirmación','secondary');
      recover.addEventListener('click',()=>safe(async()=>{
        const hash=prompt('Pega el hash de la transacción ya enviada. Puedes encontrarlo en tu billetera o en el explorador.');
        if (!hash) return;
        await api('/api/certificados/'+certificate.codigo+'/confirmar',{method:'POST',body:{tx_hash:hash.trim()}});
        await refresh();status('Confirmación recuperada.');
      }));actions.append(recover);
    } else {
      const code=node('small',certificate.tx_hash,'mono');actions.append(code);
      if ([560048,11155111].includes(config.chain_id)) {
        const link=node('a','Ver transacción');link.href=(config.chain_id===560048?'https://hoodi.etherscan.io/tx/':'https://sepolia.etherscan.io/tx/')+certificate.tx_hash;
        link.target='_blank';link.rel='noopener noreferrer';actions.append(link);
      }
    }
    row.append(actions);tbody.append(row);
  }
  if (!certificates.length) {const row=node('tr','');const cell=node('td','Prepara tu primer certificado.');cell.colSpan=4;row.append(cell);tbody.append(row);}
}
function showConfirmation(certificate) {
  selectedCertificate=certificate;byId('confirm-code').textContent=certificate.codigo;byId('confirm-dialog').showModal();
}
async function register() {
  if (!signer) throw new Error('Vuelve a conectar tu billetera para firmar la transacción');
  const address=await signer.getAddress();
  if (address.toLowerCase()!==config.direccion?.toLowerCase()) throw new Error('La billetera cambió. Vuelve a iniciar sesión');
  if ((await signer.provider.getNetwork()).chainId!==BigInt(config.chain_id)) throw new Error('La red de la billetera cambió');
  const contract=new ethers.Contract(config.address,config.abi,signer);
  const code=ethers.sha256(ethers.toUtf8Bytes(selectedCertificate.codigo));
  const hash='0x'+selectedCertificate.documento_hash;
  const existing=await contract.certificados(code);
  if (existing.fecha!==0n) throw new Error('El código ya está registrado. Utiliza Recuperar confirmación con el hash original');
  const transaction=await contract.registrar(code,hash,{value:BigInt(config.tarifa)});
  localStorage.setItem('certicadena-'+selectedCertificate.codigo,transaction.hash);
  status('Transacción enviada '+transaction.hash+'. Esperando confirmación…');
  await transaction.wait();
  await api('/api/certificados/'+selectedCertificate.codigo+'/confirmar',{method:'POST',body:{tx_hash:transaction.hash}});
  byId('confirm-dialog').close();await refresh();status('Certificado confirmado. Transacción '+transaction.hash);
}
async function blocks() {
  const data=await api('/api/bloques');
  renderList('block-list',data.bloques,item => ['Bloque '+item.numero,'Hash '+item.hash,'Anterior '+item.anterior,
    'Fecha '+new Date(item.fecha*1000).toLocaleString(),'Transacciones '+(item.transacciones.join(', ') || 'Sin transacciones')]);
}
for (const button of document.querySelectorAll('[data-tab]')) {
  button.addEventListener('click',()=>{
    for (const section of document.querySelectorAll('.tab')) section.hidden=section.id!==button.dataset.tab;
    for (const tab of document.querySelectorAll('[data-tab]')) tab.classList.toggle('active',tab===button);
    if (button.dataset.tab==='bloques') safe(blocks);
  });
}
for (const [formId,url] of [['student-form','/api/alumnos'],['course-form','/api/cursos']]) {
  byId(formId).addEventListener('submit',event=>{event.preventDefault();safe(async()=>{
    await api(url,{method:'POST',body:Object.fromEntries(new FormData(event.target))});event.target.reset();await refresh();status('Registro guardado.');
  });});
}
byId('certificate-form').addEventListener('submit',event=>{event.preventDefault();safe(async()=>{
  const result=await api('/api/certificados',{method:'POST',body:Object.fromEntries(new FormData(event.target))});
  await refresh();showConfirmation(certificates.find(item=>item.codigo===result.codigo));status('PDF preparado. Firma el registro cuando estés listo.');
});});
byId('verify-form').addEventListener('submit',event=>{event.preventDefault();safe(async()=>{
  const result=await api('/api/verificar',{method:'POST',body:new FormData(event.target)});
  const box=byId('verify-result');box.className=result.valido?'success':'failure';
  box.textContent=result.valido?'Certificado válido. El archivo coincide con la huella registrada por '+result.emisor:
    result.existe?'El documento fue modificado o corresponde a otro certificado.':'El código todavía no está registrado en esta cadena.';
});});
byId('connect').addEventListener('click',()=>safe(()=>login(false)));
byId('demo').addEventListener('click',()=>safe(()=>login(true)));
byId('logout').addEventListener('click',()=>safe(async()=>{await api('/api/salir',{method:'POST'});location.reload();}));
byId('refresh').addEventListener('click',()=>safe(refresh));
byId('blocks-refresh').addEventListener('click',()=>safe(blocks));
byId('confirm-cancel').addEventListener('click',()=>byId('confirm-dialog').close());
byId('confirm-send').addEventListener('click',()=>safe(async()=>{
  byId('confirm-send').disabled=true;
  try {await register();} finally {byId('confirm-send').disabled=false;}
}));
if (window.ethereum?.on) {
  window.ethereum.on('accountsChanged',()=>{signer=null;status('La cuenta cambió. Conecta de nuevo tu billetera.');});
  window.ethereum.on('chainChanged',()=>{signer=null;status('La red cambió. Revisa la red indicada y vuelve a conectar.');});
}
if (byId('backup')) byId('backup').addEventListener('click', () => safe(() => window.CertiLab.backup()));
safe(async () => {
  status(window.CertiLab ? 'Preparando el contrato de práctica y recuperando tus datos…' : 'Conectando con la red…');
  await initialize();
  status(config.direccion ? 'Sesión recuperada. Puedes continuar con tus certificados.' : 'Pulsa Entrar al laboratorio para registrar alumnos y cursos.');
});
