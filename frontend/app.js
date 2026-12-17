"use strict";

const API = window.PhotoChainAPI;
const Wallet = window.PhotoChainWallet;

const $ = id => document.getElementById(id);

const state = {
    config: null,
    decision: null,
    offset: 0,
    limit: 12,
    total: 0,
    busy: false
};

function status(message, type = "") {
    $("status").textContent = message;
    $("status").className = `status ${type}`;
}

function element(tag, text, className = "") {
    const node = document.createElement(tag);
    node.textContent = text;
    node.className = className;
    return node;
}

function positiveId(id) {
    const value = $(id).value.trim();

    if (!/^[1-9]\d*$/.test(value)) {
        throw new Error("Вкажіть коректний ID");
    }

    return value;
}

function validHash(value) {
    if (!/^0x[0-9a-fA-F]{64}$/.test(value)) {
        throw new Error("Некоректний SHA-256");
    }

    return value.toLowerCase();
}

async function refreshWalletBalance() {
    try {
        const account = await Wallet.getAccount();

        if (Wallet.address === account.address) {
            $("wallet-balance").textContent =
                `${Number(account.balanceEth).toFixed(6)} ETH`;
        }
    } catch (error) {
        console.warn("Balance refresh failed", error);
    }
}

function transactionStatus(data) {

    if (data.status === "confirmed") {
        void refreshWalletBalance();
    }


    const messages = {
        awaiting_signature: "Очікування підпису MetaMask",
        pending: "Очікування підтвердження",
        confirmed: "Транзакцію підтверджено"
    };

    const box = $("transaction-status");

    box.replaceChildren(
        element("p", messages[data.status] || data.status),
        element("p", `Операція: ${data.method}`)
    );

    if (data.transactionHash) {
        appendTransaction(box, data.transactionHash);
    }

    if (data.blockNumber !== undefined) {
        box.append(
            element("p", `Блок: ${data.blockNumber}`),
            element("p", `Gas: ${data.gasUsed}`)
        );
    }

    status(
        messages[data.status],
        data.status === "confirmed" ? "success" : "pending"
    );
}

function appendTransaction(box, hash) {

    if (!hash) return;

    if (state.config?.explorerUrl) {

        const link = element("a", hash);

        link.href =
            state.config.explorerUrl.replace(/\/$/, "") +
            "/tx/" + encodeURIComponent(hash);

        link.target = "_blank";
        link.rel = "noopener noreferrer";

        box.append(link);

    } else {

        box.append(element("p", `TX: ${hash}`));
    }
}

async function run(action) {

    if (state.busy) return;

    state.busy = true;

    const buttons = [...document.querySelectorAll("button")];
    const previous = buttons.map(button => button.disabled);

    buttons.forEach(button => button.disabled = true);

    try {

        await action();

    } catch (error) {

        console.error(error);

        status(Wallet.formatError(error), "error");

    } finally {

        state.busy = false;

        buttons.forEach((button, index) => {
            button.disabled = previous[index];
        });

        updateControls();
    }
}

function bind(id, action) {
    $(id).addEventListener("click", () => run(action));
}

function updateControls() {

    const connected = Boolean(Wallet.address);

    $("request-analysis").disabled =
        !connected || !$("image-hash").value;

    $("mint-nft").disabled =
        !connected ||
        !state.decision ||
        state.decision.author.toLowerCase() !==
            Wallet.address.toLowerCase() ||
        state.decision.imageHash.toLowerCase() !==
            $("image-hash").value.toLowerCase();

    for (const id of [
        "create-listing",
        "cancel-listing",
        "refresh-income",
        "withdraw-income"
    ]) {
        $(id).disabled = !connected;
    }

    $("previous-page").disabled = state.offset === 0;

    $("next-page").disabled =
        state.offset + state.limit >= state.total;
}

function showPanel(name) {

    for (const panel of ["author", "buyer", "audit"]) {

        $(panel + "-panel").hidden = panel !== name;

        $("tab-" + panel).classList.toggle(
            "active",
            panel === name
        );
    }
}

