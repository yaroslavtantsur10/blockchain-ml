import { network } from "hardhat";
import { mkdirSync, writeFileSync } from "node:fs";

const { ethers, networkHelpers } = await network.connect();

const [admin, oracle, author, buyer, platform, replacement] =
    await ethers.getSigners();

const phase = process.env.GAS_PHASE || "before";

if (!["before", "after"].includes(phase)) {
    throw new Error("Invalid measurement phase");
}

const results = [];

async function measure(contract, operation, transaction) {
    const tx = await transaction;
    const receipt = await tx.wait();

    if (receipt.status !== 1) {
        throw new Error("Transaction failed: " + operation);
    }

    const gas = Number(receipt.gasUsed);

    results.push({
        contract,
        operation,
        gasUsed: gas
    });

    console.log(
        contract.padEnd(14),
        operation.padEnd(30),
        gas
    );

    return receipt;
}

async function deploy(name, args) {
    const contract = await ethers.deployContract(name, args);

    await measure(
        name,
        "deploy",
        contract.deploymentTransaction()
    );

    await contract.waitForDeployment();

    return contract;
}

console.log("PhotoChain gas benchmark:", phase);
console.log("Solidity 0.8.28, optimizer 200 runs");
console.log("");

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

const marketAddress = await market.getAddress();

const modelHash = ethers.sha256(
    ethers.toUtf8Bytes("PhotoChain benchmark model")
);

await measure(
    "MLRegistry",
    "registerModel",
    registry.registerModel(modelHash, "stub-1.0.0")
);

const price = ethers.parseEther("0.01");

async function prepareImage(index) {
    const imageHash = ethers.sha256(
        ethers.toUtf8Bytes("benchmark-image-" + index)
    );

    const requestId = await registry.nextRequestId();

    await measure(
        "MLRegistry",
        "requestAnalysis_" + index,
        registry.connect(author).requestAnalysis(imageHash)
    );

    const decisionId = await registry.nextDecisionId();

    await measure(
        "MLRegistry",
        "submitDecision_" + index,
        registry.connect(oracle).submitDecision(
            requestId,
            imageHash,
            1,
            194,
            85,
            9200
        )
    );

    const tokenId = await nft.nextTokenId();

    await measure(
        "ImageNFT",
        "mint_" + index,
        nft.connect(author).mint(
            imageHash,
            decisionId,
            "urn:sha256:" + imageHash.slice(2)
        )
    );

    await measure(
        "ImageNFT",
        "approve_" + index,
        nft.connect(author).approve(
            marketAddress, tokenId
        )
    );

    return tokenId;
}

async function createListing(index, tokenId) {
    const listingId = await market.nextListingId();

    const expiresAt =
        (await networkHelpers.time.latest()) + 3600;

    await measure(
        "Marketplace",
        "createListing_" + index,
        market.connect(author).createListing(
            tokenId, price, expiresAt
        )
    );

    return { listingId, expiresAt };
}

// Scenario 1: successful sale.

const token1 = await prepareImage(1);
const sale = await createListing(1, token1);

await measure(
    "Marketplace",
    "buy",
    market.connect(buyer).buy(
        sale.listingId, { value: price }
    )
);

await measure(
    "Marketplace",
    "withdraw_seller",
    market.connect(author).withdraw()
);

await measure(
    "Marketplace",
    "withdraw_platform",
    market.connect(platform).withdraw()
);

// Scenario 2: cancellation.

const token2 = await prepareImage(2);
const cancellation = await createListing(2, token2);

await measure(
    "Marketplace",
    "cancelListing",
    market.connect(author).cancelListing(
        cancellation.listingId
    )
);

// Scenario 3: expiration.

const token3 = await prepareImage(3);
const expiration = await createListing(3, token3);

await networkHelpers.time.increaseTo(
    expiration.expiresAt
);

await measure(
    "Marketplace",
    "expireListing",
    market.connect(buyer).expireListing(
        expiration.listingId
    )
);

// Administrative operations.

await measure(
    "Marketplace",
    "setFee",
    market.setFee(750)
);

await measure(
    "MLRegistry",
    "setOracle",
    registry.setOracle(replacement.address)
);

for (const [name, contract] of [
    ["MLRegistry", registry],
    ["ImageNFT", nft],
    ["Marketplace", market]
]) {
    const role = await contract.PAUSER_ROLE();

    await measure(
        name,
        "grantRole",
        contract.grantRole(role, replacement.address)
    );

    await measure(
        name,
        "pause",
        contract.connect(replacement).pause()
    );

    await measure(
        name,
        "unpause",
        contract.connect(replacement).unpause()
    );

    await measure(
        name,
        "revokeRole",
        contract.revokeRole(role, replacement.address)
    );

    await measure(
        name,
        "grantRole_for_renounce",
        contract.grantRole(role, replacement.address)
    );

    await measure(
        name,
        "renounceRole",
        contract.connect(replacement).renounceRole(
            role, replacement.address
        )
    );
}

// Additional inherited ERC-721 operations.

await measure(
    "ImageNFT",
    "setApprovalForAll",
    nft.connect(author).setApprovalForAll(
        replacement.address, true
    )
);

await measure(
    "ImageNFT",
    "transferFrom",
    nft.connect(author).transferFrom(
        author.address, buyer.address, token2
    )
);

await measure(
    "ImageNFT",
    "safeTransferFrom_3args",
    nft.connect(buyer)[
        "safeTransferFrom(address,address,uint256)"
    ](
        buyer.address, author.address, token2
    )
);

await measure(
    "ImageNFT",
    "safeTransferFrom_4args",
    nft.connect(author)[
        "safeTransferFrom(address,address,uint256,bytes)"
    ](
        author.address, buyer.address, token2, "0x"
    )
);

const saleOperations = [
    "requestAnalysis_1",
    "submitDecision_1",
    "mint_1",
    "approve_1",
    "createListing_1",
    "buy",
    "withdraw_seller",
    "withdraw_platform"
];

const saleGas = results
    .filter(r => saleOperations.includes(r.operation))
    .reduce((sum, r) => sum + r.gasUsed, 0);

const deploymentGas = results
    .filter(r => r.operation === "deploy")
    .reduce((sum, r) => sum + r.gasUsed, 0);

const modelRegistrationGas = results.find(
    r => r.operation === "registerModel"
).gasUsed;

const report = {
    phase,
    compiler: "0.8.28",
    optimizerRuns: 200,
    network: "local-hardhat",
    measurements: results,
    summary: {
        transactions: results.length,
        deploymentGas,
        modelRegistrationGas,
        saleGas,
        initialSaleGas:
            deploymentGas +
            modelRegistrationGas +
            saleGas
    }
};

mkdirSync("reports/lr2/gas", { recursive: true });

writeFileSync(
    "reports/lr2/gas/" + phase + ".json",
    JSON.stringify(report, null, 2)
);

const csv = [
    "contract,operation,gasUsed",
    ...results.map(r =>
        [r.contract, r.operation, r.gasUsed].join(",")
    )
].join("\n");

writeFileSync(
    "reports/lr2/gas/" + phase + ".csv",
    csv
);

console.log("\nTransactions:", results.length);
console.log("Deployment gas:", deploymentGas);
console.log("Model registration gas:", modelRegistrationGas);
console.log("Sale scenario gas:", saleGas);
console.log("Initial sale gas:", report.summary.initialSaleGas);
console.log("\nGAS BENCHMARK COMPLETED");