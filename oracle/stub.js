export const MODEL_VERSION = "stub-1.0.0";

export const TAG_BITS = Object.freeze({
    buildings: 0,
    forest: 1,
    glacier: 2,
    mountain: 3,
    sea: 4,
    street: 5,
    water: 6,
    vegetation: 7,
    snow_ice: 8,
    sky: 9,
    architecture: 10,
    road: 11,
    rocks: 12,
    urban: 13
});

export function analyzeImage(imageHash) {
    if (!/^0x[0-9a-fA-F]{64}$/.test(imageHash)) {
        throw new Error("Invalid SHA-256 hash");
    }

    if (BigInt(imageHash) === 0n) {
        throw new Error("Zero image hash");
    }

    const category = "forest";
    const tags = ["water", "vegetation"];

    const labels = [category, ...tags];

    const tagsMask = labels.reduce(
        (mask, tag) => mask | (1n << BigInt(TAG_BITS[tag])),
        0n
    );

    return {
        imageHash,
        modelVersion: MODEL_VERSION,
        category,
        tags,
        tagsMask,
        quality: 85,
        confidence: 9200,
        isStub: true
    };
}