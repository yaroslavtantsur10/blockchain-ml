import { network } from "hardhat";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const { ethers } = await network.connect();

const chain = await ethers.provider.getNetwork();

if (chain.chainId !== 31337n) {
    throw new Error("Local network required");
}

const [admin, author, buyer, oracle, platform] =
    await ethers.getSigners();

const output = "reports/lr4/scenario/local_deployment.json";

if (fs.existsSync(output)) {
    throw new Error("Deployment report already exists");
}

const manifestPath =
    "reports/lr3/models/model_manifest.json";

const modelHash = "0x" + crypto
    .createHash("sha256")
    .update(fs.readFileSync(manifestPath))
    .digest("hex");

const expectedHash =
    "0x649e8c56a2e9380c16e884b50025f33d3d079831d76dd8d36af04213ab392661";

if (modelHash !== expectedHash) {
    throw new Error("Model manifest hash mismatch");
}

const transactions = {};

async function deploy(name, args) {

    const contract = await ethers.deployContract(
        name, args, admin
    );

    await contract.waitForDeployment();

    const tx = contract.deploymentTransaction();
    const receipt = await tx.wait();

    if (receipt.status !== 1) {
        throw new Error("Deployment failed: " + name);
    }

    transactions[name] = {
        transactionHash: tx.hash,
        blockNumber: receipt.blockNumber,
        gasUsed: receipt.gasUsed.toString()
    };

    console.log(name + ":", await contract.getAddress());

    return contract;
}

const registry = await deploy("MLRegistry", [
    admin.address,
    oracle.address
]);

const nft = await deploy("ImageNFT", [
    admin.address,
    await registry.getAddress()
]);

const market = await deploy("Marketplace", [
    admin.address,
    await nft.getAddress(),
    platform.address
]);

const modelId = await registry.nextModelId();

const tx = await registry.connect(admin).registerModel(
    modelHash,
    "1.0.0"
);

const receipt = await tx.wait();

const model = await registry.models(modelId);

if (model.modelHash !== modelHash ||
    model.version !== "1.0.0") {
    throw new Error("Model verification failed");
}

if (!(await registry.hasRole(
    await registry.ORACLE_ROLE(),
    oracle.address
))) {
    throw new Error("Oracle role missing");
}

if ((await nft.registry()).toLowerCase() !==
    (await registry.getAddress()).toLowerCase()) {
    throw new Error("Registry link mismatch");
}

if ((await market.nft()).toLowerCase() !==
    (await nft.getAddress()).toLowerCase()) {
    throw new Error("NFT link mismatch");
}

transactions.registerModel = {
    transactionHash: tx.hash,
    blockNumber: receipt.blockNumber,
    gasUsed: receipt.gasUsed.toString()
};

const report = {
    chainId: Number(chain.chainId),
    rpcUrl: "http://127.0.0.1:8545",
    contracts: {
        MLRegistry: await registry.getAddress(),
        ImageNFT: await nft.getAddress(),
        Marketplace: await market.getAddress()
    },
    accounts: {
        admin: admin.address,
        author: author.address,
        buyer: buyer.address,
        oracle: oracle.address,
        platform: platform.address
    },
    modelId: Number(modelId),
    modelHash,
    modelVersion: "1.0.0",
    isStub: false,
    transactions,
    verified: true,
    completed: true
};

fs.mkdirSync(path.dirname(output), {
    recursive: true
});

fs.writeFileSync(
    output,
    JSON.stringify(report, null, 2)
);

console.log("CHAIN ID:", report.chainId);
console.log("MODEL ID:", report.modelId);
console.log("MODEL VERSION:", report.modelVersion);
console.log("MODEL HASH:", modelHash);
console.log("ORACLE:", oracle.address);
console.log("MODEL VERIFIED");
console.log("LOCAL DEPLOYMENT COMPLETED");
