import "dotenv/config";
import { ethers } from "ethers";

async function main() {
    const required = [
        "SEPOLIA_RPC_URL",
        "SEPOLIA_PRIVATE_KEY",
        "ETHERSCAN_API_KEY"
    ];

    for (const name of required) {
        const exists = Boolean(process.env[name]?.trim());

        console.log(
            name + ":",
            exists ? "CONFIGURED" : "MISSING"
        );

        if (!exists) {
            throw new Error("Missing configuration");
        }
    }

    const provider = new ethers.JsonRpcProvider(
        process.env.SEPOLIA_RPC_URL
    );

    const network = await provider.getNetwork();

    console.log("Chain ID:", network.chainId.toString());

    if (network.chainId !== 11155111n) {
        throw new Error("Expected Sepolia network");
    }

    const wallet = new ethers.Wallet(
        process.env.SEPOLIA_PRIVATE_KEY,
        provider
    );

    const balance = await provider.getBalance(
        wallet.address
    );

    const fees = await provider.getFeeData();

    console.log("Network: Sepolia");
    console.log("Wallet:", wallet.address);
    console.log("Balance:", ethers.formatEther(balance), "ETH");
    console.log("Block:", await provider.getBlockNumber());

    if (fees.gasPrice !== null) {
        console.log(
            "Gas price:",
            ethers.formatUnits(fees.gasPrice, "gwei"),
            "Gwei"
        );
    }

    const feePerGas = fees.maxFeePerGas ?? fees.gasPrice;

    if (feePerGas !== null) {
        const estimatedGas = 7000000n;
        const budget = estimatedGas * feePerGas;

        console.log(
            "Estimated budget:",
            ethers.formatEther(budget),
            "ETH"
        );

        console.log(
            "Balance check:",
            balance >= budget ? "SUFFICIENT" : "LOW"
        );
    }

    console.log("SEPOLIA CONNECTION CHECK PASSED");
}

main().catch(() => {
    console.error(
        "SEPOLIA CHECK FAILED. Check local configuration."
    );
    process.exitCode = 1;
});