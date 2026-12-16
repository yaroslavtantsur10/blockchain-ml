// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import "@openzeppelin/contracts/access/AccessControl.sol";
import "@openzeppelin/contracts/utils/Pausable.sol";

/// @title PhotoChain ML decision registry
/// @notice Stores model versions and image analysis results.
contract MLRegistry is AccessControl, Pausable {
    bytes32 public constant PAUSER_ROLE = keccak256("PAUSER_ROLE");

    bytes32 public constant ORACLE_ROLE = keccak256("ORACLE_ROLE");

    struct Model {
        bytes32 modelHash;
        string version;
    }

    struct AnalysisRequest {
        address author;
        bytes32 imageHash;
        uint256 decisionId;
    }

    struct Decision {
        address author;
        uint8 quality;
        uint16 confidence;
        bytes32 imageHash;
        uint256 modelId;
        uint256 tagsMask;
    }

    uint256 public nextModelId = 1;
    uint256 public nextRequestId = 1;
    uint256 public nextDecisionId = 1;

    address public oracle;

    mapping(uint256 => Model) public models;
    mapping(uint256 => AnalysisRequest) public requests;
    mapping(uint256 => Decision) private decisions;
    mapping(bytes32 => bool) public registeredModelHashes;

    error InvalidAddress();
    error InvalidModel();
    error ModelAlreadyRegistered();
    error UnknownModel();
    error UnknownRequest();
    error UnknownDecision();
    error InvalidImageHash();
    error InvalidQuality();
    error InvalidConfidence();
    error InvalidTags();
    error DecisionAlreadyRecorded();
    error OracleRoleManagedSeparately();

    event ModelRegistered(
        uint256 indexed modelId,
        bytes32 indexed modelHash,
        string version
    );

    event AnalysisRequested(
        uint256 indexed requestId,
        address indexed author,
        bytes32 indexed imageHash
    );

    event DecisionRecorded(
        uint256 indexed decisionId,
        uint256 indexed requestId,
        uint256 indexed modelId,
        bytes32 imageHash,
        uint256 tagsMask,
        uint8 quality,
        uint16 confidence
    );

    event OracleChanged(
        address indexed oldOracle,
        address indexed newOracle
    );

    /// @notice Initializes administrator and oracle roles.
    constructor(address admin, address initialOracle) {
        if (admin == address(0) || initialOracle == address(0)) {
            revert InvalidAddress();
        }

        _grantRole(DEFAULT_ADMIN_ROLE, admin);
        _grantRole(PAUSER_ROLE, admin);
        _grantRole(ORACLE_ROLE, initialOracle);

        oracle = initialOracle;
        emit OracleChanged(address(0), initialOracle);
    }

    /// @notice Registers a new immutable model version.
    function registerModel(
        bytes32 modelHash,
        string calldata version
    )
        external
        onlyRole(DEFAULT_ADMIN_ROLE)
        whenNotPaused
        returns (uint256 modelId)
    {
        if (
            modelHash == bytes32(0) ||
            bytes(version).length == 0 ||
            bytes(version).length > 64
        ) {
            revert InvalidModel();
        }

        if (registeredModelHashes[modelHash]) {
            revert ModelAlreadyRegistered();
        }

        modelId = nextModelId++;

        models[modelId] = Model(modelHash, version);
        registeredModelHashes[modelHash] = true;

        emit ModelRegistered(modelId, modelHash, version);
    }

    /// @notice Creates an analysis request for an image hash.
    function requestAnalysis(
        bytes32 imageHash
    )
        external
        whenNotPaused
        returns (uint256 requestId)
    {
        if (imageHash == bytes32(0)) {
            revert InvalidImageHash();
        }

        requestId = nextRequestId++;

        requests[requestId] = AnalysisRequest(
            msg.sender,
            imageHash,
            0
        );

        emit AnalysisRequested(
            requestId,
            msg.sender,
            imageHash
        );
    }

    /// @notice Records an oracle decision for an existing request.
    /// @dev Bits 0-5 encode one category; bits 6-13 encode tags.
    function submitDecision(
        uint256 requestId,
        bytes32 imageHash,
        uint256 modelId,
        uint256 tagsMask,
        uint8 quality,
        uint16 confidence
    )
        external
        onlyRole(ORACLE_ROLE)
        whenNotPaused
        returns (uint256 decisionId)
    {
        AnalysisRequest storage request = requests[requestId];

        if (request.author == address(0)) {
            revert UnknownRequest();
        }

        if (request.decisionId != 0) {
            revert DecisionAlreadyRecorded();
        }

        if (request.imageHash != imageHash) {
            revert InvalidImageHash();
        }

        if (models[modelId].modelHash == bytes32(0)) {
            revert UnknownModel();
        }

        if (quality > 100) {
            revert InvalidQuality();
        }

        if (confidence > 10000) {
            revert InvalidConfidence();
        }

        uint256 category = tagsMask & 63;

        if (
            tagsMask >= 16384 ||
            category == 0 ||
            (category & (category - 1)) != 0
        ) {
            revert InvalidTags();
        }

        decisionId = nextDecisionId++;

        decisions[decisionId] = Decision({
            author: request.author,
            quality: quality,
            confidence: confidence,
            imageHash: imageHash,
            modelId: modelId,
            tagsMask: tagsMask
        });

        request.decisionId = decisionId;

        emit DecisionRecorded(
            decisionId,
            requestId,
            modelId,
            imageHash,
            tagsMask,
            quality,
            confidence
        );
    }

    /// @notice Returns an existing analysis decision.
    function getDecision(
        uint256 decisionId
    ) external view returns (Decision memory) {
        Decision memory decision = decisions[decisionId];

        if (decision.author == address(0)) {
            revert UnknownDecision();
        }

        return decision;
    }

    /// @notice Replaces the authorized oracle.
    function setOracle(
        address newOracle
    ) external onlyRole(DEFAULT_ADMIN_ROLE) {
        if (newOracle == address(0)) {
            revert InvalidAddress();
        }

        address oldOracle = oracle;

        _revokeRole(ORACLE_ROLE, oldOracle);
        _grantRole(ORACLE_ROLE, newOracle);

        oracle = newOracle;

        emit OracleChanged(oldOracle, newOracle);
    }

    /// @notice Grants non-oracle roles through AccessControl.
    function grantRole(
        bytes32 role,
        address account
    ) public override {
        if (role == ORACLE_ROLE) {
            revert OracleRoleManagedSeparately();
        }

        super.grantRole(role, account);
    }

    /// @notice Revokes non-oracle roles through AccessControl.
    function revokeRole(
        bytes32 role,
        address account
    ) public override {
        if (role == ORACLE_ROLE) {
            revert OracleRoleManagedSeparately();
        }

        super.revokeRole(role, account);
    }

    /// @notice Renounces non-oracle roles.
    function renounceRole(
        bytes32 role,
        address callerConfirmation
    ) public override {
        if (role == ORACLE_ROLE) {
            revert OracleRoleManagedSeparately();
        }

        super.renounceRole(role, callerConfirmation);
    }

    /// @notice Suspends new models, requests and decisions.
    function pause() external onlyRole(PAUSER_ROLE) {
        _pause();
    }

    /// @notice Restores registry operations.
    function unpause() external onlyRole(PAUSER_ROLE) {
        _unpause();
    }
}
