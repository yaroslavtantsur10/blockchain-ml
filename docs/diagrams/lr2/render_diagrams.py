from pathlib import Path
import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch, Rectangle

OUT = Path(__file__).resolve().parent

plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 10,
    "savefig.dpi": 300
})

BLUE = "#DCE9F5"
GREEN = "#E1F0E3"
GRAY = "#F2F3F5"
RED = "#F5E3E3"
INK = "#263746"


def canvas(width, height, xmax, ymax):
    fig, ax = plt.subplots(figsize=(width, height))
    ax.set_xlim(0, xmax)
    ax.set_ylim(0, ymax)
    ax.axis("off")
    return fig, ax


def save(fig, filename):
    fig.savefig(
        OUT / filename,
        dpi=300,
        bbox_inches="tight",
        pad_inches=0.25,
        facecolor="white"
    )
    plt.close(fig)
    print("Created:", filename)


def arrow(ax, start, end, label="", offset=(0, 0),
          dashed=False):
    ax.annotate(
        "",
        xy=end,
        xytext=start,
        arrowprops={
            "arrowstyle": "->",
            "color": INK,
            "lw": 1.4,
            "linestyle": "--" if dashed else "-"
        }
    )

    if label:
        x = (start[0] + end[0]) / 2 + offset[0]
        y = (start[1] + end[1]) / 2 + offset[1]

        ax.text(
            x, y, label,
            ha="center",
            va="center",
            fontsize=9,
            bbox=dict(
                facecolor="white",
                edgecolor="none",
                pad=1
            )
        )


def class_box(ax, x, y, w, name, bases,
              fields, methods):

    header = 1.25
    step = 0.34
    field_h = len(fields) * step + 0.4
    method_h = len(methods) * step + 0.4
    h = header + field_h + method_h

    ax.add_patch(Rectangle(
        (x, y-h), w, h,
        facecolor="white",
        edgecolor=INK,
        linewidth=1.3
    ))

    ax.add_patch(Rectangle(
        (x, y-header), w, header,
        facecolor=BLUE,
        edgecolor=INK
    ))

    ax.text(
        x+w/2, y-0.25,
        name,
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold"
    )

    ax.text(
        x+w/2, y-0.79,
        bases,
        ha="center",
        va="center",
        fontsize=8
    )

    for i, line in enumerate(fields):
        ax.text(
            x+0.15,
            y-header-0.25-i*step,
            line,
            fontsize=8.5,
            va="center"
        )

    boundary = y-header-field_h

    ax.plot(
        [x, x+w],
        [boundary, boundary],
        color=INK,
        linewidth=1
    )

    for i, line in enumerate(methods):
        ax.text(
            x+0.15,
            boundary-0.25-i*step,
            line,
            fontsize=8.5,
            va="center"
        )


def class_diagram():
    fig, ax = canvas(17, 9, 21, 11)

    class_box(
        ax, 0.3, 10.5, 6.1,
        "MLRegistry",
        "AccessControl, Pausable",
        [
            "+ oracle: address",
            "+ models: mapping",
            "+ requests: mapping",
            "- decisions: mapping",
            "+ registeredModelHashes: mapping",
            "+ nextModelId: uint256",
            "+ nextRequestId: uint256",
            "+ nextDecisionId: uint256"
        ],
        [
            "+ registerModel(hash, version)",
            "+ requestAnalysis(imageHash)",
            "+ submitDecision(requestId, hash,",
            "    modelId, tagsMask, quality, confidence)",
            "+ getDecision(decisionId)",
            "+ setOracle(newOracle)",
            "+ grantRole / revokeRole / renounceRole",
            "+ pause() / unpause()"
        ]
    )

    class_box(
        ax, 7.5, 10.5, 6.0,
        "ImageNFT",
        "ERC721URIStorage, AccessControl,\nPausable, ReentrancyGuard",
        [

            "+ registry: MLRegistry",
            "+ nextTokenId: uint256",
            "- imageHashes: mapping",
            "+ decisionIds: mapping",
            "+ usedImageHashes: mapping"
        ],
        [
            "+ mint(imageHash, decisionId, uri)",
            "+ getImageHash(tokenId)",
            "+ ownerOf(tokenId)",
            "+ approve(to, tokenId)",
            "+ transferFrom(from, to, tokenId)",
            "+ safeTransferFrom(...)",
            "+ supportsInterface(interfaceId)",
            "+ pause() / unpause()"
        ]
    )

    class_box(
        ax, 14.6, 10.5, 6.1,
        "Marketplace",
        "AccessControl, Pausable, ReentrancyGuard",
        [
            "+ nft: ImageNFT",
            "+ platformWallet: address",
            "+ feeBps: uint16 = 500",
            "+ MAX_FEE_BPS = 1000",
            "+ nextListingId: uint256",
            "+ listings: mapping",
            "+ activeListingByToken: mapping",
            "+ balances: mapping"
        ],
        [
            "+ createListing(tokenId, price, expiresAt)",
            "+ buy(listingId): payable",
            "+ cancelListing(listingId)",
            "+ expireListing(listingId)",
            "+ withdraw()",
            "+ setFee(newFee)",
            "+ pause() / unpause()"
        ]
    )

    arrow(ax, (7.5, 8.6), (6.4, 8.6))
    arrow(ax, (14.6, 8.6), (13.5, 8.6))

    ax.text(
        10.5, 2.3,
        "ImageNFT -> MLRegistry: getDecision()",
        ha="center", fontsize=11
    )

    ax.text(
        10.5, 1.7,
        "Marketplace -> ImageNFT: ownerOf(), transferFrom(), safeTransferFrom()",
        ha="center", fontsize=11
    )

    ax.text(
        10.5, 0.8,
        "DEFAULT_ADMIN_ROLE | ORACLE_ROLE (MLRegistry) | PAUSER_ROLE",
        ha="center", fontsize=10,
        color=INK
    )

    save(fig, "01_class.png")