let walletConnecting = false;

async function connectWallet() {

    if (walletConnecting) {
        return;
    }

    walletConnecting = true;
    $("connect-wallet").disabled = true;

    try {


    const account = await Wallet.connect(state.config);

    await Wallet.assertReady();

    $("wallet-address").textContent = account.address;

    $("wallet-balance").textContent =
        `${Number(account.balanceEth).toFixed(6)} ETH`;

    $("connect-wallet").textContent = "Перепідключити";

    status("Гаманець підключено", "success");

    updateControls();

    } catch (error) {
        walletConnecting = false;
        resetWallet();
        throw error;
    } finally {
        walletConnecting = false;
        $("connect-wallet").disabled = false;
        updateControls();
    }
}

function resetWallet() {

    if (walletConnecting) {
        return;
    }


    Wallet.disconnect();

    $("wallet-address").textContent = "";
    $("wallet-balance").textContent = "";
    $("connect-wallet").textContent = "Підключити MetaMask";

    status(
        "Гаманець або мережу змінено. Підключіться повторно.",
        "pending"
    );

    updateControls();
}

async function initialize() {

    state.config = await API.getConfig();

    $("network").textContent =
        `${state.config.network} | Chain ID: ${state.config.chainId}`;

    for (const category of state.config.categories) {

        const option = element("option", category);

        option.value = category;

        $("filter-category").append(option);
    }

    for (const tag of state.config.tags) {

        const option = element("option", tag);

        option.value = tag;

        $("filter-tag").append(option);
    }

    if (window.ethereum) {

        window.ethereum.on("accountsChanged", resetWallet);
        window.ethereum.on("chainChanged", resetWallet);
    }

    status("PhotoChain готовий до роботи", "success");

    updateControls();
}

bind("connect-wallet", connectWallet);

bind("tab-author", async () => showPanel("author"));

bind("tab-buyer", async () => {
    showPanel("buyer");
    state.offset = 0;
    await searchListings();
});

bind("tab-audit", async () => showPanel("audit"));

function resetDecision() {

    state.decision = null;

    $("decision-id").value = "";
    $("request-id").value = "";
    $("token-id").value = "";

    $("decision-result").textContent =
        "Результат ще не завантажено.";
}

function displayImage(hash) {

    $("image-hash").value = hash;

    $("image-preview").src = API.getImageUrl(hash);

    $("image-preview").hidden = false;

    $("audit-hash").value = hash;
}

bind("upload-image", async () => {

    const file = $("image-file").files[0];

    if (!file) {
        throw new Error("Оберіть фотографію");
    }

    if (file.size > state.config.maxImageBytes) {
        throw new Error("Файл перевищує допустимий розмір");
    }

    status("Завантаження фотографії...", "pending");

    const result = await API.uploadImage(file);

    const hash = validHash(result.imageHash);

    resetDecision();

    displayImage(hash);

    status("Фотографію збережено", "success");
});


async function waitForDecision(requestId) {

    const deadline = Date.now() + 120000;

    while (Date.now() < deadline) {

        const result = await API.getRequest(requestId);

        if (result.decisionId && Number(result.decisionId) > 0) {

            $("decision-id").value = result.decisionId;

            await loadDecision(String(result.decisionId));

            return;
        }

        status(
            `Запит №${requestId}: очікується ML-рішення...`,
            "pending"
        );

        await new Promise(
            resolve => setTimeout(resolve, 3000)
        );
    }

    status(
        "Час очікування вичерпано. Перевірте запит вручну.",
        "pending"
    );
}

bind("request-analysis", async () => {

    const hash = validHash($("image-hash").value);

    resetDecision();

    const id = await Wallet.requestAnalysis(
        hash,
        transactionStatus
    );

    $("request-id").value = id;

    status(
        `Запит №${id} створено. Очікується ML-рішення.`,
        "pending"
    );

    await waitForDecision(id);
});

