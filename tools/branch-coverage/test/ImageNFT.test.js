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

describe("ImageNFT", function () {
  let registry, nft, admin, oracle, author, buyer;

  const imageHash = ethers.sha256(
    ethers.toUtf8Bytes("test-image")
  );

  const modelHash = ethers.sha256(
    ethers.toUtf8Bytes("test-model")
  );

  const uri = "https://example.com/metadata/1.json";

  beforeEach(async function () {
    [admin, oracle, author, buyer] =
      await ethers.getSigners();

    registry = await ethers.deployContract("MLRegistry", [
      admin.address,
      oracle.address
    ]);

    await registry.waitForDeployment();

    nft = await ethers.deployContract("ImageNFT", [
      admin.address,
      await registry.getAddress()
    ]);

    await nft.waitForDeployment();

    await registry.registerModel(modelHash, "1.0.0");

    await registry.connect(author).requestAnalysis(imageHash);

    await registry.connect(oracle).submitDecision(
      1, imageHash, 1, 194, 85, 9200
    );
  });

  async function mint() {
    return nft.connect(author).mint(imageHash, 1, uri);
  }

  it("01: initializes collection", async function () {
    expect(await nft.name()).to.equal("PhotoChain Images");
    expect(await nft.symbol()).to.equal("PHOTO");
    expect(await nft.registry()).to.equal(
      await registry.getAddress()
    );
    expect(await nft.nextTokenId()).to.equal(1n);
  });

  it("02: rejects zero administrator", async function () {
    await expect(
      ethers.deployContract("ImageNFT", [
        ethers.ZeroAddress,
        await registry.getAddress()
      ])
    ).to.be.revertedWithCustomError(nft, "InvalidAddress");
  });

  it("03: rejects zero registry address", async function () {
    await expect(
      ethers.deployContract("ImageNFT", [
        admin.address,
        ethers.ZeroAddress
      ])
    ).to.be.revertedWithCustomError(nft, "InvalidAddress");
  });

  it("04: rejects registry without contract code", async function () {
    await expect(
      ethers.deployContract("ImageNFT", [
        admin.address,
        buyer.address
      ])
    ).to.be.revertedWithCustomError(nft, "InvalidAddress");
  });

  it("05: mints NFT and emits event", async function () {
    await expect(mint())
      .to.emit(nft, "ImageMinted")
      .withArgs(1, author.address, imageHash, 1);

    expect(await nft.ownerOf(1)).to.equal(author.address);
    expect(await nft.balanceOf(author.address)).to.equal(1n);
    expect(await nft.nextTokenId()).to.equal(2n);
  });

  it("06: stores image hash and decision identifier", async function () {
    await mint();

    expect(await nft.getImageHash(1)).to.equal(imageHash);
    expect(await nft.decisionIds(1)).to.equal(1n);
    expect(await nft.usedImageHashes(imageHash)).to.equal(true);
  });

  it("07: stores metadata URI", async function () {
    await mint();

    expect(await nft.tokenURI(1)).to.equal(uri);
  });

  it("08: rejects duplicate image minting", async function () {
    await mint();

    await expect(mint()).to.be.revertedWithCustomError(
      nft, "ImageAlreadyMinted"
    );
  });

  it("09: rejects unknown ML decision", async function () {
    await expect(
      nft.connect(author).mint(imageHash, 99, uri)
    ).to.be.revertedWithCustomError(nft, "InvalidDecision");
  });

  it("10: rejects mismatched image hash", async function () {
    await expect(
      nft.connect(author).mint(
        ethers.id("different-image"), 1, uri
      )
    ).to.be.revertedWithCustomError(nft, "InvalidDecision");
  });

  it("11: rejects zero image hash", async function () {
    await expect(
      nft.connect(author).mint(ethers.ZeroHash, 1, uri)
    ).to.be.revertedWithCustomError(nft, "InvalidDecision");
  });

  it("12: rejects another author's decision", async function () {
    await expect(
      nft.connect(buyer).mint(imageHash, 1, uri)
    ).to.be.revertedWithCustomError(nft, "UnauthorizedAuthor");
  });

  it("13: rejects empty metadata URI", async function () {
    await expect(
      nft.connect(author).mint(imageHash, 1, "")
    ).to.be.revertedWithCustomError(nft, "InvalidURI");
  });

  it("14: rejects oversized metadata URI", async function () {
    await expect(
      nft.connect(author).mint(
        imageHash, 1, "a".repeat(513)
      )
    ).to.be.revertedWithCustomError(nft, "InvalidURI");
  });

  it("15: rejects hash lookup for unknown token", async function () {
    await expect(
      nft.getImageHash(99)
    ).to.be.revertedWithCustomError(
      nft, "ERC721NonexistentToken"
    );
  });

  it("16: transfers NFT and preserves metadata", async function () {
    await mint();

    await nft.connect(author).transferFrom(
      author.address, buyer.address, 1
    );

    expect(await nft.ownerOf(1)).to.equal(buyer.address);
    expect(await nft.getImageHash(1)).to.equal(imageHash);
    expect(await nft.tokenURI(1)).to.equal(uri);
    expect(await nft.decisionIds(1)).to.equal(1n);
  });

  it("17: rejects unauthorized transfer", async function () {
    await mint();

    await expect(
      nft.connect(buyer).transferFrom(
        author.address, buyer.address, 1
      )
    ).to.be.revertedWithCustomError(
      nft, "ERC721InsufficientApproval"
    );
  });

  it("18: supports approved transfer", async function () {
    await mint();

    await nft.connect(author).approve(buyer.address, 1);

    await nft.connect(buyer).transferFrom(
      author.address, buyer.address, 1
    );

    expect(await nft.ownerOf(1)).to.equal(buyer.address);
  });

  it("19: blocks minting during pause", async function () {
    await expect(nft.pause())
      .to.emit(nft, "Paused")
      .withArgs(admin.address);

    await expect(mint()).to.be.revertedWithCustomError(
      nft, "EnforcedPause"
    );
  });

  it("20: restores minting after unpause", async function () {
    await nft.pause();

    await expect(nft.unpause())
      .to.emit(nft, "Unpaused")
      .withArgs(admin.address);

    await mint();

    expect(await nft.ownerOf(1)).to.equal(author.address);
  });

  it("21: rejects unauthorized pause", async function () {
    await expect(
      nft.connect(author).pause()
    ).to.be.revertedWithCustomError(
      nft, "AccessControlUnauthorizedAccount"
    );
  });

  it("22: rejects unauthorized unpause", async function () {
    await nft.pause();

    await expect(
      nft.connect(author).unpause()
    ).to.be.revertedWithCustomError(
      nft, "AccessControlUnauthorizedAccount"
    );
  });

  it("23: allows existing NFT transfers during pause", async function () {
    await mint();
    await nft.pause();

    await nft.connect(author).transferFrom(
      author.address, buyer.address, 1
    );

    expect(await nft.ownerOf(1)).to.equal(buyer.address);
  });

  it("24: supports ERC721 and access control interfaces", async function () {
    expect(await nft.supportsInterface("0x80ac58cd"))
      .to.equal(true);

    expect(await nft.supportsInterface("0x5b5e139f"))
      .to.equal(true);

    expect(await nft.supportsInterface("0x7965db0b"))
      .to.equal(true);

    expect(await nft.supportsInterface("0xffffffff"))
      .to.equal(false);
  });
});