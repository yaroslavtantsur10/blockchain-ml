import "dotenv/config";
import { ethers } from "ethers";

const provider = new ethers.JsonRpcProvider(
    process.env.SEPOLIA_RPC_URL
);

const chain = await provider.getNetwork();

if (chain.chainId !== 11155111n) {
    throw new Error("Expected Sepolia");
}

const accounts = [
    ["Administrator", "SEPOLIA_PRIVATE_KEY"],
    ["Author", "DEMO_AUTHOR_PRIVATE_KEY"],
    ["Buyer", "DEMO_BUYER_PRIVATE_KEY"]
];

for (const [label, variable] of accounts) {
    const wallet = new ethers.Wallet(
        process.env[variable], provider
    );

    const balance = await provider.getBalance(
        wallet.address
    );

    console.log(label);
    console.log("Address:", wallet.address);
    console.log(
        "Balance:",
        ethers.formatEther(balance),
        "ETH"
    );
    console.log("");
}

console.log("DEMO BALANCE CHECK COMPLETED");