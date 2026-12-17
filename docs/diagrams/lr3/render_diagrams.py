from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

OUT = Path(__file__).resolve().parent

plt.rcParams["font.family"] = "DejaVu Sans"

INK = "#26374A"
BLUE = "#E8F0FA"
GREEN = "#E5F3E9"
YELLOW = "#FFF3D6"
PURPLE = "#EEE8F8"


def component(ax, x, y, w, h, name, details, color=BLUE):

    ax.add_patch(FancyBboxPatch(
        (x, y), w, h,
        boxstyle="round,pad=0.04",
        facecolor=color,
        edgecolor=INK,
        linewidth=1.4
    ))

    ax.text(
        x+w/2, y+h-0.25,
        "<<actor>>" if name == "Користувачі" else "<<component>>",
        ha="center", va="center",
        fontsize=8, color=INK
    )

    ax.text(
        x+w/2, y+h-0.65,
        name,
        ha="center", va="center",
        fontsize=11, fontweight="bold"
    )

    ax.text(
        x+w/2, y+0.48,
        details,
        ha="center", va="center",
        fontsize=9
    )


def boundary(ax, x, y, w, h, title):

    ax.add_patch(Rectangle(
        (x, y), w, h,
        facecolor="none",
        edgecolor=INK,
        linewidth=1.2,
        linestyle="--"
    ))

    ax.text(
        x+0.2, y+h-0.25,
        title,
        fontsize=11,
        fontweight="bold",
        va="center"
    )


def arrow(ax, start, end, label="", offset=(0, 0),
          dashed=False, both=False):

    ax.annotate(
        "",
        xy=end,
        xytext=start,
        arrowprops={
            "arrowstyle": "<->" if both else "->",
            "color": INK,
            "lw": 1.3,
            "linestyle": "--" if dashed else "-"
        }
    )

    if label:
        ax.text(
            (start[0]+end[0])/2+offset[0],
            (start[1]+end[1])/2+offset[1],
            label,
            ha="center", va="center",
            fontsize=8.5,
            bbox=dict(
                facecolor="white",
                edgecolor="none",
                pad=1.5
            )
        )


