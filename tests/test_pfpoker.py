import hashlib
import hmac
import itertools
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pfpoker import (  # noqa: E402
    ByteStream, combine_client_seeds, commit, deal, new_deck, shuffle,
    uniform_below, verify_deal,
)

# Chi-square critical values at p = 0.001 (upper tail).
CHI2_DF23 = 49.728   # 24 permutations of a 4-card deck
CHI2_DF51 = 88.0     # 52 outcomes, Wilson-Hilferty approximation of 87.97

# Vectors produced by tools/reference_openssl.py (openssl binary + separate code).
VECTORS = [
    ("vector-seed", "alice", 0, "5d 8d 5c Ts As 7s Tc 4c", "Td 7c"),
    ("vector-seed", "alice", 1, "7h 9s 6h 5h 4h 2c Ts 5s", "9d 2s"),
    ("another-seed", "bob-123", 7, "7s Qs Th 2d Qd 5c Js 6h", "Td 4h"),
    ("ünïcode-seed", "日本", 42, "8d 3d Tc 9c 8s 4d 4c 5s", "Ah As"),
]


def chi_square(counts, expected):
    return sum((c - expected) ** 2 / expected for c in counts)


class HmacPrimitive(unittest.TestCase):
    def test_rfc4231_case2(self):
        mac = hmac.new(b"Jefe", b"what do ya want for nothing?", hashlib.sha256).hexdigest()
        self.assertEqual(
            mac, "5bdcc146bf60754e6a042426089575c75a003f089d2739839dec58b964ec3843"
        )

    def test_sha256_abc(self):
        self.assertEqual(
            commit("abc"),
            "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        )


class FixedVectors(unittest.TestCase):
    def test_vectors(self):
        for ss, cs, nonce, head, tail in VECTORS:
            deck = deal(ss, cs, nonce)
            self.assertEqual(" ".join(deck[:8]), head, (ss, cs, nonce))
            self.assertEqual(" ".join(deck[-2:]), tail, (ss, cs, nonce))

    def test_demo_deck_from_readme(self):
        deck = deal("demo-server-seed-2026", "demo-client-seed", 1)
        self.assertEqual(" ".join(deck[:7]), "4c 2c Jd 7s 6c Qd 7d")


class DeckShape(unittest.TestCase):
    def test_is_permutation(self):
        for nonce in range(200):
            deck = deal("s", "c", nonce)
            self.assertEqual(sorted(deck), sorted(new_deck()))
            self.assertEqual(len(set(deck)), 52)

    def test_deterministic_and_sensitive(self):
        a = deal("s", "c", 5)
        self.assertEqual(a, deal("s", "c", 5))
        self.assertNotEqual(a, deal("s", "c", 6))
        self.assertNotEqual(a, deal("s", "d", 5))
        self.assertNotEqual(a, deal("t", "c", 5))

    def test_input_not_modified(self):
        deck = new_deck()
        shuffle(deck, "s", "c", 0)
        self.assertEqual(deck, new_deck())

    def test_stream_blocks(self):
        st = ByteStream("s", "c", 0)
        for _ in range(8):
            st.next_word()
        self.assertEqual(st.blocks_used, 1)
        st.next_word()
        self.assertEqual(st.blocks_used, 2)

    def test_bad_input(self):
        with self.assertRaises(ValueError):
            ByteStream("s", "c", -1)
        with self.assertRaises(ValueError):
            uniform_below(0, lambda: 0)


class RejectionSampling(unittest.TestCase):
    def test_words_above_limit_are_skipped(self):
        n = 52
        limit = 2**32 - (2**32 % n)
        words = iter([2**32 - 1, limit, limit - 1])
        self.assertEqual(uniform_below(n, lambda: next(words)), (limit - 1) % n)

    def test_exact_counts_over_one_period(self):
        # Every residue must be hit by the same number of accepted words.
        n, period = 6, 6 * 5
        words = iter(range(period))
        counts = [0] * n
        for _ in range(period):
            counts[uniform_below(n, lambda: next(words))] += 1
        self.assertEqual(set(counts), {period // n})


class Uniformity(unittest.TestCase):
    def test_small_deck_permutations(self):
        perms = list(itertools.permutations(range(4)))
        index = {p: i for i, p in enumerate(perms)}
        per_perm = 500
        counts = [0] * len(perms)
        for nonce in range(per_perm * len(perms)):
            counts[index[tuple(shuffle(range(4), "uniformity-seed", "client", nonce))]] += 1
        self.assertEqual(min(counts) > 0, True)
        stat = chi_square(counts, per_perm)
        print(f"\n  4-card permutations: chi2 = {stat:.2f} (limit {CHI2_DF23}, df 23)")
        self.assertLess(stat, CHI2_DF23)

    def test_top_card_of_full_deck(self):
        per_card = 400
        counts = {c: 0 for c in new_deck()}
        for nonce in range(per_card * 52):
            counts[deal("top-card-seed", "client", nonce)[0]] += 1
        stat = chi_square(counts.values(), per_card)
        print(f"\n  top card of 52: chi2 = {stat:.2f} (limit {CHI2_DF51}, df 51)")
        self.assertLess(stat, CHI2_DF51)

    def test_chi_square_catches_one_byte_modulo(self):
        # The same statistic must fail for a deliberately bad sampler:
        # one byte reduced modulo 52 gives indexes 0..47 five chances in 256
        # and indexes 48..51 only four.
        draws = 52 * 1000
        counts = [0] * 52
        stream = ByteStream("bias-seed", "client", 0)
        for _ in range(draws):
            counts[(stream.next_word() >> 24) % 52] += 1
        stat = chi_square(counts, draws / 52)
        print(f"\n  byte % 52 sampler: chi2 = {stat:.2f} (limit {CHI2_DF51})")
        self.assertGreater(stat, CHI2_DF51)


class Verification(unittest.TestCase):
    def setUp(self):
        self.ss, self.cs, self.nonce = "verify-seed", "me", 3
        self.deck = deal(self.ss, self.cs, self.nonce)

    def test_accepts_genuine_deal(self):
        res = verify_deal(self.ss, self.cs, self.nonce, self.deck, commit(self.ss))
        self.assertTrue(res["ok"])

    def test_commitment_case_insensitive(self):
        self.assertTrue(
            verify_deal(self.ss, self.cs, self.nonce, self.deck, commit(self.ss).upper())["ok"]
        )

    def test_rejects_swapped_cards(self):
        bad = self.deck[:]
        bad[10], bad[11] = bad[11], bad[10]
        res = verify_deal(self.ss, self.cs, self.nonce, bad, commit(self.ss))
        self.assertFalse(res["deck_matches"])
        self.assertFalse(res["ok"])

    def test_rejects_wrong_seed_for_commitment(self):
        res = verify_deal("other", self.cs, self.nonce, deal("other", self.cs, self.nonce), commit(self.ss))
        self.assertFalse(res["seed_matches_commitment"])
        self.assertFalse(res["ok"])

    def test_without_commitment(self):
        res = verify_deal(self.ss, self.cs, self.nonce, self.deck)
        self.assertIsNone(res["seed_matches_commitment"])
        self.assertTrue(res["ok"])

    def test_combined_seeds(self):
        self.assertEqual(combine_client_seeds(["a", "b"]), "a|b")
        with self.assertRaises(ValueError):
            combine_client_seeds([])


if __name__ == "__main__":
    unittest.main()
