"""Operator commits, player picks a seed, deck is dealt, seed is revealed, deck is checked."""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from pfpoker import commit, deal, verify_deal

server_seed = "demo-server-seed-2026"
client_seed = "demo-client-seed"
nonce = 1

print("1. operator publishes", commit(server_seed))
deck = deal(server_seed, client_seed, nonce)
print("2. hole cards seat 1:", deck[0], deck[1])
print("   flop:", deck[2:5], "turn:", deck[5], "river:", deck[6])
print("3. after the hand the seed is revealed")
print("4. verification:", verify_deal(server_seed, client_seed, nonce, deck, commit(server_seed)))

tampered = deck[:]
tampered[0], tampered[7] = tampered[7], tampered[0]
print("5. a swapped card is caught:", verify_deal(server_seed, client_seed, nonce, tampered))
