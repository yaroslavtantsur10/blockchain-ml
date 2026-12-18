import "dotenv/config";
import { ethers } from "ethers";
import fs from "node:fs";
import { performance } from "node:perf_hooks";

const OUT = "reports/lr4/blockchain";
const FILE = `${OUT}/e01_raw.json`;

fs.mkdirSync(OUT, { recursive: true });

if (fs.existsSync(FILE)) {
    throw new Error("Report already exists. Do not repeat transactions.");
}

const artifact = JSON.parse(fs.readFileSync(
    "artifacts/contracts/MLRegistry.sol/MLRegistry.json",
    "utf8"
));

const deployment = JSON.parse(fs.readFileSync(
    "reports/lr2/deployment/sepolia.json",
    "utf8"
));

const local = new ethers.JsonRpcProvider(
    "http://127.0.0.1:8545"
);

const sepolia = new ethers.JsonRpcProvider(
    process.env.SEPOLIA_RPC_URL
);

if ((await local.getNetwork()).chainId !== 31337n) {
    throw new Error("Invalid local chain");
}

if ((await sepolia.getNetwork()).chainId !== 11155111n) {
    throw new Error("Invalid Sepolia chain");
}

local.pollingInterval = 100;
sepolia.pollingInterval = 1000;

const localSigner = await local.getSigner(0);

const sepoliaSigner = new ethers.Wallet(
    process.env.SEPOLIA_PRIVATE_KEY,
    sepolia
);

const factory = new ethers.ContractFactory(
    artifact.abi,
    artifact.bytecode,
    localSigner
);

const localRegistry = await factory.deploy(
    await localSigner.getAddress(),
    await localSigner.getAddress()
);

await localRegistry.waitForDeployment();

const sepoliaRegistry = new ethers.Contract(
    deployment.contracts.MLRegistry.address,
    artifact.abi,
    sepoliaSigner
);

const rows = [];

function save() {
    fs.writeFileSync(
        FILE,
        JSON.stringify(rows, null, 2)
    );
}

for (const [name, chainId, registry] of [
    ["hardhat", 31337, localRegistry],
    ["sepolia", 11155111, sepoliaRegistry]
]) {
    console.log("\nNETWORK:", name);

    for (let run = 1; run <= 5; run++) {
        const imageHash = ethers.hexlify(
            ethers.randomBytes(32)
        );

        const gas = await registry.requestAnalysis
            .estimateGas(imageHash);

        const started = performance.now();

        const tx = await registry.requestAnalysis(
            imageHash,
            { gasLimit: gas * 120n / 100n }
        );

        const row = {
            network: name,
            chainId,
            run,
            operation: "requestAnalysis",
            contractAddress: await registry.getAddress(),
            imageHash,
            transactionHash: tx.hash,
            status: "submitted"
        };

        rows.push(row);
        save();

        const receipt = await tx.wait(1, 180000);

        const seconds =
            (performance.now() - started) / 1000;

        if (!receipt || receipt.status !== 1) {
            throw new Error("Transaction not confirmed");
        }

        Object.assign(row, {
            status: "confirmed",
            seconds,
            blockNumber: receipt.blockNumber,
            gasUsed: Number(receipt.gasUsed),
            gasPriceWei: receipt.gasPrice.toString(),
            feeEth: ethers.formatEther(
                receipt.gasUsed * receipt.gasPrice
            )
        });

        save();

        console.log(
            `${run}/5 | ${seconds.toFixed(3)} s` +
            ` | gas=${row.gasUsed}` +
            ` | block=${row.blockNumber}`
        );
    }
}

console.log("\nE01 MEASUREMENTS COMPLETED");
