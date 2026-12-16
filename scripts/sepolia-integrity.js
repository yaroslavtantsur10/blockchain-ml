import "dotenv/config";
import { ethers } from "ethers";
import { readFileSync } from "node:fs";
import { spawnSync } from "node:child_process";
import assert from "node:assert/strict";

const provider = new ethers.JsonRpcProvider(
    process.env.SEPOLIA_RPC_URL
);

const chain = await provider.getNetwork();

assert.equal(chain.chainId, 11155111n);

const demo = JSON.parse(
    readFileSync(
        "reports/lr2/demo/sepolia-demo.json",
        "utf8"
    )
);

assert.equal(demo.completed, true);

const contractAddress = demo.contracts.nft;
const tokenId = BigInt(demo.tokenId);

assert.notEqual(
    await provider.getCode(contractAddress),
    "0x"
);

const nft = new ethers.Contract(
    contractAddress,
    [
        "function getImageHash(uint256 tokenId) view returns (bytes32)",
        "function ownerOf(uint256 tokenId) view returns (address)"
    ],
    provider
);

const onChainHash = await nft.getImageHash(tokenId);
const owner = await nft.ownerOf(tokenId);

assert.equal(onChainHash, demo.image.sha256);
assert.equal(owner, demo.participants.buyer);

console.log("Network: Sepolia");
console.log("Chain ID:", chain.chainId.toString());
console.log("Contract:", contractAddress);
console.log("Token ID:", tokenId.toString());
console.log("Current owner:", owner);
console.log("Live on-chain SHA-256:", onChainHash);
console.log("BLOCKCHAIN REFERENCE VERIFIED\n");

const result = spawnSync(
    ".venv/Scripts/python.exe",
    [
        "storage/sepolia_integrity.py",
        onChainHash,
        tokenId.toString(),
        contractAddress
    ],
    {
        stdio: "inherit"
    }
);

if (result.error) {
    throw result.error;
}

assert.equal(result.status, 0);

console.log("\nBLOCKCHAIN + SQLITE INTEGRATION PASSED");