bind("check-request", async () => {

    const id = positiveId("request-id");

    const result = await API.getRequest(id);

    if (result.decisionId && Number(result.decisionId) > 0) {

        $("decision-id").value = result.decisionId;

        await loadDecision(String(result.decisionId));

    } else {

        status(
            `Запит №${id}: очікується рішення оракула`,
            "pending"
        );
    }
});

function metric(box, label, value, percent = null) {

    const row = element("div", "", "metric");

    row.append(element("div", `${label}: ${value}`));

    if (percent !== null && Number.isFinite(percent)) {

        const bar = element("div", "", "metric-bar");
        const fill = element("div", "", "metric-fill");

        fill.style.width =
            `${Math.max(0, Math.min(100, percent))}%`;

        bar.append(fill);
        row.append(bar);
    }

    box.append(row);
}

async function loadDecision(id) {

    const decision = await API.getDecision(id);

    state.decision = decision;

    displayImage(validHash(decision.imageHash));

    const box = $("decision-result");

    box.replaceChildren();

    metric(box, "ID рішення", decision.decisionId);
    metric(box, "Категорія", decision.category);

    metric(
        box,
        "Технічна якість",
        `${decision.quality}/100`,
        decision.quality
    );

    metric(
        box,
        "Впевненість",
        `${decision.confidencePercent}%`,
        decision.confidencePercent
    );

    metric(box, "Модель", decision.modelVersion);
    metric(box, "ID моделі", decision.modelId);
    metric(box, "Хеш моделі", decision.modelHash);

    const tags = element("div", "");

    for (const tag of decision.tags) {
        tags.append(element("span", tag, "tag"));
    }

    box.append(tags);

    if (decision.detailsAvailable) {

        box.append(element("h4", "Ймовірності категорій"));

        for (const [name, value] of Object.entries(
            decision.categoryProbabilities || {}
        )) {
            metric(
                box,
                name,
                `${(value * 100).toFixed(2)}%`,
                value * 100
            );
        }

        box.append(element("h4", "Ймовірності тегів"));

        for (const [name, value] of Object.entries(
            decision.tagProbabilities || {}
        )) {
            metric(
                box,
                name,
                `${(value * 100).toFixed(2)}%`,
                value * 100
            );
        }

        box.append(element("h4", "Фактори технічної якості"));

        for (const [name, value] of Object.entries(
            decision.qualityFactors || {}
        )) {
            metric(box, name, Number(value).toFixed(4));
        }

        box.append(element(
            "p",
            "Оцінка якості є відносною та базується на синтетичних спотвореннях.",
            "muted"
        ));

        box.append(element(
            "p",
            "Додаткові ймовірності та фактори зберігаються поза блокчейном.",
            "muted"
        ));

        if (decision.inferenceSeconds !== null) {

            metric(
                box,
                "Час ML-аналізу",
                `${Number(decision.inferenceSeconds).toFixed(4)} с`
            );
        }

        metric(box, "Блок", decision.blockNumber);
        metric(box, "Gas", decision.gasUsed);

        appendTransaction(box, decision.transactionHash);

    } else {

        box.append(element(
            "p",
            "Розширені дані ML-аналізу недоступні.",
            "muted"
        ));
    }

    status("ML-рішення отримано", "success");
}

bind("load-decision", async () => {
    await loadDecision(positiveId("decision-id"));
});

bind("mint-nft", async () => {

    if (!state.decision) {
        throw new Error("Спочатку отримайте ML-рішення");
    }

    const decision = state.decision;

    const hash = validHash(decision.imageHash);

    const uri = location.origin + API.getImageUrl(hash);

    const tokenId = await Wallet.mint(
        hash,
        decision.decisionId,
        uri,
        transactionStatus
    );

    $("token-id").value = tokenId;

    status(`NFT №${tokenId} створено`, "success");
});

bind("create-listing", async () => {

    const listingId = await Wallet.createListing(
        positiveId("token-id"),
        $("listing-price").value,
        $("listing-duration").value,
        transactionStatus
    );

    $("cancel-id").value = listingId;

    status(
        `Оголошення №${listingId} створено`,
        "success"
    );
});

