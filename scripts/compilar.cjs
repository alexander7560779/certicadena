const fs = require('node:fs');
const solc = require('solc');
const path = require('node:path');
const root = path.resolve(__dirname, '..');
const input = {
  language: 'Solidity',
  sources: {'Certificados.sol': {content: fs.readFileSync(path.join(root, 'contratos/Certificados.sol'), 'utf8')}},
  settings: {optimizer: {enabled: true, runs: 200}, evmVersion: 'shanghai', outputSelection: {'*': {'*': ['abi', 'evm.bytecode.object']}}}
};
const output = JSON.parse(solc.compile(JSON.stringify(input)));
for (const error of output.errors || []) {
  console.log(error.formattedMessage);
  if (error.severity === 'error') process.exit(1);
}
const result = output.contracts['Certificados.sol'].Certificados;
fs.writeFileSync(path.join(root, 'contratos/compilado.json'), JSON.stringify({abi: result.abi, bytecode: '0x' + result.evm.bytecode.object, compiler: solc.version()}, null, 2));
fs.copyFileSync(path.join(path.dirname(require.resolve('ethers')), '../dist/ethers.umd.min.js'), path.join(root, 'static/ethers.umd.min.js'));
console.log('Contrato compilado con ' + solc.version());
