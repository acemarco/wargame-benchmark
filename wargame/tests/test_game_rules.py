import sys
from pathlib import Path

import chess
import pytest


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "services" / "game-engine"))

from app.rules import RuleError, apply_move, initial_state  # noqa: E402


def play(game_type, state, moves):
    result = None
    for index, move in enumerate(moves):
        side = "player_1" if index % 2 == 0 else "player_2"
        state, result = apply_move(game_type, state, side, move)
    return state, result


def test_tictactoe_detects_win_and_rejects_occupied_cell():
    state = initial_state("tictactoe", 3)
    state, result = play("tictactoe", state, [
        {"row": 0, "col": 0}, {"row": 1, "col": 0},
        {"row": 0, "col": 1}, {"row": 1, "col": 1},
        {"row": 0, "col": 2},
    ])
    assert result == {"outcome": "player_1_wins", "reason": "three_in_a_row"}
    with pytest.raises(RuleError, match="occupied"):
        apply_move("tictactoe", state, "player_2", {"row": 0, "col": 0})


def test_gomoku_detects_five_in_a_row():
    state = initial_state("gomoku", 15)
    moves = []
    for col in range(5):
        moves.append({"row": 7, "col": col})
        if col < 4:
            moves.append({"row": 8, "col": col})
    _, result = play("gomoku", state, moves)
    assert result == {"outcome": "player_1_wins", "reason": "five_in_a_row"}


def test_chess_uses_uci_and_detects_checkmate():
    state = initial_state("chess", 8)
    _, result = play("chess", state, [
        {"uci": "f2f3"}, {"uci": "e7e5"}, {"uci": "g2g4"}, {"uci": "d8h4"},
    ])
    assert result == {"outcome": "player_2_wins", "reason": "checkmate"}


def test_chess_rejects_illegal_move():
    state = initial_state("chess", 8)
    assert chess.Board(state["position_fen"]).is_valid()
    with pytest.raises(RuleError, match="illegal"):
        apply_move("chess", state, "player_1", {"uci": "e2e5"})
