// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import "@openzeppelin/contracts/token/ERC721/extensions/ERC721URIStorage.sol";
import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";
import "@openzeppelin/contracts/utils/ReentrancyGuard.sol";
import "./MLRegistry.sol";

/// @title PhotoChain image NFT collection
/// @notice Creates NFTs linked to registered ML decisions.
contract ImageNFT is
    ERC721URIStorage,
    AccessControl,
    Pausable,
    ReentrancyGuard
{
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");

    MLRegistry public immutable registry;

    uint256 public nextTokenId = 1;

    mapping(uint256 => bytes32) private imageHashes;
    mapping(uint256 => uint256) public decisionIds;
    mapping(bytes32 => bool) public usedImageHashes;

    error InvalidAddress();
    error InvalidDecision();
    error ImageAlreadyMinted();
    error UnauthorizedAuthor();
    error InvalidURI();

    event ImageMinted(
        uint256 indexed tokenId,
        address indexed author,
        bytes32 indexed imageHash,
        uint256 decisionId
    );

    /// @notice Initializes the collection and registry reference.
    constructor(
        address admin,
        address registryAddress
    ) ERC721("PhotoChain Images", "PHOTO") {
        if (
            admin == address(0) ||
            registryAddress == address(0) ||
            registryAddress.code.length == 0
        ) {
            revert InvalidAddress();
        }

        registry = MLRegistry(registryAddress);

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
    }

    /// @notice Mints an NFT using a registered ML decision.
    /// @param imageHash SHA-256 hash of the original image.
    /// @param decisionId Registered analysis decision identifier.
    /// @param uri URI of the off-chain metadata.
    /// @return tokenId Identifier of the newly minted NFT.
    function mint(
        bytes32 imageHash,
        uint256 decisionId,
        string calldata uri
    )
        external
        whenNotPaused
        nonReentrant
        returns (uint256 tokenId)
    {
        if (imageHash == bytes32(0)) {
            revert InvalidDecision();
        }

        if (usedImageHashes[imageHash]) {
            revert ImageAlreadyMinted();
        }

        if (
            bytes(uri).length == 0 ||
            bytes(uri).length > 512
        ) {
            revert InvalidURI();
        }

        MLRegistry.Decision memory decision;

        try registry.getDecision(decisionId)
            returns (MLRegistry.Decision memory result)
        {
            decision = result;
        } catch {
            revert InvalidDecision();
        }

        if (decision.imageHash != imageHash) {
            revert InvalidDecision();
        }

        if (decision.author != msg.sender) {
            revert UnauthorizedAuthor();
        }

        tokenId = nextTokenId++;

        usedImageHashes[imageHash] = true;
        imageHashes[tokenId] = imageHash;
        decisionIds[tokenId] = decisionId;

        _safeMint(msg.sender, tokenId);
        _setTokenURI(tokenId, uri);

        emit ImageMinted(
            tokenId,
            msg.sender,
            imageHash,
            decisionId
        );
    }

    /// @notice Returns the original image hash of an NFT.
    function getImageHash(
        uint256 tokenId
    ) external view returns (bytes32) {
        _requireOwned(tokenId);

        return imageHashes[tokenId];
    }

    /// @notice Suspends the creation of new image NFTs.
    function pause() external onlyRole(PAUSER_ROLE) {
        _pause();
    }

    /// @notice Restores NFT minting.
    function unpause() external onlyRole(PAUSER_ROLE) {
        _unpause();
    }

    /// @notice Reports supported ERC interfaces.
    function supportsInterface(
        bytes4 interfaceId
    )
        public
        view
        override(ERC721URIStorage, AccessControl)
        returns (bool)
    {
        return super.supportsInterface(interfaceId);
    }
}