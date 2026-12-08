const fs = require('node:fs');
const path = require('node:path');
const {ethers} = require('ethers');
async function main() {
  const root = path.resolve(__dirname, '..');
  const provider = new ethers.JsonRpcProvider(process.env.RPC_URL || 'http://127.0.0.1:8545');
  const network = await provider.getNetwork();
  let signer;
  if (network.chainId === 1337n) {
    signer = ethers.HDNodeWallet.fromPhrase('test test test test test test test test test test test junk').connect(provider);
  } else {
    if (!process.env.DEPLOY_PRIVATE_KEY) throw new Error('Defina DEPLOY_PRIVATE_KEY en su terminal para esta red de pruebas.');
    if (![560048n, 11155111n].includes(network.chainId)) throw new Error('Solo se permite Hoodi, Sepolia o Ganache.');
    signer = new ethers.Wallet(process.env.DEPLOY_PRIVATE_KEY, provider);
  }
  const artifact = JSON.parse(fs.readFileSync(path.join(root, 'contratos/compilado.json')));
  const contract = await new ethers.ContractFactory(artifact.abi, artifact.bytecode, signer).deploy(ethers.parseEther('0.001'));
  await contract.waitForDeployment();
  const config = {chain_id: Number(network.chainId), address: await contract.getAddress(), owner: signer.address,
    deployment_tx: contract.deploymentTransaction().hash, deployment_block: (await contract.deploymentTransaction().wait()).blockNumber};
  fs.writeFileSync(path.join(root, 'datos/despliegue.json'), JSON.stringify(config, null, 2));
  console.log(JSON.stringify(config, null, 2));
}
main().catch(error => {console.error(error.message); process.exit(1);});
