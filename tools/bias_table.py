"""Exact bias of reducing a random word modulo n, and the size of the deck space."""

import math

print("sampler                 n   most likely / least likely")
for label, size in (("one byte (256)", 2**8), ("32-bit word", 2**32)):
    for n in (6, 52):
        q, r = divmod(size, n)
        ratio = (q + 1) / q if r else 1.0
        print(f"{label:<20} {n:>4}   {ratio:.10f}")

print()
print("log2(52!) =", round(math.log2(math.factorial(52)), 2), "bits")
print("52! =", f"{math.factorial(52):.4e}")
words = sum(1 / ((2**32 - 2**32 % (i + 1)) / 2**32) for i in range(51, 0, -1))
print("expected 32-bit words per shuffle:", round(words, 4), "-> 7 HMAC blocks of 8 words")
