import math
import random
import time
from copy import deepcopy

DIRECTIONS = ((1, 0), (0, 1), (1, 1), (1, -1))


def choose_move(board: list[list[str]], size: int, side: str, settings: dict, timeout: float) -> dict[str, int]:
    _validate(board, size)
    legal = [(row, col) for row in range(size) for col in range(size) if board[row][col] == ""]
    if not legal:
        raise ValueError("board has no legal moves")
    mark, opponent = ("black", "white") if side == "player_1" else ("white", "black")
    strategy = settings["strategy"]
    if strategy == "random":
        move = random.choice(legal)
    else:
        candidates = _candidates(board, legal)
        forced = _forced_move(board, candidates, mark, opponent)
        if forced:
            move = forced
        elif strategy == "pattern":
            move = max(candidates, key=lambda item: _pattern_score(board, item, mark, opponent))
        elif strategy == "minimax":
            deadline = time.monotonic() + max(0.05, timeout * 0.8)
            ranked = sorted(candidates, key=lambda item: _pattern_score(board, item, mark, opponent), reverse=True)[:8]
            depth = min(settings.get("depth", 2), 3)
            move = max(ranked, key=lambda item: _root_score(board, item, mark, opponent, depth, deadline))
        else:
            move = _mcts(board, candidates, mark, opponent, settings.get("simulations", 500), timeout)
    return {"row": move[0], "col": move[1]}


def _validate(board, size):
    if size not in (15, 19) or not isinstance(board, list) or len(board) != size or any(not isinstance(row, list) or len(row) != size for row in board):
        raise ValueError("board dimensions do not match supported board_size")
    if any(cell not in ("", "black", "white") for row in board for cell in row):
        raise ValueError("board contains an invalid cell")


def _candidates(board, legal):
    if len(legal) == len(board) ** 2:
        center = len(board) // 2
        return [(center, center)]
    nearby = []
    for row, col in legal:
        if any(
            0 <= row + dr < len(board) and 0 <= col + dc < len(board) and board[row + dr][col + dc]
            for dr in range(-2, 3) for dc in range(-2, 3) if dr or dc
        ):
            nearby.append((row, col))
    return nearby or legal


def _forced_move(board, candidates, mark, opponent):
    for stone in (mark, opponent):
        for move in candidates:
            if _wins_after(board, move, stone):
                return move
    return None


def _wins_after(board, move, mark):
    row, col = move
    board[row][col] = mark
    won = any(1 + _count(board, row, col, dr, dc, mark) + _count(board, row, col, -dr, -dc, mark) >= 5 for dr, dc in DIRECTIONS)
    board[row][col] = ""
    return won


def _count(board, row, col, dr, dc, mark):
    total, row, col = 0, row + dr, col + dc
    while 0 <= row < len(board) and 0 <= col < len(board) and board[row][col] == mark:
        total += 1
        row, col = row + dr, col + dc
    return total


def _pattern_score(board, move, mark, opponent):
    row, col = move
    center = len(board) // 2
    score = max(0, len(board) - abs(row - center) - abs(col - center))
    weights = (0, 3, 15, 80, 500, 100000)
    for stone, multiplier in ((mark, 2), (opponent, 1)):
        board[row][col] = stone
        for dr, dc in DIRECTIONS:
            length = min(5, 1 + _count(board, row, col, dr, dc, stone) + _count(board, row, col, -dr, -dc, stone))
            score += weights[length] * multiplier
        board[row][col] = ""
    return score


def _root_score(board, move, mark, opponent, depth, deadline):
    board[move[0]][move[1]] = mark
    score = -_negamax(board, opponent, mark, depth - 1, deadline)
    board[move[0]][move[1]] = ""
    return score


def _negamax(board, turn, other, depth, deadline):
    if depth <= 0 or time.monotonic() >= deadline:
        legal = [(r, c) for r in range(len(board)) for c in range(len(board)) if board[r][c] == ""]
        return max((_pattern_score(board, move, turn, other) for move in _candidates(board, legal)), default=0)
    legal = [(r, c) for r in range(len(board)) for c in range(len(board)) if board[r][c] == ""]
    candidates = sorted(_candidates(board, legal), key=lambda item: _pattern_score(board, item, turn, other), reverse=True)[:6]
    best = -math.inf
    for move in candidates:
        if _wins_after(board, move, turn):
            return 100000 + depth
        board[move[0]][move[1]] = turn
        best = max(best, -_negamax(board, other, turn, depth - 1, deadline))
        board[move[0]][move[1]] = ""
        if time.monotonic() >= deadline:
            break
    return best


def _mcts(board, candidates, mark, opponent, simulations, timeout):
    candidates = sorted(candidates, key=lambda item: _pattern_score(board, item, mark, opponent), reverse=True)[:16]
    wins = {move: 0.0 for move in candidates}
    visits = {move: 0 for move in candidates}
    deadline = time.monotonic() + max(0.05, timeout * 0.8)
    for index in range(simulations):
        if time.monotonic() >= deadline:
            break
        move = candidates[index % len(candidates)] if index < len(candidates) else max(candidates, key=lambda item: wins[item] / max(1, visits[item]) + math.sqrt(2 * math.log(index + 1) / max(1, visits[item])))
        trial = deepcopy(board)
        trial[move[0]][move[1]] = mark
        wins[move] += _rollout(trial, opponent, mark, limit=24)
        visits[move] += 1
    return max(candidates, key=lambda item: (wins[item] / max(1, visits[item]), visits[item]))


def _rollout(board, turn, root, limit):
    other = "white" if turn == "black" else "black"
    for _ in range(limit):
        legal = [(r, c) for r in range(len(board)) for c in range(len(board)) if board[r][c] == ""]
        if not legal:
            return 0.5
        candidates = _candidates(board, legal)
        move = _forced_move(board, candidates, turn, other) or random.choice(candidates)
        board[move[0]][move[1]] = turn
        if any(1 + _count(board, move[0], move[1], dr, dc, turn) + _count(board, move[0], move[1], -dr, -dc, turn) >= 5 for dr, dc in DIRECTIONS):
            return 1.0 if turn == root else 0.0
        turn, other = other, turn
    return 0.5
