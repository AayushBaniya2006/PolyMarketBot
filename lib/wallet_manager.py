"""
Wallet manager for Polymarket trading on Polygon mainnet.

Handles wallet connection, balance queries, and one-time contract approvals
required before the bot can trade conditional tokens.
"""

import os
import logging

from web3 import Web3
from web3.middleware import ExtraDataToPOAMiddleware

from lib.contracts import (
    POLYGON_CHAIN_ID,
    USDC_ADDRESS,
    USDC_DECIMALS,
    CTF_ADDRESS,
    CTF_EXCHANGE_ADDRESS,
    NEG_RISK_EXCHANGE_ADDRESS,
    USDC_ABI,
    CTF_ABI,
    CTF_EXCHANGE_ABI,
    NEG_RISK_EXCHANGE_ABI,
)

logger = logging.getLogger(__name__)

MAX_UINT256 = 2**256 - 1


class WalletManager:
    """Manage a trading wallet on Polygon for Polymarket."""

    def __init__(
        self,
        private_key: str | None = None,
        rpc_url: str | None = None,
    ):
        self.private_key = private_key or os.environ.get("POLYCLAW_PRIVATE_KEY")
        self.rpc_url = rpc_url or os.environ.get("CHAINSTACK_NODE")

        if not self.private_key:
            raise ValueError("Private key not provided and POLYCLAW_PRIVATE_KEY not set")
        if not self.rpc_url:
            raise ValueError("RPC URL not provided and CHAINSTACK_NODE not set")

        # Connect to Polygon
        self.w3 = Web3(Web3.HTTPProvider(self.rpc_url))
        self.w3.middleware_onion.inject(ExtraDataToPOAMiddleware, layer=0)

        if not self.w3.is_connected():
            raise ConnectionError(f"Failed to connect to RPC: {self.rpc_url}")

        chain_id = self.w3.eth.chain_id
        if chain_id != POLYGON_CHAIN_ID:
            raise ValueError(
                f"Expected Polygon chain ID {POLYGON_CHAIN_ID}, got {chain_id}"
            )

        # Derive account from private key
        self.account = self.w3.eth.account.from_key(self.private_key)
        self.address = self.account.address

        # Instantiate contract objects
        self.usdc = self.w3.eth.contract(
            address=Web3.to_checksum_address(USDC_ADDRESS), abi=USDC_ABI
        )
        self.ctf = self.w3.eth.contract(
            address=Web3.to_checksum_address(CTF_ADDRESS), abi=CTF_ABI
        )
        self.ctf_exchange = self.w3.eth.contract(
            address=Web3.to_checksum_address(CTF_EXCHANGE_ADDRESS),
            abi=CTF_EXCHANGE_ABI,
        )
        self.neg_risk_exchange = self.w3.eth.contract(
            address=Web3.to_checksum_address(NEG_RISK_EXCHANGE_ADDRESS),
            abi=NEG_RISK_EXCHANGE_ABI,
        )

        logger.info("WalletManager initialised for %s", self.address)

    # ------------------------------------------------------------------
    # Balance queries
    # ------------------------------------------------------------------

    def get_address(self) -> str:
        """Return the wallet address derived from the private key."""
        return self.address

    def get_pol_balance(self) -> float:
        """Return native POL (ex-MATIC) balance in human-readable units."""
        balance_wei = self.w3.eth.get_balance(self.address)
        return float(Web3.from_wei(balance_wei, "ether"))

    def get_usdc_balance(self) -> float:
        """Return USDC.e balance in human-readable units (6 decimals)."""
        raw = self.usdc.functions.balanceOf(self.address).call()
        return raw / (10**USDC_DECIMALS)

    def get_ctf_token_balance(self, token_id: int) -> float:
        """Return the balance of a specific conditional token."""
        raw = self.ctf.functions.balanceOf(self.address, token_id).call()
        return raw / (10**USDC_DECIMALS)

    # ------------------------------------------------------------------
    # Approvals
    # ------------------------------------------------------------------

    def _send_tx(self, tx_func) -> str:
        """Build, sign, send a transaction and wait for the receipt.

        Args:
            tx_func: A contract function call (e.g. contract.functions.approve(...)).

        Returns:
            Transaction hash as a hex string.
        """
        tx = tx_func.build_transaction(
            {
                "from": self.address,
                "chainId": POLYGON_CHAIN_ID,
                "nonce": self.w3.eth.get_transaction_count(self.address),
                "gas": 250_000,
                "maxFeePerGas": self.w3.eth.gas_price * 2,
                "maxPriorityFeePerGas": self.w3.to_wei(30, "gwei"),
            }
        )
        signed = self.w3.eth.account.sign_transaction(tx, self.private_key)
        tx_hash = self.w3.eth.send_raw_transaction(signed.raw_transaction)
        receipt = self.w3.eth.wait_for_transaction_receipt(tx_hash, timeout=120)

        if receipt.status != 1:
            raise RuntimeError(f"Transaction reverted: {tx_hash.hex()}")

        logger.info("TX confirmed: %s (gas used: %d)", tx_hash.hex(), receipt.gasUsed)
        return tx_hash.hex()

    def approve_contracts(self) -> list[str]:
        """Send all required approval transactions for trading.

        Approvals:
            1. USDC.e -> CTF             (for splitting positions)
            2. USDC.e -> CTF Exchange     (for trading)
            3. USDC.e -> Neg Risk Exchange
            4. CTF    -> CTF Exchange     (setApprovalForAll)
            5. CTF    -> Neg Risk Exchange (setApprovalForAll)
            6. Neg Risk Exchange -> CTF Exchange (setApprovalForAll for neg risk adapter)

        Returns:
            List of transaction hashes.
        """
        tx_hashes: list[str] = []

        # 1. USDC.e -> CTF
        logger.info("Approving USDC.e spend by CTF...")
        h = self._send_tx(
            self.usdc.functions.approve(
                Web3.to_checksum_address(CTF_ADDRESS), MAX_UINT256
            )
        )
        tx_hashes.append(h)

        # 2. USDC.e -> CTF Exchange
        logger.info("Approving USDC.e spend by CTF Exchange...")
        h = self._send_tx(
            self.usdc.functions.approve(
                Web3.to_checksum_address(CTF_EXCHANGE_ADDRESS), MAX_UINT256
            )
        )
        tx_hashes.append(h)

        # 3. USDC.e -> Neg Risk Exchange
        logger.info("Approving USDC.e spend by Neg Risk Exchange...")
        h = self._send_tx(
            self.usdc.functions.approve(
                Web3.to_checksum_address(NEG_RISK_EXCHANGE_ADDRESS), MAX_UINT256
            )
        )
        tx_hashes.append(h)

        # 4. CTF -> CTF Exchange (ERC-1155 operator approval)
        logger.info("Setting CTF approval for CTF Exchange...")
        h = self._send_tx(
            self.ctf.functions.setApprovalForAll(
                Web3.to_checksum_address(CTF_EXCHANGE_ADDRESS), True
            )
        )
        tx_hashes.append(h)

        # 5. CTF -> Neg Risk Exchange (ERC-1155 operator approval)
        logger.info("Setting CTF approval for Neg Risk Exchange...")
        h = self._send_tx(
            self.ctf.functions.setApprovalForAll(
                Web3.to_checksum_address(NEG_RISK_EXCHANGE_ADDRESS), True
            )
        )
        tx_hashes.append(h)

        # 6. Neg Risk Exchange -> CTF Exchange (adapter approval)
        logger.info("Setting Neg Risk Exchange approval for CTF Exchange...")
        h = self._send_tx(
            self.neg_risk_exchange.functions.setApprovalForAll(
                Web3.to_checksum_address(CTF_EXCHANGE_ADDRESS), True
            )
        )
        tx_hashes.append(h)

        logger.info("All %d approvals confirmed.", len(tx_hashes))
        return tx_hashes

    def check_approvals(self) -> dict:
        """Check whether all required approvals are already in place.

        Returns:
            Dict mapping approval descriptions to their boolean status.
        """
        results = {}

        # USDC.e allowances (check if >= a large threshold)
        threshold = 10**18  # effectively unlimited

        usdc_ctf = self.usdc.functions.allowance(
            self.address, Web3.to_checksum_address(CTF_ADDRESS)
        ).call()
        results["usdc_to_ctf"] = usdc_ctf >= threshold

        usdc_exchange = self.usdc.functions.allowance(
            self.address, Web3.to_checksum_address(CTF_EXCHANGE_ADDRESS)
        ).call()
        results["usdc_to_ctf_exchange"] = usdc_exchange >= threshold

        usdc_neg_risk = self.usdc.functions.allowance(
            self.address, Web3.to_checksum_address(NEG_RISK_EXCHANGE_ADDRESS)
        ).call()
        results["usdc_to_neg_risk_exchange"] = usdc_neg_risk >= threshold

        # ERC-1155 operator approvals
        results["ctf_to_ctf_exchange"] = self.ctf.functions.isApprovedForAll(
            self.address, Web3.to_checksum_address(CTF_EXCHANGE_ADDRESS)
        ).call()

        results["ctf_to_neg_risk_exchange"] = self.ctf.functions.isApprovedForAll(
            self.address, Web3.to_checksum_address(NEG_RISK_EXCHANGE_ADDRESS)
        ).call()

        results["neg_risk_to_ctf_exchange"] = (
            self.neg_risk_exchange.functions.isApprovedForAll(
                self.address, Web3.to_checksum_address(CTF_EXCHANGE_ADDRESS)
            ).call()
        )

        all_approved = all(results.values())
        results["all_approved"] = all_approved

        if all_approved:
            logger.info("All approvals are set.")
        else:
            missing = [k for k, v in results.items() if not v and k != "all_approved"]
            logger.warning("Missing approvals: %s", missing)

        return results
