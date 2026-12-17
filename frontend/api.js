"use strict";

window.PhotoChainAPI = {

    async request(path, options = {}) {

        const response = await fetch(path, options);

        let data;

        try {
            data = await response.json();
        } catch {
            throw new Error(
                `HTTP ${response.status}: invalid API response`
            );
        }

        if (!response.ok) {

            const detail = data.detail;

            throw new Error(
                typeof detail === "string"
                    ? detail
                    : JSON.stringify(detail || data)
            );
        }

        return data;
    },

    getConfig() {
        return this.request("/api/config");
    },

    getHealth() {
        return this.request("/health");
    },

    uploadImage(file) {

        const form = new FormData();

        form.append("file", file);

        return this.request("/api/images", {
            method: "POST",
            body: form
        });
    },

    getImageUrl(hash) {
        return `/api/images/${encodeURIComponent(hash)}`;
    },

    getIntegrity(hash) {
        return this.request(
            `/api/images/${encodeURIComponent(hash)}/integrity`
        );
    },

    getRequest(id) {
        return this.request(
            `/api/requests/${encodeURIComponent(id)}`
        );
    },

    getDecision(id) {
        return this.request(
            `/api/decisions/${encodeURIComponent(id)}`
        );
    },

    getListings(filters = {}) {

        const params = new URLSearchParams();

        for (const [key, value] of Object.entries(filters)) {

            if (
                value !== undefined &&
                value !== null &&
                value !== ""
            ) {
                params.set(key, String(value));
            }
        }

        return this.request(
            `/api/listings?${params.toString()}`
        );
    },

    getAudit(hash) {
        return this.request(
            `/api/audit/${encodeURIComponent(hash)}`
        );
    },

    async getABI(name) {

        const allowed = [
            "MLRegistry",
            "ImageNFT",
            "Marketplace"
        ];

        if (!allowed.includes(name)) {
            throw new Error("Unknown contract");
        }

        return this.request(
            `/frontend/abi/${name}.json`
        );
    }
};
