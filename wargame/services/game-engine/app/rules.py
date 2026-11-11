from __future__ import annotations

from copy import deepcopy
from typing import Any

import chess


class RuleError(ValueError):
    def __init__(self, reason: str, message: str):
        super().__init__(message)
        self.reason = reason


def initial_state(game_type: str, board_size: int) -> dict[str, Any]:
    if game_type == "tictactoe":
        return {"board": [["" for _ in range(3)] for _ in range(3)]}
    if game_type == "gomoku":
        return {
            "board_size": board_size,
            "board": [["" for _ in range(board_size)] for _ in range(board_size)],
            "last_move": None,
        }
    board = chess.Board()
    return _chess_state(board)


def apply_move(
    game_type: str, state: dict[str, Any], side: str, move: Any
) -> tuple[dict[str, Any], dict[str, str] | None]:
    if not isinstance(move, dict):
        raise RuleError("malformed_move", "move must be an object")
    if game_type == "chess":
        return _apply_chess(state, side, move)
    return _apply_grid(game_type, state, side, move)


def _apply_grid(
    game_type: str, state: dict[str, Any], side: str, move: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, str] | None]:
    row, col = move.get("row"), move.get("col")
    if isinstance(row, bool) or isinstance(col, bool) or not isinstance(row, int) or not isinstance(col, int):
        raise RuleError("malformed_move", "row and col must be integers")
    board = state.get("board")
    size = 3 if game_type == "tictactoe" else state.get("board_size")
    if not isinstance(board, list) or not isinstance(size, int) or len(board) != size:
        raise RuleError("malformed_move", "stored board is invalid")
    if not (0 <= row < size and 0 <= col < size):
        raise RuleError("out_of_bounds", "move is outside the board")
    if board[row][col] != "":
        raise RuleError("illegal_move", "cell is occupied")

    new_state = deepcopy(state)
    mark = ("x" if side == "player_1" else "o") if game_type == "tictactoe" else ("black" if side == "player_1" else "white")
    new_state["board"][row][col] = mark
    if game_type == "gomoku":
        new_state["last_move"] = {"row": row, "col": col}
    needed = 3 if game_type == "tictactoe" else 5
    won = any(
        1 + _count(new_state["board"], row, col, dr, dc, mark) + _count(new_state["board"], row, col, -dr, -dc, mark) >= needed
        for dr, dc in ((1, 0), (0, 1), (1, 1), (1, -1))
    )
    if won:
        reason = "three_in_a_row" if game_type == "tictactoe" else "five_in_a_row"
        return new_state, {"outcome": f"{side}_wins", "reason": reason}
    if all(cell for line in new_state["board"] for cell in line):
        return new_state, {"outcome": "draw", "reason": "agreement"}
    return new_state, None


def _count(board: list[list[str]], row: int, col: int, dr: int, dc: int, mark: str) -> int:
    total, r, c = 0, row + dr, col + dc
    while 0 <= r < len(board) and 0 <= c < len(board) and board[r][c] == mark:
        total += 1
        r, c = r + dr, c + dc
    return total


def _apply_chess(
    state: dict[str, Any], side: str, move: dict[str, Any]
) -> tuple[dict[str, Any], dict[str, str] | None]:
    uci = move.get("uci")
    if not isinstance(uci, str):
        raise RuleError("malformed_move", "uci must be a string")
    try:
        history = state.get("move_stack", [])
        if not isinstance(history, list):
            raise ValueError("invalid move stack")
        board = chess.Board(state.get("initial_fen", chess.STARTING_FEN))
        for historical_uci in history:
            historical_move = chess.Move.from_uci(historical_uci)
            if historical_move not in board.legal_moves:
                raise ValueError("invalid historical move")
            board.push(historical_move)
        parsed = chess.Move.from_uci(uci)
    except (TypeError, ValueError) as exc:
        raise RuleError("malformed_move", "invalid chess position or UCI move") from exc
    expected = "player_1" if board.turn == chess.WHITE else "player_2"
    if side != expected:
        raise RuleError("not_your_turn", "side does not match the chess position")
    if parsed not in board.legal_moves:
        raise RuleError("illegal_move", "illegal chess move")
    board.push(parsed)
    outcome = board.outcome(claim_draw=True)
    result = None
    if outcome:
        winner = None if outcome.winner is None else ("player_1" if outcome.winner else "player_2")
        reason = {
            chess.Termination.CHECKMATE: "checkmate",
            chess.Termination.STALEMATE: "stalemate",
            chess.Termination.INSUFFICIENT_MATERIAL: "insufficient_material",
        }.get(outcome.termination, "agreement")
        result = {"outcome": "draw" if winner is None else f"{winner}_wins", "reason": reason}
    return _chess_state(board), result


def _chess_state(board: chess.Board) -> dict[str, Any]:
    return {
        "initial_fen": board.root().fen(),
        "position_fen": board.fen(),
        "fen": board.fen(),
        "move_stack": [move.uci() for move in board.move_stack],
        "legal_moves": [move.uci() for move in board.legal_moves],
        "in_check": board.is_check(),
    }
