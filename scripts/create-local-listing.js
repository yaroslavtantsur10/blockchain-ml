import { network } from "hardhat";
import fs from "node:fs";

const { ethers } = await network.connect();

const chain = await ethers.provider.getNetwork();

if (chain.chainId !== 31337n) {
    throw new Error("Local network required");
}

const deployment = JSON.parse(
    fs.readFileSync(
        "reports/lr3/oracle/local_deployment.json",
        "utf8"
    )
);

const [, author] = await ethers.getSigners();

const registry = await ethers.getContractAt(
    "MLRegistry",
    deployment.contracts.MLRegistry
);

const nft = await ethers.getContractAt(
    "ImageNFT",
    deployment.contracts.ImageNFT,
    author
);

const market = await ethers.getContractAt(
    "Marketplace",
    deployment.contracts.Marketplace,
    author
);

const decisionId = 1n;

const decision = await registry.getDecision(
    decisionId
);

const imageHash = decision.imageHash;

if (
    decision.author.toLowerCase() !==
    author.address.toLowerCase()
) {
    throw new Error("Author mismatch");
}

if (await nft.usedImageHashes(imageHash)) {
    throw new Error("Image already minted");
}

const transactions = {};

async function confirm(name, tx) {

    const receipt = await tx.wait();

    if (receipt.status !== 1) {
        throw new Error(name + " failed");
    }

    transactions[name] = {
        transactionHash: tx.hash,
        blockNumber: receipt.blockNumber,
        gasUsed: receipt.gasUsed.toString()
    };

    console.log(name + " TX:", tx.hash);
    console.log(name + " GAS:", receipt.gasUsed.toString());
}

const tokenId = await nft.nextTokenId();

await confirm(
    "mint",
    await nft.mint(
        imageHash,
        decisionId,
        "http://127.0.0.1:8000/api/images/" + imageHash
    )
);

await confirm(
    "approve",
    await nft.approve(
        await market.getAddress(),
        tokenId
    )
);

const block = await ethers.provider.getBlock("latest");

const expiresAt = block.timestamp + 7 * 24 * 3600;

const price = ethers.parseEther("0.001");

const listingId = await market.nextListingId();

await confirm(
    "createListing",
    await market.createListing(
        tokenId,
        price,
        expiresAt
    )
);

const listing = await market.listings(listingId);

if (listing.state !== 1n) {
    throw new Error("Listing is not active");
}

if (
    (await nft.ownerOf(tokenId)).toLowerCase() !==
    (await market.getAddress()).toLowerCase()
) {
    throw new Error("Escrow verification failed");
}

const report = {
    chainId: 31337,
    imageHash,
    decisionId: Number(decisionId),
    tokenId: Number(tokenId),
    listingId: Number(listingId),
    seller: author.address,
    priceWei: price.toString(),
    priceEth: "0.001",
    expiresAt,
    transactions,
    escrowVerified: true,
    completed: true
};

fs.mkdirSync(
    "reports/lr3/api",
    { recursive: true }
);

fs.writeFileSync(
    "reports/lr3/api/local_listing.json",
    JSON.stringify(report, null, 2)
);

console.log("TOKEN ID:", report.tokenId);
console.log("LISTING ID:", report.listingId);
console.log("PRICE ETH:", report.priceEth);
console.log("ESCROW VERIFIED");
console.log("LOCAL TEST LISTING CREATED");
