import "dotenv/config";
import { ethers } from "ethers";
import fs from "node:fs";
import path from "node:path";
import crypto from "node:crypto";

const registryAddress =
  "0x31Aad3417e26CfD8ebD5E81149d7c7B4eE6cC822";

const manifestPath =
  "reports/lr3/models/model_manifest.json";

const output =
  "reports/lr3/models/sepolia_registration.json";

const abi = [
  "function DEFAULT_ADMIN_ROLE() view returns (bytes32)",
  "function hasRole(bytes32,address) view returns (bool)",
  "function paused() view returns (bool)",
  "function nextModelId() view returns (uint256)",
  "function models(uint256) view returns (bytes32 modelHash,string version)",
  "function registeredModelHashes(bytes32) view returns (bool)",
  "function registerModel(bytes32,string)",
  "event ModelRegistered(uint256 indexed modelId,bytes32 indexed modelHash,string version)"
];

function sha256(data) {
  return crypto.createHash("sha256")
    .update(data).digest("hex");
}

async function main() {
  const manifestBytes = fs.readFileSync(manifestPath);
  const manifest = JSON.parse(
    manifestBytes.toString("utf8").replace(/^\uFEFF/, "")
  );

  const modelHash = "0x" + sha256(manifestBytes);
  const version = manifest.version;

  if (manifest.is_stub !== false) {
    throw new Error("Stub model is not allowed");
  }

  for (const [file, expected] of
    Object.entries(manifest.dependencies)) {
    if (sha256(fs.readFileSync(file)) !== expected) {
      throw new Error("Dependency hash mismatch: " + file);
    }
  }

  for (const [task, item] of
    Object.entries(manifest.models)) {
    if (sha256(fs.readFileSync(item.file)) !== item.sha256) {
      throw new Error("Model hash mismatch: " + task);
    }
  }

  if (!process.env.SEPOLIA_RPC_URL ||
      !process.env.SEPOLIA_PRIVATE_KEY) {
    throw new Error("Missing environment variables");
  }

  const provider = new ethers.JsonRpcProvider(
    process.env.SEPOLIA_RPC_URL
  );

  const network = await provider.getNetwork();

  if (network.chainId !== 11155111n) {
    throw new Error("Wrong network");
  }

  const wallet = new ethers.Wallet(
    process.env.SEPOLIA_PRIVATE_KEY,
    provider
  );

  const registry = new ethers.Contract(
    registryAddress, abi, wallet
  );

  if (await provider.getCode(registryAddress) === "0x") {
    throw new Error("Registry not deployed");
  }

  const adminRole = await registry.DEFAULT_ADMIN_ROLE();

  if (!await registry.hasRole(adminRole, wallet.address)) {
    throw new Error("Missing admin role");
  }

  if (await registry.paused()) {
    throw new Error("Registry paused");
  }

  console.log("NETWORK: Sepolia");
  console.log("REGISTRY:", registryAddress);
  console.log("ADMIN:", wallet.address);
  console.log("MODEL VERSION:", version);
  console.log("MODEL HASH:", modelHash);
  console.log("ALL FILE HASHES VERIFIED");

  let modelId;
  let receipt;

  if (await registry.registeredModelHashes(modelHash)) {
    const next = await registry.nextModelId();

    for (let id = 1n; id < next; id++) {
      const model = await registry.models(id);

      if (model.modelHash === modelHash) {
        modelId = id;
        break;
      }
    }

    console.log("MODEL ALREADY REGISTERED");
  } else {
    const gas = await registry.registerModel.estimateGas(
      modelHash, version
    );

    const fees = await provider.getFeeData();
    const fee = fees.maxFeePerGas ?? fees.gasPrice;

    if (fee === null) {
      throw new Error("Fee estimate unavailable");
    }

    const balance = await provider.getBalance(wallet.address);
    const estimatedCost = gas * fee;

    console.log("ESTIMATED GAS:", gas.toString());
    console.log("ESTIMATED COST ETH:",
      ethers.formatEther(estimatedCost));
    console.log("BALANCE ETH:", ethers.formatEther(balance));

    if (balance < estimatedCost * 2n) {
      throw new Error("Insufficient balance");
    }

    if (process.env.REGISTER_MODEL !== "YES") {
      console.log("PREFLIGHT PASSED - NO TRANSACTION SENT");
      return;
    }

    const tx = await registry.registerModel(
      modelHash, version
    );

    console.log("TRANSACTION:", tx.hash);

    receipt = await tx.wait(2);

    for (const log of receipt.logs) {
      try {
        const event = registry.interface.parseLog(log);

        if (event?.name === "ModelRegistered") {
          modelId = event.args.modelId;
        }
      } catch {}
    }
  }

  if (modelId === undefined) {
    throw new Error("Model ID not found");
  }

  const stored = await registry.models(modelId);

  if (stored.modelHash !== modelHash ||
      stored.version !== version) {
    throw new Error("On-chain model verification failed");
  }

  const result = {
    network: "sepolia",
    chainId: 11155111,
    registry: registryAddress,
    admin: wallet.address,
    modelId: modelId.toString(),
    modelHash,
    version,
    isStub: false,
    transactionHash: receipt?.hash ?? null,
    blockNumber: receipt?.blockNumber ?? null,
    gasUsed: receipt?.gasUsed.toString() ?? null,
    verified: true
  };

  if (receipt || !fs.existsSync(output)) {
    fs.mkdirSync(path.dirname(output), { recursive: true });

    fs.writeFileSync(
      output,
      JSON.stringify(result, null, 2),
      "utf8"
    );
  }

  console.log(JSON.stringify(result, null, 2));
  console.log("REAL MODEL REGISTRATION VERIFIED");
}

main().catch(error => {
  console.error(error.message);
  process.exitCode = 1;
});
