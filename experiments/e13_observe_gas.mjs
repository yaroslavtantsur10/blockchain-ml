import { ethers } from "ethers";
import fs from "node:fs";

const networks = [
    {
        name: "ethereum",
        url: "https://ethereum-rpc.publicnode.com",
        chainId: 1n
    },
    {
        name: "base",
        url: "https://mainnet.base.org",
        chainId: 8453n
    }
];

const out = "reports/lr4/cost/e13_gas_observations.json";

if (fs.existsSync(out)) {
    throw new Error(
        "Observations already exist; do not overwrite"
    );
}

const providers = networks.map(item => ({
    ...item,
    provider: new ethers.JsonRpcProvider(item.url)
}));

const rows = [];

function save() {
    fs.mkdirSync("reports/lr4/cost", { recursive: true });

    fs.writeFileSync(
        out,
        JSON.stringify(rows, null, 2)
    );
}

for (const item of providers) {
    const chain = await item.provider.getNetwork();

    if (chain.chainId !== item.chainId) {
        throw new Error(`Unexpected chain for ${item.name}`);
    }
}

for (let run = 1; run <= 5; run++) {
    for (const item of providers) {
        try {
            const block = await item.provider.getBlock("latest");

            const gasPriceWei = await item.provider.send(
                "eth_gasPrice", []
            );

            const row = {
                run,
                network: item.name,
                chainId: Number(item.chainId),
                observedAtUtc: new Date().toISOString(),
                blockNumber: block.number,
                blockTimestamp: block.timestamp,
                gasPriceWei: BigInt(gasPriceWei).toString(),
                gasPriceGwei: ethers.formatUnits(
                    BigInt(gasPriceWei), "gwei"
                ),
                source: item.url
            };

            rows.push(row);
            save();

            console.log(
                `${run}/5 ${item.name}`,
                `block=${row.blockNumber}`,
                `gas=${row.gasPriceGwei} Gwei`
            );
        } catch (error) {
            rows.push({
                run,
                network: item.name,
                observedAtUtc: new Date().toISOString(),
                error: error.code || error.name || "RPC_ERROR"
            });

            save();

            console.error(
                `${run}/5 ${item.name}: observation failed`
            );
        }
    }

    if (run < 5) {
        await new Promise(resolve => setTimeout(resolve, 30000));
    }
}

for (const item of providers) {
    item.provider.destroy();
}

console.log("OBSERVATIONS SAVED:", out);
