import { network } from "hardhat";
import { readFileSync, writeFileSync, mkdirSync } from "node:fs";
import { createHash } from "node:crypto";
import { analyzeImage, MODEL_VERSION } from "../oracle/stub.js";

const { ethers } = await network.connect();

const [admin, oracle, author] = await ethers.getSigners();

const sha256 = (bytes) =>
    "0x" + createHash("sha256").update(bytes).digest("hex");

const image = readFileSync(
    "data/raw/seg_pred/seg_pred/10004.jpg"
);

const imageHash = sha256(image);

const modelHash = sha256(
    readFileSync("oracle/stub.js")
);

const registry = await ethers.deployContract("MLRegistry", [
    admin.address,
    oracle.address
]);

await registry.waitForDeployment();

const nft = await ethers.deployContract("ImageNFT", [
    admin.address,
    await registry.getAddress()
]);

await nft.waitForDeployment();

console.log("PhotoChain ML oracle demonstration");
console.log("Registry:", await registry.getAddress());
console.log("ImageNFT:", await nft.getAddress());
console.log("Oracle:", oracle.address);
console.log("Image SHA-256:", imageHash);
console.log("Stub SHA-256:", modelHash);

const modelId = await registry.nextModelId();

const modelTx = await registry.registerModel(
    modelHash, MODEL_VERSION
);

await modelTx.wait();

const requestId = await registry.nextRequestId();

const requestTx = await registry
    .connect(author)
    .requestAnalysis(imageHash);

await requestTx.wait();

console.log("\nAnalysis request:", requestId.toString());

const result = analyzeImage(imageHash);

console.log("Category:", result.category);
console.log("Tags:", result.tags.join(", "));
console.log("Tags mask:", result.tagsMask.toString());
console.log("Quality:", result.quality);
console.log("Confidence:", result.confidence / 100, "%");
console.log("Model version:", result.modelVersion);
console.log("Stub:", result.isStub);

const decisionId = await registry.nextDecisionId();

const decisionTx = await registry
    .connect(oracle)
    .submitDecision(
        requestId,
        result.imageHash,
        modelId,
        result.tagsMask,
        result.quality,
        result.confidence
    );

await decisionTx.wait();

const decision = await registry.getDecision(decisionId);

if (
    decision.imageHash !== imageHash ||
    decision.author !== author.address ||
    decision.modelId !== modelId ||
    decision.tagsMask !== result.tagsMask ||
    decision.quality !== BigInt(result.quality) ||
    decision.confidence !== BigInt(result.confidence)
) {
    throw new Error("On-chain decision mismatch");
}

console.log("\nOracle decision recorded");
console.log("Decision ID:", decisionId.toString());
console.log("Transaction:", decisionTx.hash);

const tokenId = await nft.nextTokenId();

const mintTx = await nft.connect(author).mint(
    imageHash,
    decisionId,
    "urn:sha256:" + imageHash.slice(2)
);

await mintTx.wait();

const onChainHash = await nft.getImageHash(tokenId);

if (onChainHash !== imageHash) {
    throw new Error("NFT image hash mismatch");
}

console.log("\nNFT minted");
console.log("Token ID:", tokenId.toString());
console.log("NFT image hash:", onChainHash);
console.log("Transaction:", mintTx.hash);

const report = {
    network: "local-hardhat",
    isStub: true,
    imageHash,
    modelHash,
    modelVersion: MODEL_VERSION,
    modelId: modelId.toString(),
    requestId: requestId.toString(),
    decisionId: decisionId.toString(),
    tokenId: tokenId.toString(),
    category: result.category,
    tags: result.tags,
    tagsMask: result.tagsMask.toString(),
    quality: result.quality,
    confidence: result.confidence,
    onChainHash,
    transactions: {
        model: modelTx.hash,
        request: requestTx.hash,
        decision: decisionTx.hash,
        mint: mintTx.hash
    },
    allChecksPassed: true
};

mkdirSync("reports/lr2/oracle", { recursive: true });

writeFileSync(
    "reports/lr2/oracle/oracle_results.json",
    JSON.stringify(report, null, 2)
);

console.log("\nALL ORACLE CHECKS PASSED");