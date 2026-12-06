# Positional detector cases — PENDING HUMAN REVIEW

Source: `tests/unreviewed_positional_cases.json` (UNREVIEWED -- expectations are the author's chess reasoning, NOT maintainer-approved; nothing in CI imports this file until reviewed)

Proposed by: GLM (task 10).

**These 15 cases are NOT in the test suite.**  The expectations
below are the author's chess reasoning, not maintainer-approved
facts.  A maintainer must sign each case off (edit the checkbox
and delete it from the JSON's `status` only after signing) before
any of this reaches CI.  `agrees` records what the detector said
when the case was written; a `False` needs a human decision: fix
the detector, or fix the expectation.

## Case 1: O-O — [ ] REVIEWED (leave unchecked until signed)

- FEN: `r1bqk2r/pppp1ppp/2n2n2/2b1p3/2B1P3/2N2N2/PPPP1PPP/R1BQK2R w KQkq - 6 5`
- move: O-O (e1g1)
- expected kinds: ['castling']
- detector says: ['castling']
- detector agrees: True
- author reasoning: King goes e1-g1 with the rook h1-f1; the fact records the pawn shield.

## Case 2: Nf3-e5 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `rnbq1rk1/ppp2ppp/3b1n2/3p4/3P4/2NBPN2/PPP2PPP/R2Q1RK1 w - - 0 7`
- move: Nf3-e5 (f3e5)
- expected kinds: ['outpost']
- detector says: []
- detector agrees: False
- author reasoning: Knight lands on e5 (relative rank 5), protected by the d4 pawn, and no enemy pawn can ever attack e5 (black's e/f pawns are gone, the d5 pawn marches away from it).

## Case 3: Rhe1 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `4r1kr/ppp2ppp/8/8/8/8/8/2K4R w - - 0 1`
- move: Rhe1 (h1e1)
- expected kinds: ['rook_open_file']
- detector says: ['rook_open_file']
- detector agrees: True
- author reasoning: Rook enters the e-file it does not occupy; the file has no pawns at all (open).

## Case 4: d5-d6 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `8/5k2/8/3P4/8/8/4K3/8 w - - 0 1`
- move: d5-d6 (d5d6)
- expected kinds: ['passed_pawn_push']
- detector says: ['passed_pawn_push']
- detector agrees: True
- author reasoning: d6 is a passed square (no black pawn on d/e/c files ahead) and relative rank 6 >= 5.

## Case 5: e4-e5 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `rnbqkbnr/ppp1pppp/3p4/8/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 0 3`
- move: e4-e5 (e4e5)
- expected kinds: ['pawn_lever']
- detector says: ['pawn_lever']
- detector agrees: True
- author reasoning: The non-capturing e5 push attacks the black pawn on d6 (and the empty f6).

## Case 6: Nb1-c3 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `rnbqkb1r/pppp1ppp/5n2/4p3/2B1P3/5N2/PPPP1PPP/RNBQK2R w KQkq - 4 4`
- move: Nb1-c3 (b1c3)
- expected kinds: ['development']
- detector says: ['development', 'mobility_gain']
- detector agrees: False
- author reasoning: Knight leaves its starting b1 square and does not stay on the back rank (mobility gain may co-fire).

## Case 7: Bf1-c4 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `r1bqkbnr/pppp1ppp/2n5/4p3/4P3/8/PPPP1PPP/RNBQKBNR w KQkq - 4 4`
- move: Bf1-c4 (f1c4)
- expected kinds: ['development', 'mobility_gain']
- detector says: ['development', 'mobility_gain']
- detector agrees: True
- author reasoning: Bishop develops from f1 to the active c4 diagonal and gains well over 3 available squares.

## Case 8: Ke3-e4 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `8/4k3/8/8/8/4K3/8/6R1 w - - 0 1`
- move: Ke3-e4 (e3e4)
- expected kinds: ['king_activity']
- detector says: ['king_activity']
- detector agrees: True
- author reasoning: No queens on the board and the king steps nearer the d4/e4/d5/e5 centre (distance 1 -> 0).

## Case 9: O-O-O — [ ] REVIEWED (leave unchecked until signed)

- FEN: `r3k2r/pppq1ppp/2npbn2/2b1p3/2B1P3/2NPBN2/PPPQ1PPP/R3K2R w KQkq - 6 8`
- move: O-O-O (e1c1)
- expected kinds: ['castling']
- detector says: ['castling']
- detector agrees: True
- author reasoning: Queenside castling: king e1-c1, rook a1-d1, shield counted after.

## Case 10: Ra1-d1 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `3r2k1/ppp2ppp/8/8/8/8/PPP2PPP/R3R1K1 w - - 0 1`
- move: Ra1-d1 (a1d1)
- expected kinds: ['rook_open_file']
- detector says: ['rook_open_file', 'mobility_gain']
- detector agrees: False
- author reasoning: Rook changes to the d-file, which has no own pawn and no enemy pawn (open; a mobility gain may co-fire).

## Case 11: a2-a3 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `rnbqkbnr/pppppppp/8/8/8/8/PPPPPPPP/RNBQKBNR w KQkq - 0 1`
- move: a2-a3 (a2a3)
- expected kinds: []
- detector says: []
- detector agrees: True
- author reasoning: A start-position pawn push attacks nothing, is not passed, develops nothing.

## Case 12: Ke2-e3 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `8/4k3/8/8/8/8/4K2q/8 w - - 0 1`
- move: Ke2-e3 (e2e3)
- expected kinds: []
- detector says: []
- detector agrees: True
- author reasoning: A queen is still on the board, so king_activity must not fire even though the king steps towards the centre.

## Case 13: Ke3-d3 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `8/4k3/8/8/8/4K3/8/6R1 w - - 0 1`
- move: Ke3-d3 (e3d3)
- expected kinds: []
- detector says: []
- detector agrees: True
- author reasoning: The king moves but its distance to the centre squares does not decrease (1 -> 1), so king_activity stays silent.

## Case 14: Nc3-b5 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `rnbqkb1r/pppp1ppp/5n2/4p3/4P3/2N2N2/PPPP1PPP/RNBQK2R w KQkq - 4 4`
- move: Nc3-b5 (c3b5)
- expected kinds: []
- detector says: []
- detector agrees: True
- author reasoning: The knight already left its starting square, so development must not fire again; b5 is unprotected, so no outpost either.

## Case 15: Rd1-d2 — [ ] REVIEWED (leave unchecked until signed)

- FEN: `3r2k1/ppp2ppp/8/8/8/8/PPP2PPP/3R2K1 w - - 0 1`
- move: Rd1-d2 (d1d2)
- expected kinds: []
- detector says: []
- detector agrees: True
- author reasoning: The rook stays on the same file, so rook_open_file must not fire.
