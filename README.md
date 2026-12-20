# Provably Fair Poker Shuffle

A provably fair poker shuffle turns a server seed, a client seed and a nonce into one 52-card deck that anybody can recompute. This repository does it in plain Python: an HMAC-SHA256 byte stream feeds a Fisher-Yates shuffle that has no modulo bias, and a verifier checks a published deck against the revealed server seed.

![Provably fair poker shuffle: a fan of translucent cards on a dark blue grid with streams of dots and hash blocks](assets/banner.webp)

Python 3.9 or newer, standard library only. For adults only (18+), and the code is for learning and for checking decks, not for placing bets. Poker is a game of skill and chance, and nothing here changes your odds of winning.

Updated 20 December 2026.

## The shuffle problem

A dealer who shuffles privately asks the players to trust the shuffle. Provably fair replaces that trust with arithmetic in three steps.

1. Before the hand, the operator publishes `SHA-256(server_seed)`. This is the commitment. The seed itself stays secret.
2. The players supply a client seed, and a nonce counts the hands dealt under that seed pair. The deck is a pure function of the three values.
3. After the seed is revealed, anyone recomputes the deck and compares it with what was dealt.

When the commitment goes out before the client seed is chosen, the operator cannot pick a server seed that suits a client seed it already knows. The client seed, in turn, is outside the operator's control.

## Fisher-Yates from HMAC

The random stream is HMAC-SHA256 keyed with the server seed. Block `k` is the MAC of the text `client_seed:nonce:k`, 32 bytes long, read as eight big-endian 32-bit words. The shuffle walks the deck from the last position down to the second and swaps each card with a uniformly chosen position at or below it.

```python
for i in range(len(deck) - 1, 0, -1):
    j = uniform_below(i + 1, stream.next_word)
    deck[i], deck[j] = deck[j], deck[i]
```

This is the Durstenfeld form of the 1938 Fisher and Yates method, the one Knuth calls Algorithm P. A 52-card deck needs 51 words on average, which is 7 HMAC blocks.

### Index sampling without bias

The usual shortcut, `word % n`, favours small indexes whenever `n` does not divide the word range. The code instead discards words at or above the largest multiple of `n` below 2^32 and draws again. The table is exact arithmetic from `tools/bias_table.py`.

| Sampler | n | Most likely index vs least likely |
|---|---|---|
| One byte, `byte % n` | 6 | 1.0238 |
| One byte, `byte % n` | 52 | 1.2500 |
| 32-bit word, `word % n` | 52 | 1.0000000121 |
| 32-bit word with rejection (this code) | any | 1 exactly |

A single byte reduced modulo 52 makes indexes 0 to 47 a quarter more likely than 48 to 51. A 32-bit word makes the skew about one part in 80 million, and rejection removes even that, at the price of redrawing roughly 48 times in 2^32 for `n = 52`.

## Quick start

```bash
git clone https://github.com/LabelGeneralTypify/provably-fair-poker.git
cd provably-fair-poker
python3 -m pfpoker shuffle --server-seed demo-server-seed-2026 --client-seed demo-client-seed --nonce 1
```

The first line is the commitment, the second the deck, top card first:

```text
commitment: a6724998d469e7e69691b03f581b2628b8b6a547e8de3b1dcb73103b165b3a91
4c 2c Jd 7s 6c Qd 7d Td 9c 6s 9s Ah 5h 5d Kc Ks Qh Jc Qc 2d 9h 6d As 7h Ac 5s Kh 6h 8h 9d 7c Qs 5c 4s 3h Js 8d 8c 4d 3d Tc Ad 3c 2s Jh Th Kd 8s Ts 2h 3s 4h
```

Cards are rank then suit, `T` for ten, suits `c d h s`. The reference order before shuffling is `2c 2d 2h 2s 3c ... As`.

## Verifying a deck

```python
from pfpoker import commit, deal, verify_deal

server_seed, client_seed, nonce = "demo-server-seed-2026", "demo-client-seed", 1
published = deal(server_seed, client_seed, nonce)

verify_deal(server_seed, client_seed, nonce, published, commit(server_seed))
# {'seed_matches_commitment': True, 'deck_matches': True, 'ok': True}
```

Two independent checks sit inside the answer. `seed_matches_commitment` says the revealed seed hashes to what was published before the hand, and `deck_matches` says the dealt order is what the seeds produce. Swap any two cards and `deck_matches` turns `False`. From the shell:

```bash
python3 -m pfpoker verify --server-seed S --client-seed C --nonce 1 \
  --deck "4c 2c Jd ..." --commitment a6724998...
```

The exit code is 0 for a match and 1 otherwise. `examples/verify_hand.py` plays a whole hand: commit, deal hole cards, flop, turn and river, reveal, verify, then catch a tampered deck. How the cards are handed to seats is the operator's convention, so the order in that example is only one choice.

With several players, `combine_client_seeds(["seat1", "seat2"])` joins the per-seat seeds in seat order, so that no single input is enough to steer the deck. This joining rule is a convention of this repository and not a standard.

