"""Independent cross-check: the HMAC blocks come from the openssl binary and the
shuffle is written out again from scratch, without importing pfpoker.

    python3 tools/reference_openssl.py SERVER_SEED CLIENT_SEED NONCE
"""

import subprocess
import sys


def hmac_block(key: str, msg: str) -> bytes:
    return subprocess.run(
        ["openssl", "dgst", "-sha256", "-hmac", key, "-binary"],
        input=msg.encode(), capture_output=True, check=True,
    ).stdout


def main() -> None:
    server_seed, client_seed, nonce = sys.argv[1], sys.argv[2], int(sys.argv[3])
    cursor, words = 0, []

    def next_word() -> int:
        nonlocal cursor, words
        if not words:
            d = hmac_block(server_seed, f"{client_seed}:{nonce}:{cursor}")
            cursor += 1
            words = [int.from_bytes(d[i:i + 4], "big") for i in range(0, 32, 4)]
        return words.pop(0)

    deck = [r + s for r in "23456789TJQKA" for s in "cdhs"]
    for i in range(51, 0, -1):
        n = i + 1
        limit = 2**32 - 2**32 % n
        while True:
            w = next_word()
            if w < limit:
                j = w % n
                break
        deck[i], deck[j] = deck[j], deck[i]
    print(" ".join(deck))


if __name__ == "__main__":
    main()
