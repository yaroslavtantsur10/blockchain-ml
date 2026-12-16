// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import "@openzeppelin/contracts/utils/math/Math.sol";
import "./ImageNFT.sol";

/// @title PhotoChain marketplace
/// @notice Manages NFT listings, sales and payment distribution.
contract Marketplace is AccessControl, Pausable, ReentrancyGuard {
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");

    uint16 public constant MAX_FEE_BPS = 1000;
    uint256 public constant BPS_DENOMINATOR = 10000;

    enum State {
        None,
        Active,
        Sold,
        Cancelled,
        Expired
    }

    struct Listing {
        uint256 tokenId;
        uint256 price;
        address seller;
        uint64 expiresAt;
        uint16 feeSnapshot;
        State state;
    }

    ImageNFT public immutable nft;
    address public immutable platformWallet;

    uint16 public feeBps = 500;
    uint256 public nextListingId = 1;

    mapping(uint256 => Listing) public listings;
    mapping(uint256 => uint256) public activeListingByToken;
    mapping(address => uint256) public balances;

    error InvalidAddress();
    error InvalidPrice();
    error InvalidExpiration();
    error InvalidFee();
    error NotTokenOwner();
    error NotSeller();
    error ListingNotActive();
    error ListingAlreadyExists();
    error ListingExpiredError();
    error ListingNotExpired();
    error IncorrectPayment();
    error SelfPurchase();
    error NothingToWithdraw();
    error TransferFailed();

    event ListingCreated(
        uint256 indexed listingId,
        uint256 indexed tokenId,
        address indexed seller,
        uint256 price,
        uint64 expiresAt,
        uint16 feeSnapshot
    );

    event ListingSold(
        uint256 indexed listingId,
        uint256 indexed tokenId,
        address indexed buyer,
        uint256 price,
        uint256 sellerAmount,
        uint256 platformFee
    );

    event ListingCancelled(uint256 indexed listingId);
    event ListingExpired(uint256 indexed listingId);

    event FundsWithdrawn(
        address indexed account,
        uint256 amount
    );

    event FeeUpdated(
        uint16 oldFee,
        uint16 newFee
    );

    /// @notice Initializes marketplace configuration.
    constructor(
        address admin,
        address nftAddress,
        address platform
    ) {
        if (
            admin == address(0) ||
            nftAddress == address(0) ||
            platform == address(0) ||
            nftAddress.code.length == 0
        ) {
            revert InvalidAddress();
        }

        nft = ImageNFT(nftAddress);
        platformWallet = platform;

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
    }

    /// @notice Creates a listing and transfers NFT into escrow.
    /// @dev The seller must approve this marketplace first.
    function createListing(
        uint256 tokenId,
        uint256 price,
        uint64 expiresAt
    )
        external
        whenNotPaused
        nonReentrant
        returns (uint256 listingId)
    {
        if (price == 0) {
            revert InvalidPrice();
        }

        if (expiresAt <= block.timestamp) {
            revert InvalidExpiration();
        }

        if (activeListingByToken[tokenId] != 0) {
            revert ListingAlreadyExists();
        }

        if (nft.ownerOf(tokenId) != msg.sender) {
            revert NotTokenOwner();
        }

        listingId = nextListingId++;

        listings[listingId] = Listing({
            tokenId: tokenId,
            price: price,
            seller: msg.sender,
            expiresAt: expiresAt,
            feeSnapshot: feeBps,
            state: State.Active
        });

        activeListingByToken[tokenId] = listingId;

        nft.transferFrom(
            msg.sender,
            address(this),
            tokenId
        );

        emit ListingCreated(
            listingId,
            tokenId,
            msg.sender,
            price,
            expiresAt,
            feeBps
        );
    }

    /// @notice Purchases an active NFT at its listed price.
    /// @dev Credits internal balances before transferring NFT.
    function buy(
        uint256 listingId
    )
        external
        payable
        whenNotPaused
        nonReentrant
    {
        Listing storage listing = listings[listingId];

        if (listing.state != State.Active) {
            revert ListingNotActive();
        }

        if (block.timestamp >= listing.expiresAt) {
            revert ListingExpiredError();
        }

        if (msg.sender == listing.seller) {
            revert SelfPurchase();
        }

        if (msg.value != listing.price) {
            revert IncorrectPayment();
        }

        uint256 platformFee = Math.mulDiv(
            listing.price,
            listing.feeSnapshot,
            BPS_DENOMINATOR
        );

        uint256 sellerAmount =
            listing.price - platformFee;

        listing.state = State.Sold;

        delete activeListingByToken[listing.tokenId];

        balances[listing.seller] += sellerAmount;
        balances[platformWallet] += platformFee;

        nft.safeTransferFrom(
            address(this),
            msg.sender,
            listing.tokenId
        );

        emit ListingSold(
            listingId,
            listing.tokenId,
            msg.sender,
            listing.price,
            sellerAmount,
            platformFee
        );
    }

    /// @notice Cancels a listing and returns its NFT.
    /// @dev Remains available while the marketplace is paused.
    function cancelListing(
        uint256 listingId
    ) external nonReentrant {
        Listing storage listing = listings[listingId];

        if (listing.state != State.Active) {
            revert ListingNotActive();
        }

        if (listing.seller != msg.sender) {
            revert NotSeller();
        }

        if (block.timestamp >= listing.expiresAt) {
            revert ListingExpiredError();
        }

        listing.state = State.Cancelled;

        delete activeListingByToken[listing.tokenId];

        nft.transferFrom(
            address(this),
            listing.seller,
            listing.tokenId
        );

        emit ListingCancelled(listingId);
    }

    /// @notice Closes an expired listing and returns its NFT.
    /// @dev Anyone may close an expired listing.
    function expireListing(
        uint256 listingId
    ) external nonReentrant {
        Listing storage listing = listings[listingId];

        if (listing.state != State.Active) {
            revert ListingNotActive();
        }

        if (block.timestamp < listing.expiresAt) {
            revert ListingNotExpired();
        }

        listing.state = State.Expired;

        delete activeListingByToken[listing.tokenId];

        nft.transferFrom(
            address(this),
            listing.seller,
            listing.tokenId
        );

        emit ListingExpired(listingId);
    }

    /// @notice Withdraws the caller's accumulated proceeds.
    /// @dev Uses checks-effects-interactions and reentrancy guard.
    function withdraw() external nonReentrant {
        uint256 amount = balances[msg.sender];

        if (amount == 0) {
            revert NothingToWithdraw();
        }

        balances[msg.sender] = 0;

        (bool success, ) =
            payable(msg.sender).call{value: amount}("");

        if (!success) {
            revert TransferFailed();
        }

        emit FundsWithdrawn(msg.sender, amount);
    }

    /// @notice Changes the fee for future listings only.
    function setFee(
        uint16 newFee
    ) external onlyRole(DEFAULT_ADMIN_ROLE) {
        if (newFee > MAX_FEE_BPS) {
            revert InvalidFee();
        }

        uint16 oldFee = feeBps;

        feeBps = newFee;

        emit FeeUpdated(oldFee, newFee);
    }

    /// @notice Suspends new listings and purchases.
    function pause() external onlyRole(PAUSER_ROLE) {
        _pause();
    }

    /// @notice Restores listing and purchase operations.
    function unpause() external onlyRole(PAUSER_ROLE) {
        _unpause();
    }
}