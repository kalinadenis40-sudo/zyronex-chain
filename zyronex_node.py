#!/usr/bin/env python3
import hashlib
import json
import os
import random
import time
from dataclasses import dataclass, asdict
from typing import List, Dict

CHAIN_VERSION = "0.1"
COIN_NAME = "ZYRONEX"
COIN_TICKER = "ZYX"

MAX_SUPPLY = 100_000_000  # 100M ZYX
BLOCK_REWARD = 10         # базовая награда за блок до исчерпания эмиссии
MIN_STAKE = 100           # минимум монет для участия в стейкинге
INFLATION_AFTER_MAX = 0.005  # 0.5% в год после достижения MAX_SUPPLY
BURN_FEE_RATE = 0.01      # 1% комиссии сжигается

@dataclass
class Transaction:
    from_addr: str
    to_addr: str
    amount: float
    fee: float
    timestamp: float

    def to_dict(self):
        return asdict(self)

@dataclass
class Block:
    index: int
    timestamp: float
    previous_hash: str
    validator: str
    reward: float
    burn_amount: float
    total_supply: float
    transactions: List[Transaction]
    nonce: int = 0

    def to_dict(self):
        return {
            "index": self.index,
            "timestamp": self.timestamp,
            "previous_hash": self.previous_hash,
            "validator": self.validator,
            "reward": self.reward,
            "burn_amount": self.burn_amount,
            "total_supply": self.total_supply,
            "transactions": [t.to_dict() for t in self.transactions],
            "nonce": self.nonce,
        }

    def hash(self) -> str:
        block_string = json.dumps(self.to_dict(), sort_keys=True).encode()
        return hashlib.sha256(block_string).hexdigest()

class Wallet:
    def __init__(self, address: str):
        self.address = address