bind("cancel-listing", async () => {

    await Wallet.cancelListing(
        positiveId("cancel-id"),
        transactionStatus
    );

    status("Оголошення скасовано", "success");
});

async function refreshIncome() {

    const balance = await Wallet.getWithdrawableBalance();

    $("withdrawable-balance").textContent =
        `Баланс: ${balance} ETH`;
}

bind("refresh-income", refreshIncome);

bind("withdraw-income", async () => {

    await Wallet.withdraw(transactionStatus);

    await refreshIncome();

    status("Кошти успішно виведено", "success");
});

function renderListing(item) {

    const card = element("article", "", "card");

    const image = document.createElement("img");

    image.src = API.getImageUrl(validHash(item.imageHash));
    image.alt = item.category;
    image.className = "listing-image";
    image.loading = "lazy";

    card.append(
        image,
        element("h3", `NFT №${item.tokenId}`),
        element("p", `${item.priceEth} ETH`, "price"),
        element("p", `Категорія: ${item.category}`)
    );

    metric(
        card,
        "Технічна якість",
        `${item.quality}/100`,
        item.quality
    );

    metric(
        card,
        "Впевненість ML",
        `${item.confidencePercent}%`,
        item.confidencePercent
    );

    const tags = element("div", "");

    for (const tag of item.tags) {
        tags.append(element("span", tag, "tag"));
    }

    card.append(tags);

    card.append(
        element("p", `Оголошення №${item.listingId}`, "muted"),
        element("p", `Автор: ${item.author}`, "muted"),
        element("p", `Продавець: ${item.seller}`, "muted"),
        element(
            "p",
            `Дійсне до: ${new Date(
                item.expiresAt * 1000
            ).toLocaleString("uk-UA")}`,
            "muted"
        ),
        element(
            "p",
            `Комісія платформи: ${item.feeBps / 100}%`,
            "muted"
        )
    );

    const buyButton = element("button", "Придбати NFT");

    buyButton.addEventListener("click", () => run(async () => {

        await Wallet.assertReady();

        if (
            Wallet.address.toLowerCase() ===
            item.seller.toLowerCase()
        ) {
            throw new Error(
                "Не можна придбати власне оголошення"
            );
        }

        await Wallet.buy(
            item.listingId,
            item.priceWei,
            transactionStatus
        );

        await searchListings();

        status(
            `NFT №${item.tokenId} успішно придбано`,
            "success"
        );
    }));

    const decisionButton = element(
        "button",
        "ML-рішення",
        "secondary"
    );

    decisionButton.addEventListener("click", () => run(async () => {

        showPanel("author");

        $("decision-id").value = item.decisionId;

        await loadDecision(String(item.decisionId));
    }));

    const auditButton = element(
        "button",
        "Історія",
        "secondary"
    );

    auditButton.addEventListener("click", () => run(async () => {

        showPanel("audit");

        $("audit-hash").value = item.imageHash;

        await loadAudit();
    }));

    const actions = element("div", "", "actions");

    actions.append(
        buyButton,
        decisionButton,
        auditButton
    );

    card.append(actions);

    return card;
}

async function searchListings() {

    const quality = Number($("filter-quality").value);

    if (
        !Number.isInteger(quality) ||
        quality < 0 ||
        quality > 100
    ) {
        throw new Error(
            "Якість повинна бути від 0 до 100"
        );
    }

    const result = await API.getListings({
        category: $("filter-category").value,
        tag: $("filter-tag").value,
        min_quality: quality,
        limit: state.limit,
        offset: state.offset
    });

    state.total = result.total;

    const container = $("listings");

    container.replaceChildren();

    for (const item of result.items) {
        container.append(renderListing(item));
    }

    $("listing-count").textContent =
        `Знайдено оголошень: ${result.total}`;

    $("page-number").textContent =
        String(Math.floor(state.offset / state.limit) + 1);

    if (!result.items.length) {

        container.append(
            element(
                "p",
                "За заданими параметрами нічого не знайдено.",
                "muted"
            )
        );
    }

    status("Пошук завершено", "success");

    updateControls();
}

