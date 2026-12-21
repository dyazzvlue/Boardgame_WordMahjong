from framework.core import AbstractGame
from ..game import WordTable
from ..words import WORDS
from .state import serialize


class WordMahjongGame(AbstractGame):
    GAME_ID = 'word_mahjong'
    GAME_NAME = '文字麻将'
    MIN_PLAYERS = MAX_PLAYERS = 4

    def __init__(self):
        self._game = None
        self.humans = []

    def setup(self, player_names, human_flags):
        self.humans = list(human_flags)
        self._game = WordTable(player_names)

    def get_state(self):
        return serialize(self._game)

    def get_state_for_player(self, player_idx):
        return serialize(self._game, player_idx)

    def on_player_disconnected(self, player_idx):
        if 0 <= player_idx < len(self.humans):
            self.humans[player_idx] = False

    def _announce(self, text):
        self._game.notice = text
        self.bridge.log(text)

    def _ask(self, seat, phase, data):
        self._game.current = seat
        self._game.phase = phase
        self.bridge.broadcast_state()
        return self.bridge.ask(seat, phase, data)

    def _approve(self, seat, word):
        table = self._game
        if word in WORDS or word in table.accepted:
            return True
        if word in table.rejected:
            return False
        self._announce(f'{table.names[seat]} 提议「{word}」')
        for voter, human in enumerate(self.humans):
            if voter == seat or voter in table.finished:
                continue
            if human:
                agree = self._ask(voter, 'word_vote', {'word': word, 'proposer': seat}) is True
            else:
                agree = all(word[index:index + 2] in WORDS for index in range(len(word) - 1))
            if not agree:
                table.rejected.add(word)
                self._announce(f'「{word}」未通过')
                return False
        table.accepted.add(word)
        self._announce(f'「{word}」全员通过')
        return True

    def _try_group(self, seat, indices, claim=False):
        table = self._game
        word = table.selection(seat, indices, claim)
        if not word or not self._approve(seat, word):
            return False
        table.group(seat, word, claim)
        verb = '碰出' if claim else '组成'
        self._announce(f'{table.names[seat]} {verb}「{word}」')
        return True

    def _finish(self, seat):
        table = self._game
        if not table.finish(seat):
            return False
        self._announce(f'{table.names[seat]} 胡牌，第 {len(table.finished)} 名')
        return True

    def _claim(self, owner):
        table = self._game
        for offset in range(1, 4):
            seat = (owner + offset) % 4
            if seat in table.finished:
                continue
            options = table.claims(seat)
            if self.humans[seat]:
                answer = self._ask(seat, 'word_claim', {'options': options})
                if self._try_group(seat, answer, True):
                    return seat
            elif options:
                table.group(seat, options[0], True)
                self._announce(f'{table.names[seat]} 碰出「{options[0]}」')
                return seat
        return None

    def _turn(self, seat, claimed):
        table = self._game
        table.turn += 1
        table.current = seat
        table.phase = 'word_turn'
        drawn = not claimed and bool(table.deck)
        if drawn:
            table.hands[seat].append(table.deck.pop())
        for attempt in range(24):
            if self._finish(seat):
                return
            if not self.humans[seat]:
                word = table.proposal(seat)
                if word and self._approve(seat, word):
                    table.group(seat, word, False)
                    continue
                break
            options = [word for word, need in table.candidates(table.hands[seat])]
            answer = self._ask(seat, 'word_turn', {'options': options, 'drawn': drawn and attempt == 0})
            if not isinstance(answer, dict):
                break
            action = answer.get('action')
            if action == 'group':
                self._try_group(seat, answer.get('indices'))
            elif action == 'split':
                table.split(seat, answer.get('index'))
            elif action == 'discard':
                char = table.drop(seat, answer.get('index'))
                break
            else:
                break
        if not table.discard:
            if self._finish(seat):
                return
            char = table.drop(seat)
        self._announce(f'{table.names[seat]} 打出「{char}」')
        self._finish(seat)

    def run(self):
        table = self._game
        table.deal()
        seat = table.current
        self._announce(f'{table.names[seat]} 先手')
        claimed = False
        while len(table.finished) < 3:
            self._turn(seat, claimed)
            if len(table.finished) >= 3:
                break
            taker = self._claim(seat) if table.discard else None
            table.discard = None
            claimed = taker is not None
            if claimed:
                seat = taker
            else:
                seat = (seat + 1) % 4
                while seat in table.finished:
                    seat = (seat + 1) % 4
        table.phase = 'finished'
        table.current = None
        order = table.finished + [seat for seat in range(4) if seat not in table.finished]
        self.bridge.broadcast_state()
        self.bridge.broadcast_game_over({'rankings': [table.names[seat] for seat in order]})