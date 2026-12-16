import "dotenv/config";
import { network } from "hardhat";
import {
    readFileSync,
    writeFileSync,
    mkdirSync,
    existsSync
} from "node:fs";
import { createHash } from "node:crypto";
import assert from "node:assert/strict";
import {
    analyzeImage,
    MODEL_VERSION
} from "../oracle/stub.js";

const { ethers } = await network.connect();

const provider = ethers.provider;
const chain = await provider.getNetwork();

assert.equal(chain.chainId, 11155111n);

const admin = new ethers.Wallet(
    process.env.SEPOLIA_PRIVATE_KEY, provider
);

const author = new ethers.Wallet(
    process.env.DEMO_AUTHOR_PRIVATE_KEY, provider
);

const buyer = new ethers.Wallet(
    process.env.DEMO_BUYER_PRIVATE_KEY, provider
);

assert.equal(
    new Set([
        admin.address,
        author.address,
        buyer.address
    ]).size,
    3
);

const deployment = JSON.parse(
    readFileSync(
        "reports/lr2/deployment/sepolia.json",
        "utf8"
    )
);

assert.equal(deployment.completed, true);

const registry = await ethers.getContractAt(
    "MLRegistry",
    deployment.contracts.MLRegistry.address,
    admin
);

const nft = await ethers.getContractAt(
    "ImageNFT",
    deployment.contracts.ImageNFT.address,
    author
);

const market = await ethers.getContractAt(
    "Marketplace",
    deployment.contracts.Marketplace.address,
    admin
);

const marketAddress = await market.getAddress();

const folder = "reports/lr2/demo";
const output = folder + "/sepolia-demo.json";

mkdirSync(folder, { recursive: true });

if (existsSync(output)) {
    throw new Error(
        "Demo report exists. Check previous transactions."
    );
}

const imagePath =
    "data/raw/seg_pred/seg_pred/10004.jpg";

const image = readFileSync(imagePath);

const sha256 = content =>
    "0x" + createHash("sha256")
        .update(content).digest("hex");

const imageHash = sha256(image);

const modelHash = sha256(
    readFileSync("oracle/stub.js")
);

const prediction = analyzeImage(imageHash);

const price = ethers.parseEther("0.001");

assert.equal(await market.feeBps(), 500n);
assert.equal(await market.platformWallet(), admin.address);
assert.equal(await registry.oracle(), admin.address);
assert.equal(await nft.usedImageHashes(imageHash), false);

assert.equal(await market.balances(author.address), 0n);
assert.equal(await market.balances(admin.address), 0n);

assert.equal(
    await registry.registeredModelHashes(modelHash),
    false
);

const report = {
    network: "sepolia",
    chainId: 11155111,
    startedAt: new Date().toISOString(),
    participants: {
        administrator: admin.address,
        oracle: admin.address,
        platform: admin.address,
        author: author.address,
        buyer: buyer.address
    },
    contracts: {
        registry: await registry.getAddress(),
        nft: await nft.getAddress(),
        marketplace: marketAddress
    },
    image: {
        filename: "10004.jpg",
        sizeBytes: image.length,
        sha256: imageHash
    },
    model: {
        version: MODEL_VERSION,
        sha256: modelHash,
        isStub: true
    },
    prediction: {
        category: prediction.category,
        tags: prediction.tags,
        tagsMask: prediction.tagsMask.toString(),
        quality: prediction.quality,
        confidence: prediction.confidence
    },
    priceEth: ethers.formatEther(price),
    transactions: [],
    completed: false
};

function save() {
    writeFileSync(
        output,
        JSON.stringify(report, null, 2)
    );
}

async function execute(name, send) {
    console.log("\nSTEP:", name);

    const tx = await send();

    const entry = {
        operation: name,
        transactionHash: tx.hash,
        explorer:
            "https://sepolia.etherscan.io/tx/" +
            tx.hash,
        status: "pending"
    };

    report.transactions.push(entry);
    save();

    console.log("Transaction:", tx.hash);

    const receipt = await tx.wait(2);

    assert.equal(receipt.status, 1);

    entry.status = "confirmed";
    entry.blockNumber = receipt.blockNumber;
    entry.gasUsed = receipt.gasUsed.toString();

    entry.gasCostEth = ethers.formatEther(
        receipt.gasUsed * receipt.gasPrice
    );

    save();

    console.log("Gas used:", entry.gasUsed);
    console.log("Status: CONFIRMED");

    return receipt;
}

console.log("PhotoChain Sepolia demonstration");
console.log("Image:", imagePath);
console.log("SHA-256:", imageHash);
console.log("Model:", MODEL_VERSION);
console.log("Category:", prediction.category);
console.log("Tags:", prediction.tags.join(", "));
console.log("Quality:", prediction.quality);
console.log("Confidence:", prediction.confidence / 100, "%");

save();

// 1. Register model.

const modelId = await registry.nextModelId();

await execute("registerModel", () =>
    registry.registerModel(modelHash, MODEL_VERSION)
);

report.model.id = modelId.toString();
save();

const model = await registry.models(modelId);

assert.equal(model.modelHash, modelHash);
assert.equal(model.version, MODEL_VERSION);

// 2. Request analysis.

const requestId = await registry.nextRequestId();

await execute("requestAnalysis", () =>
    registry.connect(author).requestAnalysis(imageHash)
);

report.requestId = requestId.toString();
save();

// 3. Record oracle decision.

const decisionId = await registry.nextDecisionId();

await execute("submitDecision", () =>
    registry.submitDecision(
        requestId,
        imageHash,
        modelId,
        prediction.tagsMask,
        prediction.quality,
        prediction.confidence
    )
);

