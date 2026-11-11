import random

import chess
import chess.engine


def choose_move(position_fen: str, level: dict, stockfish: dict) -> tuple[dict[str, str], int | None]:
    board = chess.Board(position_fen)
    legal = list(board.legal_moves)
    if not legal:
        raise ValueError("position has no legal moves")
    engine = None
    try:
        engine = chess.engine.SimpleEngine.popen_uci(stockfish["binary_path"], timeout=5)
        engine.configure({"Threads": stockfish["threads"], "Hash": stockfish["hash_mb"], "Skill Level": level["skill_level"]})
        limit = chess.engine.Limit(time=level["movetime_ms"] / 1000, depth=level.get("depth"))
        result = engine.play(board, limit)
        if result.move not in legal:
            raise RuntimeError("Stockfish returned an illegal move")
        evaluation = None
        try:
            info = engine.analyse(board, chess.engine.Limit(time=min(0.05, level["movetime_ms"] / 1000)))
            score = info["score"].pov(board.turn).score(mate_score=100000)
            evaluation = int(score) if score is not None else None
        except Exception:
            pass
        return {"uci": result.move.uci()}, evaluation
    except Exception:
        return {"uci": random.choice(legal).uci()}, None
    finally:
        if engine is not None:
            try:
                engine.quit()
            except Exception:
                pass