class ZyronexChain:
    def __init__(self):
        self.chain: List[Block] = []
        self.pending_transactions: List[Transaction] = []
        self.balances: Dict[str, float] = {}
        self.total_supply: float = 0.0
        self.stakes: Dict[str, float] = {}  # адрес -> сколько застейкано

        self._create_genesis_block()

    def _create_genesis_block(self):
        genesis_tx = Transaction(
            from_addr="network",
            to_addr="foundation",
            amount=1_000_000,
            fee=0,
            timestamp=time.time(),
        )
        self.balances["foundation"] = 1_000_000
        self.total_supply = 1_000_000

        genesis_block = Block(
            index=0,
            timestamp=time.time(),
            previous_hash="0" * 64,
            validator="network",
            reward=0,
            burn_amount=0,
            total_supply=self.total_supply,
            transactions=[genesis_tx],
            nonce=0,
        )
        self.chain.append(genesis_block)

    @property
    def last_block(self) -> Block:
        return self.chain[-1]

    def create_wallet(self) -> Wallet:
        # простой «адрес» — случайная строка. В реальности тут должны быть ключи.
        address = hashlib.sha256(os.urandom(32)).hexdigest()[:40]
        if address not in self.balances:
            self.balances[address] = 0.0
        return Wallet(address)

    def get_balance(self, address: str) -> float:
        return self.balances.get(address, 0.0)

    def stake(self, address: str, amount: float):
        if self.get_balance(address) < amount:
            raise ValueError("Недостаточно средств для стейкинга")
        if amount < MIN_STAKE:
            raise ValueError(f"Минимальный стейкинг: {MIN_STAKE} {COIN_TICKER}")
        self.balances[address] -= amount
        self.stakes[address] = self.stakes.get(address, 0.0) + amount

    def unstake(self, address: str, amount: float):
        if self.stakes.get(address, 0.0) < amount:
            raise ValueError("Недостаточно застейкано")
        self.stakes[address] -= amount
        self.balances[address] = self.balances.get(address, 0.0) + amount

    def add_transaction(self, from_addr: str, to_addr: str, amount: float, fee: float):
        if self.get_balance(from_addr) < amount + fee:
            raise ValueError("Недостаточно средств")
        tx = Transaction(
            from_addr=from_addr,
            to_addr=to_addr,
            amount=amount,
            fee=fee,
            timestamp=time.time(),
        )
        self.pending_transactions.append(tx)

    def _select_validator(self) -> str:
        # выбор валидатора по доле стейка (чем больше стейк, тем выше шанс)
        total_stake = sum(self.stakes.values())
        if total_stake == 0:
            return "network"
        r = random.uniform(0, total_stake)
        cumulative = 0.0
        for addr, stake in self.stakes.items():
            cumulative += stake
            if r <= cumulative:
                return addr
        return "network"

    def _calculate_block_reward(self) -> float:
        if self.total_supply < MAX_SUPPLY:
            return min(BLOCK_REWARD, MAX_SUPPLY - self.total_supply)
        # после MAX_SUPPLY — инфляция 0.5% в год
        yearly_reward = self.total_supply * INFLATION_AFTER_MAX
        # делим год примерно на 525600 блоков (по одному в минуту)
        return yearly_reward / 525_600

    def forge_block(self):
        validator = self._select_validator()
        prev_hash = self.last_block.hash()
        reward = self._calculate_block_reward()

        # комиссии
        total_fees = sum(tx.fee for tx in self.pending_transactions)
        burn_amount = total_fees * BURN_FEE_RATE
        fees_to_validator = total_fees - burn_amount

        # обновляем балансы по транзакциям
        for tx in self.pending_transactions:
            self.balances[tx.from_addr] -= (tx.amount + tx.fee)
            self.balances[tx.to_addr] = self.balances.get(tx.to_addr, 0.0) + tx.amount

        # награда и комиссии валидатору
        if validator != "network":
            self.balances[validator] = self.balances.get(validator, 0.0) + reward + fees_to_validator

        self.total_supply += reward - burn_amount

        block = Block(
            index=len(self.chain),
            timestamp=time.time(),
            previous_hash=prev_hash,
            validator=validator,
            reward=reward,
            burn_amount=burn_amount,
            total_supply=self.total_supply,
            transactions=self.pending_transactions.copy(),
            nonce=random.randint(0, 1_000_000_000),
        )
        self.pending_transactions = []
        self.chain.append(block)

    def to_dict(self):
        return {
            "version": CHAIN_VERSION,
            "coin_name": COIN_NAME,
            "coin_ticker": COIN_TICKER,
            "max_supply": MAX_SUPPLY,
            "total_supply": self.total_supply,
            "blocks": [b.to_dict() for b in self.chain],
        }

def main():
    chain = ZyronexChain()
    print(f"{COIN_NAME} ({COIN_TICKER}) chain v{CHAIN_VERSION}")
    print(f"Genesis block: {chain.last_block.hash()}")
    print("Создаём два кошелька...")

    w1 = chain.create_wallet()
    w2 = chain.create_wallet()

    print("Адрес 1:", w1.address)
    print("Адрес 2:", w2.address)

    # выдадим первому кошельку монеты с "foundation"
    foundation = "foundation"
    chain.balances[foundation] -= 10_000
    chain.balances[w1.address] = chain.balances.get(w1.address, 0.0) + 10_000

    print("Баланс 1 до стейкинга:", chain.get_balance(w1.address))

    # стейкинг
    chain.stake(w1.address, 5_000)
    print("Кошелёк 1 застейкал 5000 ZYX")

    # создадим несколько транзакций и блоков
    for i in range(3):
        chain.add_transaction(w1.address, w2.address, amount=100 + i * 10, fee=0.1)
        chain.forge_block()
        print(f"Скузали блок {chain.last_block.index}, валидатор: {chain.last_block.validator}")

    print("Баланс 1:", chain.get_balance(w1.address))
    print("Баланс 2:", chain.get_balance(w2.address))
    print("Всего монет в системе:", chain.total_supply)


if __name__ == "__main__":
    main()
