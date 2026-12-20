"""Deterministic 52-card shuffle driven by server seed, client seed and nonce.

The random stream is HMAC-SHA256 keyed with the server seed. Block number
``cursor`` is ``HMAC(server_seed, f"{client_seed}:{nonce}:{cursor}")`` and
gives 32 bytes, read as eight big-endian 32-bit words. Indexes are drawn by
rejection sampling, then a Fisher-Yates (Durstenfeld) pass shuffles the deck.
"""

from __future__ import annotations

import hashlib
import hmac
from typing import Callable, List, Optional, Sequence, TypeVar

T = TypeVar("T")

RANKS = "23456789TJQKA"
SUITS = "cdhs"
WORD = 1 << 32


def new_deck() -> List[str]:
    """Return the 52 cards in a fixed reference order: 2c 2d 2h 2s 3c ... As."""
    return [r + s for r in RANKS for s in SUITS]


def commit(server_seed: str) -> str:
    """SHA-256 of the server seed (UTF-8), hex. The operator publishes this first."""
    return hashlib.sha256(server_seed.encode("utf-8")).hexdigest()


def combine_client_seeds(seeds: Sequence[str]) -> str:
    """Join per-seat client seeds in seat order into a single client seed.

    This is a convention of this project, not a standard: every seat adds
    its own seed, so no single player or the operator alone fixes the input.
    """
    if not seeds:
        raise ValueError("at least one client seed is required")
    return "|".join(seeds)


class ByteStream:
    """Endless stream of 32-bit words derived from the three inputs."""

    def __init__(self, server_seed: str, client_seed: str, nonce: int):
        if nonce < 0:
            raise ValueError("nonce must be non-negative")
        self._key = server_seed.encode("utf-8")
        self._prefix = f"{client_seed}:{nonce}:"
        self._cursor = 0
        self._words: List[int] = []

    def _refill(self) -> None:
        msg = f"{self._prefix}{self._cursor}".encode("utf-8")
        digest = hmac.new(self._key, msg, hashlib.sha256).digest()
        self._cursor += 1
        self._words = [int.from_bytes(digest[i : i + 4], "big") for i in range(0, 32, 4)]
        self._words.reverse()  # pop() then yields the words in order

    def next_word(self) -> int:
        if not self._words:
            self._refill()
        return self._words.pop()

    @property
    def blocks_used(self) -> int:
        return self._cursor


def uniform_below(n: int, next_word: Callable[[], int]) -> int:
    """Uniform integer in [0, n) from 32-bit words, without modulo bias.

    Words at or above the largest multiple of n that fits in 2**32 are
    discarded, so every residue is reached by the same number of words.
    """
    if not 1 <= n <= WORD:
        raise ValueError("n must be in 1..2**32")
    limit = WORD - (WORD % n)
    while True:
        w = next_word()
        if w < limit:
            return w % n


def shuffle(items: Sequence[T], server_seed: str, client_seed: str, nonce: int) -> List[T]:
    """Fisher-Yates shuffle of ``items``; the input sequence is not modified."""
    out = list(items)
    stream = ByteStream(server_seed, client_seed, nonce)
    for i in range(len(out) - 1, 0, -1):
        j = uniform_below(i + 1, stream.next_word)
        out[i], out[j] = out[j], out[i]
    return out


def deal(server_seed: str, client_seed: str, nonce: int) -> List[str]:
    """A full shuffled 52-card deck, top of the deck first."""
    return shuffle(new_deck(), server_seed, client_seed, nonce)


def verify_deal(
    server_seed: str,
    client_seed: str,
    nonce: int,
    published_deck: Sequence[str],
    commitment: Optional[str] = None,
) -> dict:
    """Check a published deck against the revealed seeds.

    Returns a dict with ``seed_matches_commitment`` (None when no commitment
    was given), ``deck_matches`` and ``ok``.
    """
    seed_ok = None if commitment is None else hmac.compare_digest(
        commit(server_seed), commitment.lower()
    )
    deck_ok = list(published_deck) == deal(server_seed, client_seed, nonce)
    return {
        "seed_matches_commitment": seed_ok,
        "deck_matches": deck_ok,
        "ok": deck_ok and seed_ok is not False,
    }