bind("search-listings", async () => {

    state.offset = 0;

    await searchListings();
});

bind("previous-page", async () => {

    state.offset = Math.max(
        0,
        state.offset - state.limit
    );

    await searchListings();
});

bind("next-page", async () => {

    if (state.offset + state.limit < state.total) {

        state.offset += state.limit;

        await searchListings();
    }
});

async function checkIntegrity() {

    const hash = validHash(
        $("audit-hash").value.trim()
    );

    const result = await API.getIntegrity(hash);

    if (result.valid === false) {
        const box = $("integrity-result");

        box.replaceChildren(
            element("h3", "Порушення цілісності"),
            element("p", `Очікуваний SHA-256: ${hash}`),
            element("p", `Обчислений SHA-256: ${result.actual_hash}`),
            element("p", "Перевірка API: FAILED"),
            element("p", "Перевірка браузером: SKIPPED"),
            element("p", "Видачу пошкодженого файлу заблоковано")
        );

        status(
            "Виявлено невідповідність SHA-256",
            "error"
        );

        return;
    }


    const response = await fetch(
        API.getImageUrl(hash),
        { cache: "no-store" }
    );

    if (!response.ok) {
        throw new Error("Не вдалося отримати зображення");
    }

    const bytes = await response.arrayBuffer();

    const digest = await crypto.subtle.digest(
        "SHA-256",
        bytes
    );

    const actualHash = "0x" + Array.from(
        new Uint8Array(digest),
        byte => byte.toString(16).padStart(2, "0")
    ).join("");

    const browserValid = actualHash === hash;

    const valid = result.valid === true && browserValid;

    const box = $("integrity-result");

    box.replaceChildren(
        element(
            "h3",
            valid
                ? "Цілісність підтверджено"
                : "Порушення цілісності"
        ),
        element("p", `Очікуваний SHA-256: ${hash}`),
        element("p", `Обчислений SHA-256: ${actualHash}`),
        element(
            "p",
            `Перевірка API: ${result.valid ? "PASSED" : "FAILED"}`
        ),
        element(
            "p",
            `Перевірка браузером: ${browserValid ? "PASSED" : "FAILED"}`
        ),
        element("p", `Розмір: ${bytes.byteLength} байт`)
    );

    status(
        valid
            ? "Цілісність зображення підтверджено"
            : "Виявлено невідповідність SHA-256",
        valid ? "success" : "error"
    );
}

async function loadAudit() {

    const hash = validHash(
        $("audit-hash").value.trim()
    );

    const result = await API.getAudit(hash);

    const box = $("audit-result");

    box.replaceChildren(
        element("h3", "Історія операцій"),
        element("p", `Джерело: ${result.source}`),
        element("p", `Кількість подій: ${result.total}`)
    );

    const names = {
        AnalysisRequested: "Запит ML-аналізу",
        DecisionRecorded: "Запис ML-рішення",
        ImageMinted: "Створення NFT",
        ListingCreated: "Створення оголошення",
        ListingSold: "Продаж NFT",
        ListingCancelled: "Скасування оголошення",
        ListingExpired: "Завершення терміну продажу"
    };

    for (const event of result.events) {

        const row = element("div", "", "audit-event");

        row.append(
            element("strong", names[event.event] || event.event),
            element("p", event.event, "muted"),
            element("p", `Блок: ${event.blockNumber}`),
            element("p", `Контракт: ${event.contractAddress}`)
        );

        appendTransaction(row, event.transactionHash);

        for (const [key, value] of Object.entries(
            event.data || {}
        )) {

            row.append(
                element("p", `${key}: ${String(value)}`)
            );
        }

        box.append(row);
    }

    if (!result.events.length) {

        box.append(
            element("p", "Події не знайдено.", "muted")
        );
    }

    status("Історію отримано з блокчейну", "success");
}

bind("check-integrity", checkIntegrity);

bind("load-audit", loadAudit);

run(initialize);
