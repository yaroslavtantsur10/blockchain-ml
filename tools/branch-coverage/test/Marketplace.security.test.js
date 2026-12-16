const { expect } = require("chai");
const { ethers, network } = require("hardhat");

const networkHelpers = {
    time: {
        latest: async () => {
            const block = await ethers.provider.getBlock("latest");
            return block.timestamp;
        },

        setNextBlockTimestamp: async (timestamp) => {
            await network.provider.send(
                "evm_setNextBlockTimestamp",
                [Number(timestamp)]
            );
        },

        increaseTo: async (timestamp) => {
            await network.provider.send(
                "evm_setNextBlockTimestamp",
                [Number(timestamp)]
            );

            await network.provider.send("evm_mine");
        }
    }
};

describe("Marketplace security", function () {
  let registry, nft, market, probe;
  let admin, oracle, author, buyer;

  const price = ethers.parseEther("0.01");
  const fee = price * 500n / 10000n;

  beforeEach(async function () {
    [admin, oracle, author, buyer] =
      await ethers.getSigners();

    probe = await ethers.deployContract("WithdrawalProbe");
    await probe.waitForDeployment();

    registry = await ethers.deployContract("MLRegistry", [
      admin.address, oracle.address
    ]);
    await registry.waitForDeployment();

    nft = await ethers.deployContract("ImageNFT", [
      admin.address, await registry.getAddress()
    ]);
    await nft.waitForDeployment();

    market = await ethers.deployContract("Marketplace", [
      admin.address,
      await nft.getAddress(),
      await probe.getAddress()
    ]);
    await market.waitForDeployment();

    const imageHash = ethers.id("security-image");

    await registry.registerModel(
      ethers.id("security-model"), "1.0.0"
    );

    await registry.connect(author).requestAnalysis(imageHash);

    await registry.connect(oracle).submitDecision(
      1, imageHash, 1, 194, 85, 9200
    );

    await nft.connect(author).mint(
      imageHash, 1, "https://example.com/security.json"
    );

    await nft.connect(author).approve(
      await market.getAddress(), 1
    );

    const expiresAt =
      (await networkHelpers.time.latest()) + 3600;

    await market.connect(author).createListing(
      1, price, expiresAt
    );

    await market.connect(buyer).buy(1, { value: price });
  });

  it("01: preserves balance when ETH transfer fails", async function () {
    const probeAddress = await probe.getAddress();

    await probe.configure(
      await market.getAddress(), true, false
    );

    await expect(
      probe.withdrawFunds()
    ).to.be.revertedWithCustomError(
      market, "TransferFailed"
    );

    expect(await market.balances(probeAddress))
      .to.equal(fee);

    expect(await ethers.provider.getBalance(
      await market.getAddress()
    )).to.equal(price);

    await probe.configure(
      await market.getAddress(), false, false
    );

    await probe.withdrawFunds();

    expect(await market.balances(probeAddress))
      .to.equal(0n);

    expect(await ethers.provider.getBalance(probeAddress))
      .to.equal(fee);
  });

  it("02: blocks reentrancy without losing funds", async function () {
    const probeAddress = await probe.getAddress();

    await probe.configure(
      await market.getAddress(), false, true
    );

    await probe.withdrawFunds();

    expect(await probe.reentryBlocked()).to.equal(true);

    expect(await market.balances(probeAddress))
      .to.equal(0n);

    expect(await ethers.provider.getBalance(probeAddress))
      .to.equal(fee);

    expect(await market.balances(author.address))
      .to.equal(price - fee);

    expect(await ethers.provider.getBalance(
      await market.getAddress()
    )).to.equal(price - fee);
  });
});