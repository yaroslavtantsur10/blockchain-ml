import "dotenv/config";
import { ethers } from "ethers";
import { appendFileSync } from "node:fs";

const accounts = [
    ["DEMO_AUTHOR_PRIVATE_KEY", "Author"],
    ["DEMO_BUYER_PRIVATE_KEY", "Buyer"]
];

for (const [variable, label] of accounts) {
    let wallet;

    if (process.env[variable]?.trim()) {
        wallet = new ethers.Wallet(
            process.env[variable].trim()
        );

        console.log(label + ": existing wallet");
    } else {
        wallet = ethers.Wallet.createRandom();

        appendFileSync(
            ".env",
            "\n" + variable + "=" +
            wallet.privateKey + "\n",
            "utf8"
        );

        console.log(label + ": wallet created");
    }

    console.log("Address:", wallet.address);
}

console.log("DEMO ACCOUNTS READY");