from collections import Counter
from functools import lru_cache
from itertools import permutations
from random import Random

from .words import WORDS


def best_groups(letters, candidates):
    @lru_cache(maxsize=None)
    def solve(rest):
        if not rest:
            return ()
        available = Counter(rest)
        best = ()
        for word, need in candidates:
            if rest[0] not in need or not need <= available:
                continue
            left = ''.join((available - need).elements())
            choice = (word,) + solve(left)
            if sum(map(len, choice)) > sum(map(len, best)):
                best = choice
            if sum(map(len, best)) == len(rest):
                return best
        return max((best, solve(rest[1:])), key=lambda group: sum(map(len, group)))

    return solve(''.join(sorted(letters)))


class WordTable:
    def __init__(self, names):
        self.random = Random()
        self.names = list(names)
        self.accepted = set()
        self.rejected = set()
        self.proposed = set()
        self.hands = [[] for name in names]
        self.groups = [[] for name in names]
        self.discards = [[] for name in names]
        self.finished = []
        self.deck = []
        self.turn = 0
        self.discard = None
        self.current = None
        self.phase = 'waiting'
        self.notice = ''

    def deal(self):
        pairs = sorted(word for word in WORDS if len(word) == 2)
        self.deck = list(''.join(self.random.sample(pairs, 68)))
        self.random.shuffle(self.deck)
        for hand in self.hands:
            hand.extend(self.deck.pop() for count in range(13))
        self.current = self.random.randrange(4)

    def candidates(self, letters):
        counts = Counter(letters)
        return [(word, Counter(word)) for word in sorted(WORDS | self.accepted, key=lambda word: (-len(word), word))
                if all(char in counts for char in word) and Counter(word) <= counts]

    def solution(self, seat):
        hand = self.hands[seat]
        return best_groups(hand, self.candidates(hand))

    def proposal(self, seat):
        if seat in self.proposed:
            return None
        hand = self.hands[seat]
        covered = self.solution(seat)
        unused = Counter(hand) - Counter(''.join(covered))
        for pair in covered:
            if len(pair) != 2:
                continue
            for extra in unused:
                for letters in permutations(pair + extra):
                    word = ''.join(letters)
                    if word in WORDS or word in self.accepted or word in self.rejected:
                        continue
                    if word[:2] in WORDS and word[1:] in WORDS:
                        self.proposed.add(seat)
                        return word
        return None

    def finish(self, seat):
        words = self.solution(seat)
        if sum(map(len, words)) != len(self.hands[seat]):
            return False
        self.groups[seat].extend(dict(word=word, locked=False) for word in words)
        self.hands[seat].clear()
        self.finished.append(seat)
        return True

    def selection(self, seat, indices, claim):
        hand = self.hands[seat]
        if not isinstance(indices, list) or not 2 <= len(indices) <= 8:
            return None
        if not all(type(index) is int and -1 <= index < len(hand) for index in indices):
            return None
        if len(set(indices)) != len(indices) or (-1 in indices) != claim:
            return None
        if claim and (not self.discard or self.discard['seat'] == seat):
            return None
        return ''.join(self.discard['char'] if index == -1 else hand[index] for index in indices)

    def group(self, seat, word, claim):
        letters = list(word)
        if claim:
            letters.remove(self.discard['char'])
            self.discards[self.discard['seat']].pop()
            self.discard = None
        for char in letters:
            self.hands[seat].remove(char)
        self.groups[seat].append(dict(word=word, locked=claim))

    def split(self, seat, index):
        groups = self.groups[seat]
        if type(index) is not int or not 0 <= index < len(groups) or groups[index]['locked']:
            return False
        self.hands[seat].extend(groups.pop(index)['word'])
        return True

    def drop(self, seat, index=None):
        hand = self.hands[seat]
        if type(index) is not int or not 0 <= index < len(hand):
            unused = Counter(hand) - Counter(''.join(self.solution(seat)))
            index = next((idx for idx, char in enumerate(hand) if unused[char]), len(hand) - 1)
        char = hand.pop(index)
        self.discards[seat].append(char)
        self.discard = dict(seat=seat, char=char)
        return char

    def claims(self, seat):
        char = self.discard['char']
        return [word for word, need in self.candidates(self.hands[seat] + [char]) if char in need]