report.decisionId = decisionId.toString();
save();

const decision = await registry.getDecision(decisionId);

assert.equal(decision.author, author.address);
assert.equal(decision.imageHash, imageHash);
assert.equal(decision.modelId, modelId);
assert.equal(decision.tagsMask, prediction.tagsMask);
assert.equal(decision.quality, BigInt(prediction.quality));
assert.equal(
    decision.confidence,
    BigInt(prediction.confidence)
);

console.log("Oracle decision: VERIFIED");

// 4. Mint NFT.

const tokenId = await nft.nextTokenId();

await execute("mint", () =>
    nft.mint(
        imageHash,
        decisionId,
        "urn:sha256:" + imageHash.slice(2)
    )
);

report.tokenId = tokenId.toString();
save();

assert.equal(await nft.ownerOf(tokenId), author.address);
assert.equal(await nft.getImageHash(tokenId), imageHash);

console.log("Token ID:", tokenId.toString());
console.log("NFT owner:", await nft.ownerOf(tokenId));

// 5. Approve marketplace.

await execute("approve", () =>
    nft.approve(marketAddress, tokenId)
);

// 6. Create listing.

const listingId = await market.nextListingId();

const block = await provider.getBlock("latest");

const expiresAt = block.timestamp + 86400;

await execute("createListing", () =>
    market.connect(author).createListing(
        tokenId,
        price,
        expiresAt
    )
);

report.listingId = listingId.toString();
report.expiresAt = expiresAt;
save();

const listing = await market.listings(listingId);

assert.equal(listing.tokenId, tokenId);
assert.equal(listing.seller, author.address);
assert.equal(listing.price, price);
assert.equal(listing.state, 1n);

assert.equal(
    await nft.ownerOf(tokenId),
    marketAddress
);

console.log("Listing ID:", listingId.toString());
console.log("Price:", ethers.formatEther(price), "ETH");
console.log("NFT escrow: VERIFIED");

// 7. Find listing by tag.

const searchTag = "water";
const waterBit = 1n << 6n;

assert.ok((decision.tagsMask & waterBit) !== 0n);

report.tagSearch = {
    tag: searchTag,
    listingId: listingId.toString(),
    matched: true
};

save();

console.log("Tag search:", searchTag, "MATCHED");

// 8. Buy NFT.

await execute("buy", () =>
    market.connect(buyer).buy(
        listingId,
        { value: price }
    )
);

assert.equal(await nft.ownerOf(tokenId), buyer.address);

const soldListing = await market.listings(listingId);

assert.equal(soldListing.state, 2n);

assert.equal(
    await market.activeListingByToken(tokenId),
    0n
);

// 9. Verify revenue distribution.

const expectedPlatform = price * 500n / 10000n;
const expectedAuthor = price - expectedPlatform;

const authorCredit = await market.balances(
    author.address
);

const platformCredit = await market.balances(
    admin.address
);

assert.equal(authorCredit, expectedAuthor);
assert.equal(platformCredit, expectedPlatform);

report.distribution = {
    authorEth: ethers.formatEther(authorCredit),
    platformEth: ethers.formatEther(platformCredit),
    verified: true
};

save();

console.log(
    "Author credit:",
    ethers.formatEther(authorCredit),
    "ETH"
);

console.log(
    "Platform credit:",
    ethers.formatEther(platformCredit),
    "ETH"
);

// 10. Withdraw funds.

const authorBefore = await provider.getBalance(
    author.address
);

const authorReceipt = await execute(
    "withdrawAuthor",
    () => market.connect(author).withdraw()
);

const authorAfter = await provider.getBalance(
    author.address
);

assert.equal(
    authorAfter - authorBefore +
    authorReceipt.gasUsed * authorReceipt.gasPrice,
    expectedAuthor
);

const platformBefore = await provider.getBalance(
    admin.address
);

const platformReceipt = await execute(
    "withdrawPlatform",
    () => market.withdraw()
);

const platformAfter = await provider.getBalance(
    admin.address
);

assert.equal(
    platformAfter - platformBefore +
    platformReceipt.gasUsed * platformReceipt.gasPrice,
    expectedPlatform
);

assert.equal(await market.balances(author.address), 0n);
assert.equal(await market.balances(admin.address), 0n);

// 11. Negative scenario without sending a transaction.

let repeatPurchaseRejected = false;

try {
    await market.connect(buyer).buy.staticCall(
        listingId,
        { value: price }
    );
} catch (error) {
    const data = error.data ?? error.info?.error?.data;

    if (typeof data === "string") {
        const decoded = market.interface.parseError(data);

        repeatPurchaseRejected =
            decoded?.name === "ListingNotActive";
    }
}

assert.equal(repeatPurchaseRejected, true);

report.negativeScenario = {
    operation: "repeatPurchase",
    expectedError: "ListingNotActive",
    rejected: true,
    method: "eth_call"
};

report.finalOwner = await nft.ownerOf(tokenId);

report.onChainImageHash = await nft.getImageHash(
    tokenId
);

assert.equal(report.onChainImageHash, imageHash);

report.completed = true;
report.completedAt = new Date().toISOString();

save();

console.log("\nFINAL RESULTS");
console.log("Token ID:", tokenId.toString());
console.log("Listing ID:", listingId.toString());
console.log("Final owner:", report.finalOwner);
console.log("On-chain SHA-256:", report.onChainImageHash);
console.log("Revenue distribution: VERIFIED");
console.log("Withdrawals: VERIFIED");
console.log("Repeat purchase: REJECTED");
console.log("Confirmed transactions:", report.transactions.length);
console.log("Report:", output);
console.log("\nALL SEPOLIA DEMO CHECKS PASSED");