def component_diagram():

    fig, ax = plt.subplots(figsize=(16, 11))

    ax.set_xlim(0, 20)
    ax.set_ylim(0, 15)
    ax.axis("off")

    ax.text(
        10, 14.65,
        "Діаграма компонентів PhotoChain",
        ha="center", fontsize=18,
        fontweight="bold"
    )

    boundary(ax, 0.4, 10.1, 19.2, 4.0,
             "Клієнтський рівень")

    component(
        ax, 1, 11.0, 4, 1.8,
        "Користувачі",
        "Автор / покупець"
    )

    component(
        ax, 8, 11.0, 4, 1.8,
        "Web-інтерфейс",
        "HTML / CSS / JavaScript / ethers.js"
    )

    component(
        ax, 15, 11.0, 4, 1.8,
        "MetaMask",
        "Підпис транзакцій"
    )

    boundary(ax, 0.4, 3.7, 11.4, 5.7,
             "Позаблокчейновий рівень")

    component(
        ax, 1, 6.7, 4.5, 1.8,
        "FastAPI",
        "REST API / OpenAPI\nПошук, аудит, цілісність",
        GREEN
    )

    component(
        ax, 6.5, 6.7, 4.5, 1.8,
        "Oracle",
        "Обробка подій / повторні спроби\nЖурнал транзакцій",
        GREEN
    )

    component(
        ax, 1, 4.2, 4.5, 1.8,
        "SQLite",
        "Зображення / SHA-256\nЧерга та журнал Oracle",
        YELLOW
    )

    component(
        ax, 6.5, 4.2, 4.5, 1.8,
        "ML-інференс",
        "CNN: категорії та теги\nRandom Forest: якість",
        PURPLE
    )

    boundary(ax, 12.5, 3.7, 7.1, 5.7,
             "Ethereum / Sepolia / Hardhat")

    component(
        ax, 13.1, 6.7, 5.9, 1.8,
        "MLRegistry",
        "Моделі / запити / ML-рішення",
        YELLOW
    )

    component(
        ax, 13.1, 4.2, 2.7, 1.8,
        "ImageNFT",
        "ERC-721\nХеш / decisionId",
        YELLOW
    )

    component(
        ax, 16.3, 4.2, 2.7, 1.8,
        "Marketplace",
        "Продаж / escrow\nРозподіл коштів",
        YELLOW
    )

    arrow(ax, (5, 11.9), (8, 11.9),
          "Взаємодія")

    arrow(ax, (12, 11.9), (15, 11.9),
          "Wallet API", both=True)

    arrow(ax, (8.5, 11), (3.25, 8.5),
          "HTTP / JSON", both=True)

    arrow(ax, (17, 11), (17, 9.4),
          "Підписані транзакції")

    arrow(ax, (3.25, 6.7), (3.25, 6),
          "SQL", both=True)

    arrow(ax, (8.75, 6.7), (8.75, 6),
          "Інференс", both=True)

    arrow(ax, (6.5, 7.0), (5.5, 5.7),
          "Дані", offset=(-0.1, 0.1))

    arrow(ax, (11, 7.6), (13.1, 7.6),
          "Події / рішення", both=True)

    arrow(ax, (14.45, 6), (14.45, 6.7),
          "Рішення")

    arrow(ax, (16.3, 5.1), (15.8, 5.1))

    ax.plot(
        [3.25, 3.25, 12.1, 12.1, 13.1],
        [4.2, 3.2, 3.2, 6.35, 6.35],
        color=INK,
        linewidth=1.2,
        linestyle="--",
        alpha=0
    )

    ax.plot(
        [1, 0.15, 0.15, 12.15, 12.15, 12.5],
        [7.6, 7.6, 2.9, 2.9, 5.1, 5.1],
        color=INK,
        linewidth=1.3,
        linestyle="--"
    )

    arrow(ax, (12.15, 5.1), (12.5, 5.1),
          dashed=True)

    ax.text(
        6.4, 2.9,
        "JSON-RPC: читання стану та подій контрактів",
        ha="center", va="center",
        fontsize=9,
        bbox=dict(facecolor="white", edgecolor="none")
    )

    ax.text(
        10, 1.65,
        "Модель ML v1.0.0: SHA-256 маніфесту "
        "зареєстровано в MLRegistry",
        ha="center", fontsize=11
    )

    ax.text(
        10, 0.9,
        "Зображення зберігаються, а ML-обчислення виконуються "
        "поза блокчейном; рішення та продажі "
        "фіксуються в блокчейні.",
        ha="center", fontsize=10
    )

    path = OUT / "01_component.png"

    fig.savefig(
        path, dpi=300,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close(fig)

    print("Created:", path)






def sequence_diagram():

    fig, ax = plt.subplots(figsize=(19, 17))

    participants = [
        "Автор",
        "Покупець",
        "Web UI",
        "MetaMask",
        "FastAPI",
        "SQLite",
        "Oracle / ML",
        "MLRegistry",
        "ImageNFT",
        "Marketplace"
    ]

    positions = {
        name: 1.3 + i * 2.3
        for i, name in enumerate(participants)
    }

    ax.set_xlim(0, 23.3)
    ax.set_ylim(40, 0)
    ax.axis("off")

    ax.text(
        11.65, 0.6,
        "Діаграма послідовності PhotoChain",
        ha="center",
        fontsize=19,
        fontweight="bold"
    )

    for name, x in positions.items():

        color = BLUE

        if name in ["FastAPI", "Oracle / ML"]:
            color = GREEN

        elif name in [
            "SQLite", "MLRegistry",
            "ImageNFT", "Marketplace"
        ]:
            color = YELLOW

        ax.add_patch(FancyBboxPatch(
            (x-1.05, 1.4), 2.1, 1.1,
            boxstyle="round,pad=0.03",
            facecolor=color,
            edgecolor=INK,
            linewidth=1.2
        ))

        ax.text(
            x, 1.95, name,
            ha="center", va="center",
            fontsize=10,
            fontweight="bold"
        )

        ax.plot(
            [x, x], [2.5, 38.8],
            color="#8996A5",
            linestyle="--",
            linewidth=0.9
        )

    def message(source, target, y, label,
                response=False):

        x1 = positions[source]
        x2 = positions[target]

        ax.annotate(
            "",
            xy=(x2, y),
            xytext=(x1, y),
            arrowprops={
                "arrowstyle": "->",
                "color": INK,
                "lw": 1.25,
                "linestyle": "--" if response else "-"
            }
        )

        ax.text(
            (x1+x2)/2, y-0.18,
            label,
            ha="center",
            va="bottom",
            fontsize=8.5,
            bbox=dict(
                facecolor="white",
                edgecolor="none",
                pad=0.7
            )
        )

    def section(y, label):

        ax.add_patch(Rectangle(
            (0.25, y-0.32), 22.8, 0.64,
            facecolor="#E8EDF4",
            edgecolor="none",
            zorder=2
        ))

        ax.text(
            0.5, y, label,
            va="center",
            fontsize=11,
            fontweight="bold",
            zorder=3
        )

    section(3.2, "1. Завантаження зображення")

    message("Автор", "Web UI", 4.2,
            "Вибір фотографії")

    message("Web UI", "FastAPI", 5.2,
            "POST /api/images")

    message("FastAPI", "SQLite", 6.2,
            "Збереження файлу та SHA-256")

    message("FastAPI", "Web UI", 7.2,
            "imageHash", True)

    section(8.2, "2. ML-аналіз та запис рішення")

    message("Web UI", "MetaMask", 9.2,
            "Підпис запиту")

    message("MetaMask", "MLRegistry", 10.2,
            "requestAnalysis(imageHash)")

    message("MLRegistry", "Oracle / ML", 11.2,
            "Зчитана подія AnalysisRequested", True)

    message("Oracle / ML", "SQLite", 12.2,
            "Читання зображення")

    message("SQLite", "Oracle / ML", 13.2,
            "Байти зображення", True)

    ax.text(
        positions["Oracle / ML"]-0.15,
        14.1,
        "SHA-256, CNN, Random Forest",
        ha="right",
        fontsize=9,
        bbox=dict(
            facecolor=PURPLE,
            edgecolor=INK,
            boxstyle="round,pad=0.3"
        )
    )

    message("Oracle / ML", "MLRegistry", 15.2,
            "submitDecision(requestId, modelId, hash, ...)")

    message("Web UI", "FastAPI", 16.2,
            "Перевірка запиту та рішення")

    message("FastAPI", "MLRegistry", 17.2,
            "Читання ML-рішення")

    message("FastAPI", "Web UI", 18.2,
            "Категорія, теги, якість, confidence", True)

    section(19.2, "3. Створення NFT та оголошення")

    message("Web UI", "MetaMask", 20.2,
            "Підпис mint")

    message("MetaMask", "ImageNFT", 21.2,
            "mint(imageHash, decisionId, uri)")

    message("ImageNFT", "MLRegistry", 22.2,
            "getDecision(decisionId)")

    message("MLRegistry", "ImageNFT", 23.2,
            "Перевірене рішення", True)

    message("Web UI", "MetaMask", 24.2,
            "Підпис approve та createListing")

    message("MetaMask", "ImageNFT", 25.2,
            "approve(Marketplace, tokenId)")

    message("MetaMask", "Marketplace", 26.2,
            "createListing(tokenId, price, expiresAt)")

    message("Marketplace", "ImageNFT", 27.2,
            "Передавання NFT в escrow")

    section(28.2, "4. Пошук та придбання NFT")

    message("Покупець", "Web UI", 29.2,
            "Пошук за тегами")

    message("Web UI", "FastAPI", 30.2,
            "GET /api/listings")

    message("FastAPI", "Marketplace", 31.2,
            "Читання активних оголошень")

    message("FastAPI", "Web UI", 32.2,
            "Результати пошуку", True)

    message("Web UI", "MetaMask", 33.2,
            "Підпис покупки")

    message("MetaMask", "Marketplace", 34.2,
            "buy(listingId), value = price")

    message("Marketplace", "ImageNFT", 35.2,
            "Передавання NFT покупцю")

    ax.text(
        positions["Marketplace"]-0.2,
        36.1,
        "Нарахування: продавцю 95%, платформі 5%",
        ha="right",
        fontsize=9,
        bbox=dict(
            facecolor=GREEN,
            edgecolor=INK,
            boxstyle="round,pad=0.3"
        )
    )

    message("Marketplace", "MetaMask", 37.2,
            "Підтвердження транзакції / ListingSold", True)

    ax.text(
        11.65, 39.4,
        "Приклад комісії: 5%. "
        "Нараховані кошти виводяться окремою транзакцією withdraw.",
        ha="center",
        fontsize=10
    )

    path = OUT / "02_sequence.png"

    fig.savefig(
        path,
        dpi=300,
        bbox_inches="tight",
        facecolor="white"
    )

    plt.close(fig)

    print("Created:", path)



if __name__ == "__main__":
    component_diagram()
    sequence_diagram()
