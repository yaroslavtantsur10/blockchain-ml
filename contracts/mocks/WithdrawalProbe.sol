// SPDX-License-Identifier: MIT
pragma solidity ^0.8.28;

import "../Marketplace.sol";

contract WithdrawalProbe {
    Marketplace public market;

    bool public rejectPayment;
    bool public attemptReentry;
    bool public reentryBlocked;

    function configure(
        address marketAddress,
        bool reject,
        bool reenter
    ) external {
        market = Marketplace(marketAddress);
        rejectPayment = reject;
        attemptReentry = reenter;
        reentryBlocked = false;
    }

    function withdrawFunds() external {
        market.withdraw();
    }

    receive() external payable {
        if (rejectPayment) {
            revert("Payment rejected");
        }

        if (attemptReentry) {
            try market.withdraw() {
                reentryBlocked = false;
            } catch {
                reentryBlocked = true;
            }
        }
    }
}