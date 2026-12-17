"use strict";

window.PhotoChainWallet = {

    provider: null,
    signer: null,
    address: null,
    config: null,
    contracts: {},

    async connect(config) {

        if (!window.ethereum) {
            throw new Error("MetaMask is not installed");
        }

        this.config = config;

        await window.ethereum.request({
            method: "wallet_requestPermissions",
            params: [{ eth_accounts: {} }]
        });

        await window.ethereum.request({
            method: "eth_requestAccounts"
        });

        await this.ensureNetwork();

        this.provider = new ethers.BrowserProvider(
            window.ethereum
        );

        this.signer = await this.provider.getSigner();

        this.address = await this.signer.getAddress();

        await this.loadContracts();

        return this.getAccount();
    },

    async ensureNetwork() {

        const expected = BigInt(this.config.chainId);

        const current = BigInt(
            await window.ethereum.request({
                method: "eth_chainId"
            })
        );

        if (current === expected) {
            return;
        }

        const chainId = ethers.toQuantity(expected);

        try {

            await window.ethereum.request({
                method: "wallet_switchEthereumChain",
                params: [{ chainId }]
            });

        } catch (error) {

            if (
                error.code !== 4902 ||
                expected !== 31337n
            ) {
                throw error;
            }

            await window.ethereum.request({
                method: "wallet_addEthereumChain",
                params: [{
                    chainId,
                    chainName: "PhotoChain Local Hardhat",
                    nativeCurrency: {
                        name: "Ether",
                        symbol: "ETH",
                        decimals: 18
                    },
                    rpcUrls: [
                        "http://127.0.0.1:8545"
                    ]
                }]
            });

            await window.ethereum.request({
                method: "wallet_switchEthereumChain",
                params: [{ chainId }]
            });
        }

        const actual = BigInt(
            await window.ethereum.request({
                method: "eth_chainId"
            })
        );

        if (actual !== expected) {
            throw new Error("Incorrect blockchain network");
        }
    },

    async loadContracts() {

        const contracts = {};

        for (const name of [
            "MLRegistry",
            "ImageNFT",
            "Marketplace"
        ]) {

            const address = this.config.contracts[name];

            const code = await this.provider.getCode(
                address
            );

            if (code === "0x") {
                throw new Error(
                    `${name} is not deployed`
                );
            }

            const abi = await PhotoChainAPI.getABI(name);

            contracts[name] = new ethers.Contract(
                address,
                abi,
                this.signer
            );
        }

        this.contracts = contracts;
    },

    async getAccount() {

        await this.assertReady();

        const balance = await this.provider.getBalance(
            this.address
        );

        return {
            address: this.address,
            balanceEth: ethers.formatEther(balance),
            chainId: this.config.chainId,
            network: this.config.network
        };
    },

    async assertReady() {

        if (!this.signer || !this.address) {
            throw new Error("Connect MetaMask first");
        }

        const chainId = BigInt(
            await window.ethereum.request({
                method: "eth_chainId"
            })
        );

        if (chainId !== BigInt(this.config.chainId)) {
            throw new Error(
                "Network changed. Reconnect wallet"
            );
        }

        const accounts = await window.ethereum.request({
            method: "eth_accounts"
        });

        if (
            !accounts.length ||
            accounts[0].toLowerCase() !==
                this.address.toLowerCase()
        ) {
            throw new Error(
                "Account changed. Reconnect wallet"
            );
        }
    },

    async send(
        contractName,
        method,
        args = [],
        onStatus = () => {}
    ) {

        await this.assertReady();

        const contract = this.contracts[contractName];

        if (!contract) {
            throw new Error("Contract unavailable");
        }

        onStatus({
            status: "awaiting_signature",
            method
        });

        const tx = await contract[method](...args);

        onStatus({
            status: "pending",
            method,
            transactionHash: tx.hash
        });

        const receipt = await tx.wait();

        if (!receipt || receipt.status !== 1) {
            throw new Error("Transaction failed");
        }

        onStatus({
            status: "confirmed",
            method,
            transactionHash: receipt.hash,
            blockNumber: receipt.blockNumber,
            gasUsed: receipt.gasUsed.toString()
        });

        return receipt;
    },

    findEvent(contractName, receipt, eventName) {

        const contract = this.contracts[contractName];

        for (const log of receipt.logs) {

            if (
                log.address.toLowerCase() !==
                contract.target.toLowerCase()
            ) {
                continue;
            }

            try {

                const event = contract.interface.parseLog({
                    topics: log.topics,
                    data: log.data
                });

                if (event && event.name === eventName) {
                    return event.args;
                }

            } catch {
                continue;
            }
        }

        throw new Error(
            `Event ${eventName} not found`
        );
    },

    async requestAnalysis(hash, onStatus) {

        const receipt = await this.send(
            "MLRegistry",
            "requestAnalysis",
            [hash],
            onStatus
        );

        const event = this.findEvent(
            "MLRegistry",
            receipt,
            "AnalysisRequested"
        );

        return event.requestId.toString();
    },

    async mint(hash, decisionId, uri, onStatus) {

        const receipt = await this.send(
            "ImageNFT",
            "mint",
            [hash, BigInt(decisionId), uri],
            onStatus
        );

        const event = this.findEvent(
            "ImageNFT",
            receipt,
            "ImageMinted"
        );

        return event.tokenId.toString();
    },

    async createListing(
        tokenId,
        priceEth,
        durationDays,
        onStatus
    ) {

        await this.assertReady();

        const id = BigInt(tokenId);
        const price = ethers.parseEther(
            String(priceEth)
        );

        const days = Number(durationDays);

        if (price <= 0n) {
            throw new Error("Price must be positive");
        }

        if (
            !Number.isInteger(days) ||
            days < 1 ||
            days > 365
        ) {
            throw new Error("Invalid listing duration");
        }

        const nft = this.contracts.ImageNFT;
        const market = this.contracts.Marketplace;

        const owner = await nft.ownerOf(id);

        if (
            owner.toLowerCase() !==
            this.address.toLowerCase()
        ) {
            throw new Error("You do not own this NFT");
        }

        const approved = await nft.getApproved(id);

        if (
            approved.toLowerCase() !==
            market.target.toLowerCase()
        ) {

            await this.send(
                "ImageNFT",
                "approve",
                [market.target, id],
                onStatus
            );
        }

        const block = await this.provider.getBlock(
            "latest"
        );

        const expiresAt = BigInt(
            block.timestamp + days * 86400
        );

        const receipt = await this.send(
            "Marketplace",
            "createListing",
            [id, price, expiresAt],
            onStatus
        );

        const event = this.findEvent(
            "Marketplace",
            receipt,
            "ListingCreated"
        );

        return event.listingId.toString();
    },

    async buy(listingId, priceWei, onStatus) {

        return this.send(
            "Marketplace",
            "buy",
            [
                BigInt(listingId),
                { value: BigInt(priceWei) }
            ],
            onStatus
        );
    },

    async cancelListing(listingId, onStatus) {

        return this.send(
            "Marketplace",
            "cancelListing",
            [BigInt(listingId)],
            onStatus
        );
    },

    async getWithdrawableBalance() {

        await this.assertReady();

        const balance =
            await this.contracts.Marketplace.balances(
                this.address
            );

        return ethers.formatEther(balance);
    },

    async withdraw(onStatus) {

        return this.send(
            "Marketplace",
            "withdraw",
            [],
            onStatus
        );
    },

    disconnect() {

        this.provider = null;
        this.signer = null;
        this.address = null;
        this.contracts = {};
    },

    formatError(error) {

        if (
            error.code === 4001 ||
            error.code === "ACTION_REJECTED" ||
            error.info?.error?.code === 4001
        ) {
            return "Transaction or connection rejected";
        }

        if (error.code === "INSUFFICIENT_FUNDS") {
            return "Insufficient ETH balance";
        }

        const messages = {
            ListingNotActive: "Listing is no longer active",
            UnknownDecision: "ML decision does not exist",
            OwnListing: "You cannot buy your own listing",
            ListingExpired: "Listing has expired"
        };

        const name = error.revert?.name;

        return messages[name] ||
            error.shortMessage ||
            error.reason ||
            error.message ||
            "Unexpected wallet error";
    }
};
