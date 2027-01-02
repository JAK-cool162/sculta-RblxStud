# How chess engines work

[how-chess-engines-work.mp4](how-chess-engines-work.mp4): a vertical, narrated 3D explainer of about a minute. Mia asks, Bit answers, and a real Stockfish vs Torch game is played out on the board. It uses the cast, rooms and tools of [what-is-ai](../what-is-ai/README.md); the commands are the same, with `chess_film.py` in place of `film.py`. It also needs `pip install chess`.

| File | What it is |
|---|---|
| `chess_models.py` | The chess set, board, search tree and signs |
| `chess_film.py` | Script, scenes and the move-by-move replay. Every move is checked for legality as it loads |
| `game.json` | The game, and Stockfish 19's score (depth 16) after each move |

## Where the facts come from

| In the film | Source |
|---|---|
| The game: Stockfish 1-0 Torch, CCC 22 Rapid, 15 March 2024 | [Rama Chess](https://ramachess.com/articles/torch-vs-stockfish/) |
| 197,281 ways to play two moves each | Counted with `python-chess` (20, 400, 8902, 197281) |
| Skipping moves that are already refuted | [Chess Programming Wiki: Alpha-Beta](https://chessprogramming.org/Alpha-Beta) |
| The network that scores positions, and its training on millions of them | [Stockfish blog](https://stockfishchess.org/blog/2020/introducing-nnue-evaluation/) |
| Torch beat Stockfish 257.5-242.5 in the CCC 26 Rapid final | [Chess.com](https://www.chess.com/news/view/torch-wins-computer-chess-championship-over-stockfish) |
