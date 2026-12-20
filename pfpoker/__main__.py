"""Command line: python -m pfpoker shuffle|verify ..."""

import argparse
import sys

from .shuffle import commit, deal, verify_deal


def main(argv=None) -> int:
    p = argparse.ArgumentParser(prog="pfpoker")
    sub = p.add_subparsers(dest="cmd", required=True)
    for name in ("shuffle", "verify"):
        s = sub.add_parser(name)
        s.add_argument("--server-seed", required=True)
        s.add_argument("--client-seed", required=True)
        s.add_argument("--nonce", type=int, required=True)
    sub.choices["verify"].add_argument("--deck", required=True, help="52 cards separated by spaces")
    sub.choices["verify"].add_argument("--commitment", help="published SHA-256 of the server seed")
    a = p.parse_args(argv)
    if a.cmd == "shuffle":
        print("commitment:", commit(a.server_seed))
        print(" ".join(deal(a.server_seed, a.client_seed, a.nonce)))
        return 0
    res = verify_deal(a.server_seed, a.client_seed, a.nonce, a.deck.split(), a.commitment)
    print(res)
    return 0 if res["ok"] else 1


if __name__ == "__main__":
    sys.exit(main())
