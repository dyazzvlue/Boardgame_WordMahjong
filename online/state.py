def serialize(table, viewer=None):
    if table is None:
        return {'phase': 'waiting'}
    players = []
    for seat, name in enumerate(table.names):
        hand = table.hands[seat]
        groups = table.groups[seat]
        player = dict(idx=seat, name=name, groups=groups, count=len(hand), discards=table.discards[seat],
                      rank=table.finished.index(seat) + 1 if seat in table.finished else None)
        if type(viewer) is int and viewer == seat:
            player['hand'] = hand[:]
        players.append(player)
    return dict(game='word_mahjong', phase=table.phase, turn=table.turn, current_idx=table.current,
                players=players, remaining=len(table.deck), discard=table.discard, notice=table.notice,
                accepted=sorted(table.accepted), rejected=sorted(table.rejected))