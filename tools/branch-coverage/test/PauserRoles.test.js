const { expect } = require("chai");
const { ethers } = require("hardhat");

const networkHelpers = {
    time: {
        latest: async () => {
            const block = await ethers.provider.getBlock("latest");
            return block.timestamp;
        },
        setNextBlockTimestamp: async (timestamp) => {
            await ethers.provider.send(
                "evm_setNextBlockTimestamp",
                [Number(timestamp)]
            );
        },
        increaseTo: async (timestamp) => {
            await ethers.provider.send(
                "evm_setNextBlockTimestamp",
                [Number(timestamp)]
            );
            await ethers.provider.send("evm_mine", []);
        }
    }
};

describe("PhotoChain pauser roles", function () {
    let admin, oracle, pauser, outsider;
    let registry, nft, market;

    beforeEach(async function () {
        [admin, oracle, pauser, outsider] =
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
            admin.address
        ]);
        await market.waitForDeployment();
    });

    for (const name of ["MLRegistry", "ImageNFT", "Marketplace"]) {
        describe(name, function () {
            let target;
            let role;

            beforeEach(async function () {
                target = {
                    MLRegistry: registry,
                    ImageNFT: nft,
                    Marketplace: market
                }[name];

                role = await target.PAUSER_ROLE();
            });

            it("assigns initial pauser role", async function () {
                expect(
                    await target.hasRole(role, admin.address)
                ).to.equal(true);
            });

            it("allows delegated pauser to pause and unpause", async function () {
                await target.grantRole(role, pauser.address);

                expect(await target.hasRole(
                    await target.DEFAULT_ADMIN_ROLE(),
                    pauser.address
                )).to.equal(false);

                await target.connect(pauser).pause();
                expect(await target.paused()).to.equal(true);

                await target.connect(pauser).unpause();
                expect(await target.paused()).to.equal(false);
            });

            it("rejects unauthorized role grant", async function () {
                await expect(
                    target.connect(outsider).grantRole(
                        role, outsider.address
                    )
                ).to.be.revertedWithCustomError(
                    target, "AccessControlUnauthorizedAccount"
                );
            });

            it("rejects pauser after role revocation", async function () {
                await target.grantRole(role, pauser.address);
                await target.revokeRole(role, pauser.address);

                await expect(
                    target.connect(pauser).pause()
                ).to.be.revertedWithCustomError(
                    target, "AccessControlUnauthorizedAccount"
                );
            });
        });
    }
});