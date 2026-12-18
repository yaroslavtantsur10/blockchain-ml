import { network } from "hardhat";
import fs from "node:fs";
import crypto from "node:crypto";

const { ethers } = await network.connect();

const chain = await ethers.provider.getNetwork();

if (chain.chainId !== 31337n) {
    throw new Error("Local network required");
}

const [admin, author, buyer, oracle, platform] =
    await ethers.getSigners();

const registry = await ethers.deployContract(
    "MLRegistry",
    [admin.address, oracle.address],
    admin
);
await registry.waitForDeployment();

const nft = await ethers.deployContract(
    "ImageNFT",
    [admin.address, await registry.getAddress()],
    admin
);
await nft.waitForDeployment();

const market = await ethers.deployContract(
    "Marketplace",
    [
        admin.address,
        await nft.getAddress(),
        platform.address
    ],
    admin
);
await market.waitForDeployment();

const modelHash = "0x" + crypto
    .createHash("sha256")
    .update(fs.readFileSync(
        "reports/lr3/models/model_manifest.json"
    ))
    .digest("hex");

await (await registry.registerModel(
    modelHash, "1.0.0"
)).wait();

const items = [];

for (let i = 1; i <= 10; i++) {

    const imageHash = ethers.id(
        "LR4-E03-fixture-" + i
    );

    const requestId = await registry.nextRequestId();

    await (await registry.connect(author)
        .requestAnalysis(imageHash)).wait();

    const decisionId = await registry.nextDecisionId();

    const tagsMask = (1 << (i % 6)) | (1 << 9);

    await (await registry.connect(oracle)
        .submitDecision(
            requestId,
            imageHash,
            1,
            tagsMask,
            80 + i,
            9000
        )).wait();

    const tokenId = await nft.nextTokenId();

    await (await nft.connect(author).mint(
        imageHash,
        decisionId,
        "https://example.invalid/lr4/" + i
    )).wait();

    await (await nft.connect(author).approve(
        await market.getAddress(),
        tokenId
    )).wait();

    const block = await ethers.provider.getBlock("latest");

    const listingId = await market.nextListingId();

    await (await market.connect(author).createListing(
        tokenId,
        ethers.parseEther("0.001"),
        block.timestamp + 7 * 86400
    )).wait();

    const listing = await market.listings(listingId);

    if (listing.state !== 1n) {
        throw new Error("Listing not active");
    }

    if (
        (await nft.ownerOf(tokenId)).toLowerCase() !==
        (await market.getAddress()).toLowerCase()
    ) {
        throw new Error("Escrow verification failed");
    }

    items.push({
        listingId: Number(listingId),
        tokenId: Number(tokenId),
        decisionId: Number(decisionId),
        imageHash
    });

    console.log("ACTIVE LISTING:", String(listingId));
}

const report = {
    chainId: 31337,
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
    modelId: 1,
    modelHash,
    modelVersion: "1.0.0",
    syntheticFixtures: true,
    activeListings: items.length,
    items,
    completed: true
};

fs.writeFileSync(
    "reports/lr4/load/local_deployment.json",
    JSON.stringify(report, null, 2)
);

console.log("CHAIN ID:", report.chainId);
console.log("ACTIVE LISTINGS:", items.length);
console.log("E03 CATALOG READY");