## Tests

```bash
python3 -m unittest discover -s tests -q
```

The suite has 20 tests and runs in about half a second. It covers three things.

**Known answers.** The HMAC-SHA256 primitive is checked against test case 2 of RFC 4231, and SHA-256 against the "abc" vector. Four full decks are pinned to vectors that `tools/reference_openssl.py` produced with the `openssl` binary and a separately written shuffle, so a mistake in Python's `hmac` usage cannot hide in both sides.

**Uniformity.** The shuffle is run for 12,000 consecutive nonces on a 4-card deck, which has 24 orderings with 500 expected each. A chi-square test with 23 degrees of freedom must stay under 49.728, the 0.1% critical value. The run prints a statistic of 28.93. The top card of a full deck is counted over 20,800 nonces against 400 expected per card, with 51 degrees of freedom and a limit of about 88. It prints 50.52. The seeds are fixed, so the result is the same on every run.

**The test can fail.** A sampler that deliberately reduces one byte modulo 52 goes through the same statistic and prints 177.44, far over the limit. A uniformity test that cannot reject a bad shuffler would prove nothing.

A passing chi-square test is evidence of no gross bias, not a certificate. The real argument for fairness is the construction itself: the rejection loop, the full Fisher-Yates and the key sizes.

## Limits and mental poker

Provably fair shuffling proves less than it sounds like. The operator generates the server seed, so the operator knows every card in every hand before it is dealt. What the scheme prevents is changing the deck after the fact. It does not stop an operator or an insider from reading hole cards, from colluding with a player, or from using a weak random source to make the seed itself. A deck can only be as unpredictable as the seeds behind it, and 52! is about 8.07e67, which needs 225.58 bits. A server seed with less entropy than that cannot reach every possible deck.

Hiding the deck from the dealer too is the problem of mental poker, posed by Shamir, Rivest and Adleman in 1979. Those protocols shuffle with commutative encryption so that no party sees the whole deck, and they usually cost more computation and communication than one HMAC chain. The [mental poker overview](https://en.wikipedia.org/wiki/Mental_poker) lists the original construction and its later fixes. If the main worry is the operator peeking, a verifiable shuffle of that kind is the tool, and this repository is not one.

## Where to go next

The commit-and-reveal idea behind this repository is explained from scratch in [how provably fair works](https://labelgeneraltypify.github.io/provably-fair-guide/how-provably-fair-works/?utm_source=github&utm_medium=readme&utm_campaign=LabelGeneralTypify), and the keyed hash used for the stream has its own page on [HMAC-SHA256](https://labelgeneraltypify.github.io/provably-fair-guide/hmac-sha256/?utm_source=github&utm_medium=readme&utm_campaign=LabelGeneralTypify). For other games and a TypeScript checker, see [provably-fair-verifier](https://github.com/LabelGeneralTypify/provably-fair-verifier), and for creating and rotating the seeds in the first place, [provably-fair-generator](https://github.com/LabelGeneralTypify/provably-fair-generator).

Any particular site may build its message, seed encoding or card order differently from this repository. When a deck does not match, compare against the formula that site publishes before assuming either side is wrong.

## FAQ

### What is a provably fair poker shuffle?
A shuffle whose result is fixed by a committed server seed, a client seed and a nonce, so that after the seed is revealed anyone can recompute the deck and compare it with what was dealt.

### Is provably fair poker really fair?
It is fair in the narrow sense that the deck cannot be changed after the commitment. It does not hide cards from the operator, and it does not detect collusion between players. See the limits section above.

### Why Fisher-Yates and not sorting by random keys?
Fisher-Yates reaches each of the 52! orderings with equal probability when the indexes are uniform. It needs no sort and no tie handling, and it uses the random stream sparingly: 51 words per deck.

### What is modulo bias and does it matter here?
Taking `random % n` gives some results one extra chance when `n` does not divide the range of `random`. With one byte and `n = 52` that is a 25% skew, so the code uses 32-bit words and rejection sampling.

### Can a player check this without trusting the code here?
Yes. The algorithm is short enough to read in one sitting, in `pfpoker/shuffle.py`. `tools/reference_openssl.py` is a second, separate implementation that takes its HMAC from the `openssl` binary, and the decks of both agree.

## Sources

- [RFC 4231](https://www.rfc-editor.org/rfc/rfc4231): HMAC-SHA-256 test vectors, including the "Jefe" case used in the tests.
- [RFC 2104](https://www.rfc-editor.org/rfc/rfc2104): the HMAC construction.
- [Fisher-Yates shuffle](https://en.wikipedia.org/wiki/Fisher%E2%80%93Yates_shuffle): the 1938 original, Durstenfeld's 1964 computer version and the notes on modulo bias.
- [Mental poker](https://en.wikipedia.org/wiki/Mental_poker): Shamir, Rivest and Adleman, MIT memo LCS/TM-125, April 1979.

## License

Code under the MIT License, see `LICENSE`.

Play responsibly. If gambling stops being fun, set limits or take a break, and seek local support services if you need them.
