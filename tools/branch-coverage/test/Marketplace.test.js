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

describe("Marketplace", function () {
  let registry, nft, market;
  let admin, oracle, author, buyer, platform, outsider;
  let marketAddress, expiresAt;

  const price = ethers.parseEther("0.01");
  const fee = price * 500n / 10000n;
  const imageHash = ethers.sha256(
    ethers.toUtf8Bytes("market-image")
  );
  const modelHash = ethers.sha256(
    ethers.toUtf8Bytes("market-model")
  );

  beforeEach(async function () {
    [admin, oracle, author, buyer, platform, outsider] =
      await ethers.getSigners();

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
      platform.address
    ]);
    await market.waitForDeployment();

    marketAddress = await market.getAddress();

    await registry.registerModel(modelHash, "1.0.0");

    await registry.connect(author).requestAnalysis(imageHash);

    await registry.connect(oracle).submitDecision(
      1, imageHash, 1, 194, 85, 9200
    );

    await nft.connect(author).mint(
      imageHash, 1, "https://example.com/metadata/1.json"
    );

    await nft.connect(author).approve(marketAddress, 1);

    expiresAt = (await networkHelpers.time.latest()) + 3600;
  });

  async function list() {
    return market.connect(author).createListing(
      1, price, expiresAt
    );
  }

  async function buy() {
    return market.connect(buyer).buy(1, { value: price });
  }

  it("01: initializes marketplace", async function () {
    expect(await market.feeBps()).to.equal(500n);
    expect(await market.platformWallet()).to.equal(platform.address);
    expect(await market.nft()).to.equal(await nft.getAddress());
    expect(await market.nextListingId()).to.equal(1n);
  });

  it("02: rejects zero administrator", async function () {
    await expect(
      ethers.deployContract("Marketplace", [
        ethers.ZeroAddress,
        await nft.getAddress(),
        platform.address
      ])
    ).to.be.revertedWithCustomError(market, "InvalidAddress");
  });

  it("03: rejects zero NFT address", async function () {
    await expect(
      ethers.deployContract("Marketplace", [
        admin.address,
        ethers.ZeroAddress,
        platform.address
      ])
    ).to.be.revertedWithCustomError(market, "InvalidAddress");
  });

  it("04: rejects zero platform address", async function () {
    await expect(
      ethers.deployContract("Marketplace", [
        admin.address,
        await nft.getAddress(),
        ethers.ZeroAddress
      ])
    ).to.be.revertedWithCustomError(market, "InvalidAddress");
  });

  it("05: rejects NFT address without code", async function () {
    await expect(
      ethers.deployContract("Marketplace", [
        admin.address,
        outsider.address,
        platform.address
      ])
    ).to.be.revertedWithCustomError(market, "InvalidAddress");
  });

  it("06: creates listing and escrows NFT", async function () {
    await expect(list())
      .to.emit(market, "ListingCreated")
      .withArgs(1, 1, author.address, price, expiresAt, 500);

    const listing = await market.listings(1);

    expect(listing.state).to.equal(1n);
    expect(listing.seller).to.equal(author.address);
    expect(listing.price).to.equal(price);
    expect(await nft.ownerOf(1)).to.equal(marketAddress);
    expect(await market.activeListingByToken(1)).to.equal(1n);
  });

  it("07: rejects zero price", async function () {
    await expect(
      market.connect(author).createListing(1, 0, expiresAt)
    ).to.be.revertedWithCustomError(market, "InvalidPrice");
  });

  it("08: rejects expired deadline", async function () {
    await expect(
      market.connect(author).createListing(1, price, 1)
    ).to.be.revertedWithCustomError(market, "InvalidExpiration");
  });

  it("09: rejects listing by non-owner", async function () {
    await expect(
      market.connect(buyer).createListing(1, price, expiresAt)
    ).to.be.revertedWithCustomError(market, "NotTokenOwner");
  });

  it("10: rejects duplicate active listing", async function () {
    await list();

    await expect(list()).to.be.revertedWithCustomError(
      market, "ListingAlreadyExists"
    );
  });

  it("11: rejects listing without NFT approval", async function () {
    await nft.connect(author).approve(ethers.ZeroAddress, 1);

    await expect(list()).to.be.revertedWithCustomError(
      nft, "ERC721InsufficientApproval"
    );

    expect(await market.nextListingId()).to.equal(1n);
    expect(await market.activeListingByToken(1)).to.equal(0n);
    expect(await nft.ownerOf(1)).to.equal(author.address);
  });

  it("12: completes sale and emits event", async function () {
    await list();

    await expect(buy())
      .to.emit(market, "ListingSold")
      .withArgs(1, 1, buyer.address, price, price - fee, fee);

    expect(await nft.ownerOf(1)).to.equal(buyer.address);
    expect((await market.listings(1)).state).to.equal(2n);
    expect(await market.activeListingByToken(1)).to.equal(0n);
  });

  it("13: distributes proceeds in 95/5 ratio", async function () {
    await list();
    await buy();

    expect(await market.balances(author.address))
      .to.equal(price - fee);

    expect(await market.balances(platform.address))
      .to.equal(fee);

    expect(await ethers.provider.getBalance(marketAddress))
      .to.equal(price);
  });

  it("14: rejects purchase of unknown listing", async function () {
    await expect(buy()).to.be.revertedWithCustomError(
      market, "ListingNotActive"
    );
  });

  it("15: rejects repeated purchase", async function () {
    await list();
    await buy();

    await expect(buy()).to.be.revertedWithCustomError(
      market, "ListingNotActive"
    );
  });

  it("16: rejects insufficient payment", async function () {
    await list();

    await expect(
      market.connect(buyer).buy(1, { value: price - 1n })
    ).to.be.revertedWithCustomError(market, "IncorrectPayment");
  });

  it("17: rejects excessive payment", async function () {
    await list();

    await expect(
      market.connect(buyer).buy(1, { value: price + 1n })
    ).to.be.revertedWithCustomError(market, "IncorrectPayment");
  });

  it("18: rejects self-purchase", async function () {
    await list();

    await expect(
      market.connect(author).buy(1, { value: price })
    ).to.be.revertedWithCustomError(market, "SelfPurchase");
  });

  it("19: rejects purchase at expiration boundary", async function () {
    await list();

    await networkHelpers.time.setNextBlockTimestamp(expiresAt);

    await expect(buy()).to.be.revertedWithCustomError(
      market, "ListingExpiredError"
    );
  });

  it("20: cancels listing and returns NFT", async function () {
    await list();

    await expect(market.connect(author).cancelListing(1))
      .to.emit(market, "ListingCancelled")
      .withArgs(1);

    expect((await market.listings(1)).state).to.equal(3n);
    expect(await nft.ownerOf(1)).to.equal(author.address);
    expect(await market.activeListingByToken(1)).to.equal(0n);
  });

  it("21: rejects cancellation by outsider", async function () {
    await list();

    await expect(
      market.connect(outsider).cancelListing(1)
    ).to.be.revertedWithCustomError(market, "NotSeller");
  });

  it("22: rejects repeated cancellation", async function () {
    await list();
    await market.connect(author).cancelListing(1);

    await expect(
      market.connect(author).cancelListing(1)
    ).to.be.revertedWithCustomError(market, "ListingNotActive");
  });

  it("23: rejects cancellation after expiration", async function () {
    await list();
    await networkHelpers.time.increaseTo(expiresAt);

    await expect(
      market.connect(author).cancelListing(1)
    ).to.be.revertedWithCustomError(market, "ListingExpiredError");
  });

  it("24: rejects premature expiration", async function () {
    await list();

    await expect(
      market.expireListing(1)
    ).to.be.revertedWithCustomError(market, "ListingNotExpired");
  });

  it("25: expires listing and returns NFT", async function () {
    await list();
    await networkHelpers.time.increaseTo(expiresAt);

    await expect(market.connect(outsider).expireListing(1))
      .to.emit(market, "ListingExpired")
      .withArgs(1);

    expect((await market.listings(1)).state).to.equal(4n);
    expect(await nft.ownerOf(1)).to.equal(author.address);
    expect(await market.activeListingByToken(1)).to.equal(0n);
  });

  it("26: rejects repeated expiration", async function () {
    await list();
    await networkHelpers.time.increaseTo(expiresAt);
    await market.expireListing(1);

    await expect(
      market.expireListing(1)
    ).to.be.revertedWithCustomError(market, "ListingNotActive");
  });

  it("27: rejects purchase of cancelled listing", async function () {
    await list();
    await market.connect(author).cancelListing(1);

    await expect(buy()).to.be.revertedWithCustomError(
      market, "ListingNotActive"
    );
  });

  it("28: allows relisting after cancellation", async function () {
    await list();
    await market.connect(author).cancelListing(1);

    await nft.connect(author).approve(marketAddress, 1);
    await list();

    expect((await market.listings(1)).state).to.equal(3n);
    expect((await market.listings(2)).state).to.equal(1n);
    expect(await market.activeListingByToken(1)).to.equal(2n);
  });

  it("29: withdraws seller proceeds", async function () {
    await list();
    await buy();

    await expect(market.connect(author).withdraw())
      .to.emit(market, "FundsWithdrawn")
      .withArgs(author.address, price - fee);

    expect(await market.balances(author.address)).to.equal(0n);
    expect(await ethers.provider.getBalance(marketAddress))
      .to.equal(fee);
  });

  it("30: withdraws platform commission", async function () {
    await list();
    await buy();

    await expect(market.connect(platform).withdraw())
      .to.emit(market, "FundsWithdrawn")
      .withArgs(platform.address, fee);

    expect(await market.balances(platform.address)).to.equal(0n);
  });

  it("31: rejects withdrawal without funds", async function () {
    await expect(
      market.connect(outsider).withdraw()
    ).to.be.revertedWithCustomError(market, "NothingToWithdraw");
  });

  it("32: rejects repeated withdrawal", async function () {
    await list();
    await buy();
    await market.connect(author).withdraw();

    await expect(
      market.connect(author).withdraw()
    ).to.be.revertedWithCustomError(market, "NothingToWithdraw");
  });

  it("33: updates platform fee", async function () {
    await expect(market.setFee(750))
      .to.emit(market, "FeeUpdated")
      .withArgs(500, 750);

    expect(await market.feeBps()).to.equal(750n);
  });

  it("34: rejects fee above maximum", async function () {
    await expect(
      market.setFee(1001)
    ).to.be.revertedWithCustomError(market, "InvalidFee");
  });

  it("35: rejects unauthorized fee update", async function () {
    await expect(
      market.connect(author).setFee(750)
    ).to.be.revertedWithCustomError(
      market, "AccessControlUnauthorizedAccount"
    );
  });

  it("36: preserves fee snapshot after update", async function () {
    await list();
    await market.setFee(1000);
    await buy();

    expect(await market.balances(platform.address))
      .to.equal(fee);
  });

  it("37: supports zero commission", async function () {
    await market.setFee(0);
    await list();
    await buy();

    expect(await market.balances(author.address)).to.equal(price);
    expect(await market.balances(platform.address)).to.equal(0n);
  });

  it("38: rounds commission down without losing funds", async function () {
    await market.connect(author).createListing(
      1, 101, expiresAt
    );

    await market.connect(buyer).buy(1, { value: 101 });

    expect(await market.balances(platform.address)).to.equal(5n);
    expect(await market.balances(author.address)).to.equal(96n);
  });

  it("39: blocks new listings during pause", async function () {
    await market.pause();

    await expect(list()).to.be.revertedWithCustomError(
      market, "EnforcedPause"
    );
  });

  it("40: blocks purchases during pause", async function () {
    await list();
    await market.pause();

    await expect(buy()).to.be.revertedWithCustomError(
      market, "EnforcedPause"
    );
  });

  it("41: allows cancellation during pause", async function () {
    await list();
    await market.pause();
    await nft.pause();

    await market.connect(author).cancelListing(1);

    expect(await nft.ownerOf(1)).to.equal(author.address);
  });

  it("42: allows expiration during pause", async function () {
    await list();
    await market.pause();
    await networkHelpers.time.increaseTo(expiresAt);

    await market.expireListing(1);

    expect(await nft.ownerOf(1)).to.equal(author.address);
  });

  it("43: allows withdrawal during pause", async function () {
    await list();
    await buy();
    await market.pause();

    await market.connect(author).withdraw();

    expect(await market.balances(author.address)).to.equal(0n);
  });

  it("44: restores marketplace after unpause", async function () {
    await expect(market.pause())
      .to.emit(market, "Paused")
      .withArgs(admin.address);

    await expect(market.unpause())
      .to.emit(market, "Unpaused")
      .withArgs(admin.address);

    await list();
    await buy();

    expect(await nft.ownerOf(1)).to.equal(buyer.address);
  });

  it("45: rejects unauthorized pause and unpause", async function () {
    await expect(
      market.connect(outsider).pause()
    ).to.be.revertedWithCustomError(
      market, "AccessControlUnauthorizedAccount"
    );

    await market.pause();

    await expect(
      market.connect(outsider).unpause()
    ).to.be.revertedWithCustomError(
      market, "AccessControlUnauthorizedAccount"
    );
  });

  it("46: completes full PhotoChain lifecycle", async function () {
    const decision = await registry.getDecision(1);

    expect(decision.imageHash).to.equal(imageHash);
    expect(decision.tagsMask).to.equal(194n);
    expect(decision.quality).to.equal(85n);
    expect(decision.modelId).to.equal(1n);

    await list();
    await buy();

    expect(await nft.ownerOf(1)).to.equal(buyer.address);
    expect(await nft.getImageHash(1)).to.equal(imageHash);
    expect(await nft.decisionIds(1)).to.equal(1n);

    await market.connect(author).withdraw();
    await market.connect(platform).withdraw();

    expect(await ethers.provider.getBalance(marketAddress))
      .to.equal(0n);

    expect(await market.balances(author.address)).to.equal(0n);
    expect(await market.balances(platform.address)).to.equal(0n);
  });
});