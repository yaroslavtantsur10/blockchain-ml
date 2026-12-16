import { network } from "hardhat";
import {
    mkdirSync,
    writeFileSync,
    existsSync
} from "node:fs";

const { ethers } = await network.connect();

const chain = await ethers.provider.getNetwork();

if (chain.chainId !== 11155111n) {
    throw new Error("Deployment allowed only on Sepolia");
}

const folder = "reports/lr2/deployment";
const output = folder + "/sepolia.json";

mkdirSync(folder, { recursive: true });

if (existsSync(output)) {
    throw new Error(
        "Deployment report already exists. Check it before redeploying."
    );
}

const [admin] = await ethers.getSigners();

const adminAddress = await admin.getAddress();
const oracleAddress = adminAddress;
const platformAddress = adminAddress;

const balanceBefore = await ethers.provider.getBalance(
    adminAddress
);

const report = {
    network: "sepolia",
    chainId: 11155111,
    deployedAt: new Date().toISOString(),
    compiler: "0.8.28",
    optimizerRuns: 200,
    admin: adminAddress,
    oracle: oracleAddress,
    platform: platformAddress,
    balanceBefore: ethers.formatEther(balanceBefore),
    contracts: {},
    completed: false
};

function saveReport() {
    writeFileSync(
        output,
        JSON.stringify(report, null, 2)
    );
}

async function deploy(name, args) {
    console.log("\nDeploying", name);

    const contract = await ethers.deployContract(
        name, args
    );

    const tx = contract.deploymentTransaction();

    report.contracts[name] = {
        constructorArgs: args,
        transactionHash: tx.hash,
        status: "pending"
    };

    saveReport();

    console.log("Transaction:", tx.hash);

    const receipt = await tx.wait(2);

    if (receipt.status !== 1) {
        throw new Error("Deployment failed: " + name);
    }

    await contract.waitForDeployment();

    const address = await contract.getAddress();

    const code = await ethers.provider.getCode(address);

    if (code === "0x") {
        throw new Error("Contract code not found");
    }

    const gasCost =
        receipt.gasUsed * receipt.gasPrice;

    report.contracts[name] = {
        address,
        constructorArgs: args,
        transactionHash: tx.hash,
        blockNumber: receipt.blockNumber,
        gasUsed: receipt.gasUsed.toString(),
        gasCostEth: ethers.formatEther(gasCost),
        explorer:
            "https://sepolia.etherscan.io/address/" +
            address,
        status: "deployed"
    };

    saveReport();

    console.log("Address:", address);
    console.log("Gas used:", receipt.gasUsed.toString());
    console.log("Cost:", ethers.formatEther(gasCost), "ETH");

    return contract;
}

console.log("Network: Sepolia");
console.log("Administrator:", adminAddress);
console.log("Balance:", ethers.formatEther(balanceBefore));

const registry = await deploy("MLRegistry", [
    adminAddress,
    oracleAddress
]);

const nft = await deploy("ImageNFT", [
    adminAddress,
    await registry.getAddress()
]);

const market = await deploy("Marketplace", [
    adminAddress,
    await nft.getAddress(),
    platformAddress
]);

if ((await nft.registry()).toLowerCase() !==
    (await registry.getAddress()).toLowerCase()) {
    throw new Error("Registry connection mismatch");
}

if ((await market.nft()).toLowerCase() !==
    (await nft.getAddress()).toLowerCase()) {
    throw new Error("NFT connection mismatch");
}

if (!(await registry.hasRole(
    await registry.ORACLE_ROLE(),
    oracleAddress
))) {
    throw new Error("Oracle role not assigned");
}

for (const contract of [registry, nft, market]) {
    if (!(await contract.hasRole(
        await contract.DEFAULT_ADMIN_ROLE(),
        adminAddress
    ))) {
        throw new Error("Administrator role missing");
    }

    if (!(await contract.hasRole(
        await contract.PAUSER_ROLE(),
        adminAddress
    ))) {
        throw new Error("Pauser role missing");
    }
}

if (await market.feeBps() !== 500n) {
    throw new Error("Unexpected initial commission");
}

const balanceAfter = await ethers.provider.getBalance(
    adminAddress
);

const totalGas = Object.values(report.contracts)
    .reduce(
        (sum, item) => sum + BigInt(item.gasUsed),
        0n
    );

report.balanceAfter = ethers.formatEther(balanceAfter);
report.balanceDifferenceEth = ethers.formatEther(
    balanceBefore - balanceAfter
);
report.totalGasUsed = totalGas.toString();
report.initialFeeBps = 500;
report.completed = true;

saveReport();

console.log("\nTotal gas:", totalGas.toString());
console.log("Remaining balance:", report.balanceAfter);
console.log("Initial platform fee: 5%");
console.log("Report:", output);
console.log("\nALL SEPOLIA DEPLOYMENT CHECKS PASSED");