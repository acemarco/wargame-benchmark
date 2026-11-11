import random
from copy import deepcopy

LINES = (
    ((0, 0), (0, 1), (0, 2)), ((1, 0), (1, 1), (1, 2)), ((2, 0), (2, 1), (2, 2)),
    ((0, 0), (1, 0), (2, 0)), ((0, 1), (1, 1), (2, 1)), ((0, 2), (1, 2), (2, 2)),
    ((0, 0), (1, 1), (2, 2)), ((0, 2), (1, 1), (2, 0)),
)


def choose_move(board: list[list[str]], side: str, settings: dict) -> dict[str, int]:
    _validate(board)
    legal = [(row, col) for row in range(3) for col in range(3) if board[row][col] == ""]
    if not legal:
        raise ValueError("board has no legal moves")
    mark, opponent = ("x", "o") if side == "player_1" else ("o", "x")
    strategy = settings["strategy"]
    if strategy == "random":
        row, col = random.choice(legal)
    elif strategy == "heuristic":
        row, col = _tactical(board, legal, mark, opponent)
    else:
        depth = settings.get("max_depth", len(legal)) if strategy == "minimax" else len(legal)
        row, col = max(legal, key=lambda move: _score_after(board, move, mark, opponent, depth))
    return {"row": row, "col": col}


def _validate(board: list[list[str]]) -> None:
    if not isinstance(board, list) or len(board) != 3 or any(not isinstance(row, list) or len(row) != 3 for row in board):
        raise ValueError("board must be a 3x3 array")
    if any(cell not in ("", "x", "o") for row in board for cell in row):
        raise ValueError("board contains an invalid cell")


def _winner(board: list[list[str]]) -> str | None:
    for line in LINES:
        values = [board[row][col] for row, col in line]
        if values[0] and values.count(values[0]) == 3:
            return values[0]
    return None


def _tactical(board, legal, mark, opponent):
    for target in (mark, opponent):
        for move in legal:
            candidate = deepcopy(board)
            candidate[move[0]][move[1]] = target
            if _winner(candidate) == target:
                return move
    for move in ((1, 1), (0, 0), (0, 2), (2, 0), (2, 2)):
        if move in legal:
            return move
    return random.choice(legal)


def _score_after(board, move, mark, opponent, depth):
    candidate = deepcopy(board)
    candidate[move[0]][move[1]] = mark
    return _minimax(candidate, opponent, mark, opponent, depth - 1, False)


def _minimax(board, turn, mark, opponent, depth, maximizing):
    winner = _winner(board)
    if winner == mark:
        return 10 + depth
    if winner == opponent:
        return -10 - depth
    legal = [(r, c) for r in range(3) for c in range(3) if board[r][c] == ""]
    if not legal or depth <= 0:
        return 0
    scores = []
    for row, col in legal:
        board[row][col] = turn
        scores.append(_minimax(board, mark if turn == opponent else opponent, mark, opponent, depth - 1, not maximizing))
        board[row][col] = ""
    return max(scores) if maximizing else min(scores)
