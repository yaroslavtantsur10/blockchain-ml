import { ethers } from "ethers";
import fs from "node:fs";

const local = new ethers.JsonRpcProvider(
    "http://127.0.0.1:8545"
);

const base = new ethers.JsonRpcProvider(
    "https://mainnet.base.org"
);

if ((await local.getNetwork()).chainId !== 31337n) {
    throw new Error("Expected local Hardhat");
}

if ((await base.getNetwork()).chainId !== 8453n) {
    throw new Error("Expected Base Mainnet");
}

const output = "reports/lr4/cost/e13_base_fee_estimates.json";

if (fs.existsSync(output)) {
    throw new Error(
        "Estimate already exists. Do not overwrite it."
    );
}

const runs = JSON.parse(fs.readFileSync(
    "reports/lr4/scenario/e04_raw.json",
    "utf8"
));

const operations = [
    "request", "decision", "mint",
    "approve", "listing", "buy"
];

const oracle = new ethers.Contract(
    "0x420000000000000000000000000000000000000F",
    [
        "function getL1Fee(bytes) view returns (uint256)",
        "function getOperatorFee(uint256) view returns (uint256)"
    ],
    base
);

const block = await base.getBlock("latest");

const priceHex = await base.send(
    "eth_gasPrice", []
);

const gasPrice = BigInt(priceHex);

const rows = [];

function save() {
    fs.mkdirSync("reports/lr4/cost", { recursive: true });

    fs.writeFileSync(
        output,
        JSON.stringify({
            network: "base",
            chainId: 8453,
            blockNumber: block.number,
            blockTimestamp: block.timestamp,
            observedAtUtc: new Date().toISOString(),
            gasPriceWei: gasPrice.toString(),
            note:
                "Estimate using local Hardhat gas and unsigned sample transactions; not actual Base execution.",
            rows
        }, null, 2)
    );
}

for (const run of runs) {
    for (const name of operations) {
        const measurement = run.transactions[name];

        const localTx = await local.getTransaction(
            measurement.hash
        );

        if (!localTx || localTx.type !== 2 || !localTx.to) {
            throw new Error(
                `Local transaction unavailable: scenario ${run.scenario}, ${name}`
            );
        }

        const gasUsed = BigInt(measurement.gas);

        const sample = ethers.Transaction.from({
            type: 2,
            chainId: 8453,
            nonce: localTx.nonce,
            to: localTx.to,
            value: localTx.value,
            data: localTx.data,
            gasLimit: localTx.gasLimit,
            maxFeePerGas: gasPrice,
            maxPriorityFeePerGas: 0,
            accessList: []
        });

        const l1Fee = await oracle.getL1Fee(
            sample.unsignedSerialized,
            { blockTag: block.number }
        );

        const operatorFee = await oracle.getOperatorFee(
            gasUsed,
            { blockTag: block.number }
        );

        const executionFee = gasUsed * gasPrice;

        const row = {
            scenario: run.scenario,
            operation: name,
            localTransactionHash: measurement.hash,
            hardhatGasUsed: gasUsed.toString(),
            sampleUnsignedBytes:
                ethers.getBytes(sample.unsignedSerialized).length,
            executionEstimateWei: executionFee.toString(),
            l1EstimateWei: l1Fee.toString(),
            operatorEstimateWei: operatorFee.toString(),
            totalEstimateWei:
                (executionFee + l1Fee + operatorFee).toString()
        };

        rows.push(row);
        save();

        console.log(
            `scenario=${run.scenario}`,
            `operation=${name}`,
            `estimated=${ethers.formatEther(
                BigInt(row.totalEstimateWei)
            )} ETH`
        );
    }
}

local.destroy();
base.destroy();

console.log("\nBASE ESTIMATES SAVED:", output);
console.log("Measurements:", rows.length);
