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

describe("MLRegistry", function () {
  let registry, admin, oracle, author, outsider, newOracle;

  const modelHash = ethers.id("photochain-model-v1");
  const imageHash = ethers.id("test-image");
  const tags = 194n;

  beforeEach(async function () {
    [admin, oracle, author, outsider, newOracle] =
      await ethers.getSigners();

    registry = await ethers.deployContract("MLRegistry", [
      admin.address,
      oracle.address
    ]);

    await registry.waitForDeployment();
  });

  async function prepare() {
    await registry.registerModel(modelHash, "1.0.0");
    await registry.connect(author).requestAnalysis(imageHash);
  }

  async function submit() {
    return registry.connect(oracle).submitDecision(
      1, imageHash, 1, tags, 85, 9200
    );
  }

  it("01: assigns administrator and oracle roles", async function () {
    expect(await registry.hasRole(
      await registry.DEFAULT_ADMIN_ROLE(), admin.address
    )).to.equal(true);

    expect(await registry.hasRole(
      await registry.ORACLE_ROLE(), oracle.address
    )).to.equal(true);

    expect(await registry.oracle()).to.equal(oracle.address);
  });

  it("02: rejects zero administrator", async function () {
    await expect(ethers.deployContract("MLRegistry", [
      ethers.ZeroAddress, oracle.address
    ])).to.be.revertedWithCustomError(registry, "InvalidAddress");
  });

  it("03: rejects zero oracle", async function () {
    await expect(ethers.deployContract("MLRegistry", [
      admin.address, ethers.ZeroAddress
    ])).to.be.revertedWithCustomError(registry, "InvalidAddress");
  });

  it("04: registers model and emits event", async function () {
    await expect(registry.registerModel(modelHash, "1.0.0"))
      .to.emit(registry, "ModelRegistered")
      .withArgs(1, modelHash, "1.0.0");

    const model = await registry.models(1);
    expect(model.modelHash).to.equal(modelHash);
    expect(model.version).to.equal("1.0.0");
  });

  it("05: rejects unauthorized model registration", async function () {
    await expect(
      registry.connect(author).registerModel(modelHash, "1.0.0")
    ).to.be.revertedWithCustomError(
      registry, "AccessControlUnauthorizedAccount"
    );
  });

  it("06: rejects zero model hash", async function () {
    await expect(
      registry.registerModel(ethers.ZeroHash, "1.0.0")
    ).to.be.revertedWithCustomError(registry, "InvalidModel");
  });

  it("07: rejects empty model version", async function () {
    await expect(
      registry.registerModel(modelHash, "")
    ).to.be.revertedWithCustomError(registry, "InvalidModel");
  });

  it("08: rejects oversized model version", async function () {
    await expect(
      registry.registerModel(modelHash, "a".repeat(65))
    ).to.be.revertedWithCustomError(registry, "InvalidModel");
  });

  it("09: rejects duplicate model hash", async function () {
    await registry.registerModel(modelHash, "1.0.0");

    await expect(
      registry.registerModel(modelHash, "2.0.0")
    ).to.be.revertedWithCustomError(
      registry, "ModelAlreadyRegistered"
    );
  });

  it("10: creates analysis request and emits event", async function () {
    await expect(
      registry.connect(author).requestAnalysis(imageHash)
    ).to.emit(registry, "AnalysisRequested")
      .withArgs(1, author.address, imageHash);

    const request = await registry.requests(1);
    expect(request.author).to.equal(author.address);
    expect(request.imageHash).to.equal(imageHash);
    expect(request.decisionId).to.equal(0n);
  });

  it("11: rejects zero image hash", async function () {
    await expect(
      registry.connect(author).requestAnalysis(ethers.ZeroHash)
    ).to.be.revertedWithCustomError(registry, "InvalidImageHash");
  });

  it("12: stores complete oracle decision", async function () {
    await prepare();

    await expect(submit())
      .to.emit(registry, "DecisionRecorded")
      .withArgs(1, 1, 1, imageHash, tags, 85, 9200);

    const decision = await registry.getDecision(1);

    expect(decision.author).to.equal(author.address);
    expect(decision.imageHash).to.equal(imageHash);
    expect(decision.modelId).to.equal(1n);
    expect(decision.tagsMask).to.equal(tags);
    expect(decision.quality).to.equal(85n);
    expect(decision.confidence).to.equal(9200n);
    expect((await registry.requests(1)).decisionId).to.equal(1n);
  });

  it("13: rejects unauthorized oracle submission", async function () {
    await prepare();

    await expect(
      registry.connect(outsider).submitDecision(
        1, imageHash, 1, tags, 85, 9200
      )
    ).to.be.revertedWithCustomError(
      registry, "AccessControlUnauthorizedAccount"
    );
  });

  it("14: rejects unknown request", async function () {
    await expect(submit())
      .to.be.revertedWithCustomError(registry, "UnknownRequest");
  });

  it("15: rejects duplicate decision", async function () {
    await prepare();
    await submit();

    await expect(submit()).to.be.revertedWithCustomError(
      registry, "DecisionAlreadyRecorded"
    );
  });

  it("16: rejects mismatched image hash", async function () {
    await prepare();

    await expect(
      registry.connect(oracle).submitDecision(
        1, ethers.id("different"), 1, tags, 85, 9200
      )
    ).to.be.revertedWithCustomError(registry, "InvalidImageHash");
  });

  it("17: rejects unknown model", async function () {
    await prepare();

    await expect(
      registry.connect(oracle).submitDecision(
        1, imageHash, 99, tags, 85, 9200
      )
    ).to.be.revertedWithCustomError(registry, "UnknownModel");
  });

  it("18: rejects invalid quality", async function () {
    await prepare();

    await expect(
      registry.connect(oracle).submitDecision(
        1, imageHash, 1, tags, 101, 9200
      )
    ).to.be.revertedWithCustomError(registry, "InvalidQuality");
  });

  it("19: rejects invalid confidence", async function () {
    await prepare();

    await expect(
      registry.connect(oracle).submitDecision(
        1, imageHash, 1, tags, 85, 10001
      )
    ).to.be.revertedWithCustomError(registry, "InvalidConfidence");
  });

  it("20: rejects missing main category", async function () {
    await prepare();

    await expect(
      registry.connect(oracle).submitDecision(
        1, imageHash, 1, 64, 85, 9200
      )
    ).to.be.revertedWithCustomError(registry, "InvalidTags");
  });

  it("21: rejects multiple main categories", async function () {
    await prepare();

    await expect(
      registry.connect(oracle).submitDecision(
        1, imageHash, 1, 3, 85, 9200
      )
    ).to.be.revertedWithCustomError(registry, "InvalidTags");
  });

  it("22: rejects unsupported tag bits", async function () {
    await prepare();

    await expect(
      registry.connect(oracle).submitDecision(
        1, imageHash, 1, 16385, 85, 9200
      )
    ).to.be.revertedWithCustomError(registry, "InvalidTags");
  });

  it("23: accepts boundary quality and confidence", async function () {
    await prepare();

    await registry.connect(oracle).submitDecision(
      1, imageHash, 1, 1, 100, 10000
    );

    const decision = await registry.getDecision(1);
    expect(decision.quality).to.equal(100n);
    expect(decision.confidence).to.equal(10000n);
  });

  it("24: rejects unknown decision", async function () {
    await expect(
      registry.getDecision(99)
    ).to.be.revertedWithCustomError(registry, "UnknownDecision");
  });

  it("25: rotates oracle and revokes old access", async function () {
    await prepare();

    await expect(registry.setOracle(newOracle.address))
      .to.emit(registry, "OracleChanged")
      .withArgs(oracle.address, newOracle.address);

    await expect(submit()).to.be.revertedWithCustomError(
      registry, "AccessControlUnauthorizedAccount"
    );

    await registry.connect(newOracle).submitDecision(
      1, imageHash, 1, tags, 85, 9200
    );

    expect(await registry.oracle()).to.equal(newOracle.address);
    expect((await registry.getDecision(1)).quality).to.equal(85n);
  });

  it("26: rejects unauthorized oracle rotation", async function () {
    await expect(
      registry.connect(author).setOracle(newOracle.address)
    ).to.be.revertedWithCustomError(
      registry, "AccessControlUnauthorizedAccount"
    );
  });

  it("27: rejects zero replacement oracle", async function () {
    await expect(
      registry.setOracle(ethers.ZeroAddress)
    ).to.be.revertedWithCustomError(registry, "InvalidAddress");
  });

  it("28: prevents direct oracle role grant", async function () {
    await expect(
      registry.grantRole(await registry.ORACLE_ROLE(), outsider.address)
    ).to.be.revertedWithCustomError(
      registry, "OracleRoleManagedSeparately"
    );
  });

  it("29: prevents direct oracle role revocation", async function () {
    await expect(
      registry.revokeRole(await registry.ORACLE_ROLE(), oracle.address)
    ).to.be.revertedWithCustomError(
      registry, "OracleRoleManagedSeparately"
    );
  });

  it("30: prevents direct oracle role renunciation", async function () {
    await expect(
      registry.connect(oracle).renounceRole(
        await registry.ORACLE_ROLE(), oracle.address
      )
    ).to.be.revertedWithCustomError(
      registry, "OracleRoleManagedSeparately"
    );
  });

  it("31: supports ordinary role management", async function () {
    const role = ethers.id("TEST_ROLE");

    await registry.grantRole(role, author.address);
    expect(await registry.hasRole(role, author.address)).to.equal(true);

    await registry.revokeRole(role, author.address);
    expect(await registry.hasRole(role, author.address)).to.equal(false);

    await registry.grantRole(role, author.address);
    await registry.connect(author).renounceRole(role, author.address);
    expect(await registry.hasRole(role, author.address)).to.equal(false);
  });

  it("32: blocks operations while paused and restores them", async function () {
    await prepare();

    await expect(registry.pause())
      .to.emit(registry, "Paused")
      .withArgs(admin.address);

    await expect(submit()).to.be.revertedWithCustomError(
      registry, "EnforcedPause"
    );

    await expect(
      registry.connect(author).requestAnalysis(imageHash)
    ).to.be.revertedWithCustomError(registry, "EnforcedPause");

    await expect(
      registry.registerModel(ethers.id("model2"), "2.0.0")
    ).to.be.revertedWithCustomError(registry, "EnforcedPause");

    await expect(registry.unpause())
      .to.emit(registry, "Unpaused")
      .withArgs(admin.address);

    await submit();

    expect((await registry.getDecision(1)).quality).to.equal(85n);
  });

  it("33: rejects unauthorized pause and unpause", async function () {
    await expect(
      registry.connect(author).pause()
    ).to.be.revertedWithCustomError(
      registry, "AccessControlUnauthorizedAccount"
    );

    await registry.pause();

    await expect(
      registry.connect(author).unpause()
    ).to.be.revertedWithCustomError(
      registry, "AccessControlUnauthorizedAccount"
    );
  });
});