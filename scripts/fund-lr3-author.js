import "dotenv/config";
import { ethers } from "ethers";
import { mkdirSync, writeFileSync } from "node:fs";

const provider = new ethers.JsonRpcProvider(
    process.env.SEPOLIA_RPC_URL
);

const chain = await provider.getNetwork();

if (chain.chainId !== 11155111n) {
    throw new Error("Expected Sepolia");
}

const admin = new ethers.Wallet(
    process.env.SEPOLIA_PRIVATE_KEY,
    provider
);

const accounts = [
    {
        name: "Author",
        wallet: new ethers.Wallet(
            process.env.DEMO_AUTHOR_PRIVATE_KEY,
            provider
        ),
        target: ethers.parseEther("0.004")
    },
    {
        name: "Buyer",
        wallet: new ethers.Wallet(
            process.env.DEMO_BUYER_PRIVATE_KEY,
            provider
        ),
        target: ethers.parseEther("0.003")
    }
];

const addresses = [
    admin.address,
    ...accounts.map(a => a.wallet.address)
];

if (new Set(addresses.map(a => a.toLowerCase())).size !== 3) {
    throw new Error("Accounts must be different");
}

const report = {
    network: "sepolia",
    chainId: 11155111,
    administrator: admin.address,
    transfers: []
};

const folder = "reports/lr3/demo";

mkdirSync(folder, { recursive: true });

function saveReport() {
    writeFileSync(
        folder + "/funding.json",
        JSON.stringify(report, null, 2)
    );
}

for (const account of accounts.filter(a => a.name === "Author")) {
    const before = await provider.getBalance(
        account.wallet.address
    );

    console.log("\nAccount:", account.name);
    console.log("Address:", account.wallet.address);
    console.log("Before:", ethers.formatEther(before));

    if (before >= account.target) {
        console.log("Funding not required");
        continue;
    }

    const amount = account.target - before;

    const fees = await provider.getFeeData();

    const feePerGas =
        fees.maxFeePerGas ?? fees.gasPrice;

    if (feePerGas === null) {
        throw new Error("Fee estimate unavailable");
    }

    const gasLimit = await provider.estimateGas({
        from: admin.address,
        to: account.wallet.address,
        value: amount
    });

    const adminBalance = await provider.getBalance(
        admin.address
    );

    if (adminBalance < amount + gasLimit * feePerGas) {
        throw new Error("Insufficient administrator balance");
    }

    const tx = await admin.sendTransaction({
        to: account.wallet.address,
        value: amount
    });

    const entry = {
        account: account.name,
        address: account.wallet.address,
        amountEth: ethers.formatEther(amount),
        transactionHash: tx.hash,
        explorer:
            "https://sepolia.etherscan.io/tx/" + tx.hash,
        status: "pending"
    };

    report.transfers.push(entry);
    saveReport();

    console.log("Transaction:", tx.hash);

    const receipt = await tx.wait(2);

    if (receipt.status !== 1) {
        throw new Error("Funding failed");
    }

    const after = await provider.getBalance(
        account.wallet.address
    );

    entry.status = "confirmed";
    entry.gasUsed = receipt.gasUsed.toString();
    entry.balanceAfter = ethers.formatEther(after);

    saveReport();

    console.log("Transferred:", ethers.formatEther(amount));
    console.log("After:", ethers.formatEther(after), "ETH");
}

report.completed = true;

report.adminBalanceAfter = ethers.formatEther(
    await provider.getBalance(admin.address)
);

saveReport();

console.log("\nAdministrator balance:", report.adminBalanceAfter);
console.log("DEMO FUNDING COMPLETED");
