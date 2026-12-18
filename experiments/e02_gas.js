import { network } from "hardhat";
import fs from "node:fs";

const { ethers } = await network.connect();

const chain = await ethers.provider.getNetwork();

if (chain.chainId !== 31337n) {
    throw new Error("Local network required");
}

const [admin, author, buyer, oracle] =
    await ethers.getSigners();

const OUT = "reports/lr4/gas";

fs.mkdirSync(OUT, { recursive: true });

const rows = [];
const counts = [0, 10, 50, 100, 200];
const lengths = [32, 64, 128, 256, 512];

const modelHash = ethers.id("LR4-E02-test-model");

async function confirmed(promise) {
    const tx = await promise;
    const receipt = await tx.wait();

    if (receipt.status !== 1) {
        throw new Error("Transaction failed");
    }

    return receipt;
}

function save() {
    fs.writeFileSync(
        `${OUT}/e02_raw.json`,
        JSON.stringify(rows, null, 2)
    );
}

for (let run = 1; run <= 5; run++) {

    console.log(`\nSERIES ${run}/5`);

    const registry = await ethers.deployContract(
        "MLRegistry",
        [admin.address, oracle.address],
        admin
    );

    await registry.waitForDeployment();

    let count = 0;

    for (const target of counts) {

        while (count < target) {
            await confirmed(
                registry.connect(author).requestAnalysis(
                    ethers.id(`fill-${run}-${count}`)
                )
            );

            count++;
        }

        const actual = Number(
            await registry.nextRequestId()
        ) - 1;

        if (actual !== target) {
            throw new Error("Record count mismatch");
        }

        const receipt = await confirmed(
            registry.connect(author).requestAnalysis(
                ethers.id(`measure-${run}-${target}`)
            )
        );

        rows.push({
            series: run,
            experiment: "record_count",
            operation: "requestAnalysis",
            records: target,
            uriBytes: null,
            gasUsed: Number(receipt.gasUsed),
            transactionHash: receipt.hash,
            blockNumber: receipt.blockNumber
        });

        count++;
        save();

        console.log(
            `Records=${target} gas=${receipt.gasUsed}`
        );
    }

    await confirmed(
        registry.connect(admin).registerModel(
            modelHash, "e02-test"
        )
    );

    for (const length of lengths) {

        const nft = await ethers.deployContract(
            "ImageNFT",
            [admin.address, await registry.getAddress()],
            admin
        );

        await nft.waitForDeployment();

        const imageHash = ethers.id(
            `mint-${run}-${length}`
        );

        const requestId = await registry.nextRequestId();

        await confirmed(
            registry.connect(author).requestAnalysis(
                imageHash
            )
        );

        const decisionId = await registry.nextDecisionId();

        await confirmed(
            registry.connect(oracle).submitDecision(
                requestId,
                imageHash,
                1,
                1,
                80,
                9000
            )
        );

        const prefix = "https://example.test/";

        const uri = prefix + "a".repeat(
            length - prefix.length
        );

        if (Buffer.byteLength(uri, "utf8") !== length) {
            throw new Error("URI length mismatch");
        }

        const receipt = await confirmed(
            nft.connect(author).mint(
                imageHash,
                decisionId,
                uri
            )
        );

        if (await nft.tokenURI(1) !== uri) {
            throw new Error("URI verification failed");
        }

        rows.push({
            series: run,
            experiment: "uri_length",
            operation: "mint",
            records: 0,
            uriBytes: length,
            gasUsed: Number(receipt.gasUsed),
            transactionHash: receipt.hash,
            blockNumber: receipt.blockNumber
        });

        save();

        console.log(
            `URI=${length} bytes gas=${receipt.gasUsed}`
        );
    }
}

if (rows.length !== 50) {
    throw new Error("Unexpected measurement count");
}

console.log("\nMeasurements:", rows.length);
console.log("E02 MEASUREMENTS COMPLETED");