def state_box(ax, x, y, label, color):
    w, h = 2.5, 0.9

    ax.add_patch(FancyBboxPatch(
        (x-w/2, y-h/2),
        w, h,
        boxstyle="round,pad=0.08",
        facecolor=color,
        edgecolor=INK,
        linewidth=1.5
    ))

    ax.text(
        x, y, label,
        ha="center",
        va="center",
        fontsize=12,
        fontweight="bold"
    )


def state_diagram():
    fig, ax = canvas(12, 8, 14, 10)

    state_box(ax, 7, 9, "None", GRAY)
    state_box(ax, 7, 6.4, "Active", BLUE)

    state_box(ax, 2.2, 2.7, "Sold", GREEN)
    state_box(ax, 7, 2.7, "Cancelled", GRAY)
    state_box(ax, 11.8, 2.7, "Expired", RED)

    arrow(
        ax, (7, 8.5), (7, 6.9),
        "createListing()\nowner, approval, price > 0\nexpiresAt > now; not paused",
        (2.1, 0)
    )

    arrow(
        ax, (5.7, 6.1), (2.2, 3.2),
        "buy()\nnow < expiresAt\nexact payment\nbuyer != seller\nnot paused",
        (-0.9, 0.15)
    )

    arrow(
        ax, (7, 5.9), (7, 3.2),
        "cancelListing()\nseller only\nnow < expiresAt",
        (0.0, 0.1)
    )

    arrow(
        ax, (8.3, 6.1), (11.8, 3.2),
        "expireListing()\nnow >= expiresAt\nany caller",
        (0.9, 0.15)
    )

    ax.text(
        2.2, 1.35,
        "NFT -> buyer\nCredits: seller + platform",
        ha="center", fontsize=10
    )

    ax.text(
        7, 1.35,
        "NFT -> seller",
        ha="center", fontsize=10
    )

    ax.text(
        11.8, 1.35,
        "NFT -> seller",
        ha="center", fontsize=10
    )

    ax.text(
        7, 0.65,
        "Terminal states: a new listing requires a new listingId.\n"
        "Cancellation, expiration and withdrawal remain available during pause.",
        ha="center", fontsize=10,
        color=INK
    )

    save(fig, "02_state.png")


def sequence_diagram():
    fig, ax = canvas(16, 11, 16, 16)

    names = [
        "Author",
        "Oracle / Admin",
        "MLRegistry",
        "ImageNFT",
        "Marketplace",
        "Buyer",
        "Platform"
    ]

    xs = [1.1, 3.4, 5.7, 8, 10.3, 12.6, 14.9]

    for x, name in zip(xs, names):
        ax.add_patch(Rectangle(
            (x-0.95, 14.9), 1.9, 0.7,
            facecolor=BLUE,
            edgecolor=INK
        ))

        ax.text(
            x, 15.25, name,
            ha="center",
            va="center",
            fontsize=10,
            fontweight="bold"
        )

        ax.plot(
            [x, x], [14.9, 0.7],
            linestyle="--",
            color="#8B959E",
            linewidth=0.9
        )

    def message(src, dst, y, label, dashed=False):
        arrow(
            ax,
            (xs[src], y),
            (xs[dst], y),
            label,
            (0, 0.22),
            dashed=dashed
        )

    message(1, 2, 14.2, "1. registerModel(hash, stub-1.0.0)")
    message(0, 2, 13.3, "2. requestAnalysis(imageHash)")
    message(1, 2, 12.4, "3. submitDecision(tags, quality, confidence)")
    message(0, 3, 11.5, "4. mint(imageHash, decisionId, uri)")
    message(3, 2, 10.7, "getDecision()")
    message(2, 3, 9.9, "Decision", True)
    message(3, 0, 9.1, "NFT minted", True)
    message(0, 3, 8.3, "5. approve(Marketplace, tokenId)")
    message(0, 4, 7.5, "6. createListing(tokenId, price, expiresAt)")
    message(4, 3, 6.7, "transferFrom(author, escrow)")
    message(5, 4, 5.9, "7. buy(listingId), 0.001 ETH")

    ax.text(
        xs[4], 5.25,
        "Sold; credit seller 95%, platform 5%",
        ha="center",
        fontsize=9,
        bbox=dict(
            facecolor=GREEN,
            edgecolor=INK,
            pad=4
        )
    )

    message(4, 3, 4.5, "safeTransferFrom(escrow, buyer)")
    message(3, 5, 3.7, "NFT ownership transferred", True)
    message(0, 4, 2.9, "8. withdraw()")
    message(4, 0, 2.2, "0.00095 ETH", True)
    message(6, 4, 1.5, "9. withdraw()")
    message(4, 6, 0.8, "0.00005 ETH", True)

    save(fig, "03_sequence.png")


if __name__ == "__main__":
    class_diagram()
    state_diagram()
    sequence_diagram()
    print("ALL LR2 UML DIAGRAMS CREATED")