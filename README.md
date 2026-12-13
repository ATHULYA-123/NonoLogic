# NonoLogic
### Where logic becomes visible.

NonoLogic is an explainable Nonogram solver. It explores how a puzzle can be solved not only by finding a completed grid, but by recording the deductions and search decisions that lead there.

This project began with a personal fascination for Nonograms: the satisfying moment when a grid stops looking random and starts revealing its structure. I wanted to understand how a computer could follow that same chain of reasoning — and show *why* each move is valid.

## What it does

- Generates valid line arrangements using cached integer bitmasks.
- Filters candidates against cells already known.
- Finds forced filled and empty cells by comparing all remaining candidates.
- Repeats row and column constraint propagation.
- Uses Minimum Remaining Values (MRV) to choose a constrained line when search is needed.
- Records deductions, assumptions, branch paths and contradictions.
- Verifies completed grids against every row and column clue.
- Classifies results as no solution, unique solution, or multiple solutions (at least two).

## How the reasoning works

For a line of length 5 with clue `[3]`, the valid arrangements are:

```text
###..
.###.
..###
```

The first and third cells are not both guaranteed, but the middle cell is filled in every candidate. NonoLogic identifies such agreement and marks that cell as forced.

It applies this idea across rows and columns until propagation stops. If unresolved cells remain, it branches on the line with the fewest remaining candidates (MRV), then tests the consequences.

## Run it

Requires Python 3.10+ and uses only the Python standard library.

```bash
python solver.py
```

The file includes a small 5×5 demonstration puzzle. The solver can also be imported:

```python
from solver import solve_nonogram, get_status

row_clues = [[1], [3], [5], [3], [1]]
col_clues = [[1], [3], [5], [3], [1]]

solutions, history, stats = solve_nonogram(row_clues, col_clues)

print(get_status(solutions))
print(solutions[0] if solutions else "No solution")
print(history)
print(stats)
```

## Project structure

```text
NonoLogic/
├── solver.py
├── README.md
├── docs/
│   └── PROJECT_STORY.md
└── site/
    └── index.html
```

## Current scope and limitations

This repository currently contains the solver core and its command-line demonstration. A polished interactive interface and a dedicated automated test suite are planned additions; they are not included in this initial public commit.

Pattern generation materializes all valid arrangements for a line. For long lines with many small clue blocks, the number of candidates can grow rapidly. Large-puzzle performance has not yet been benchmarked, and the current solver does not impose a time or search-node limit.

## Roadmap

- [ ] Add a Streamlit interface for puzzle entry and visual solving.
- [ ] Add automated unit tests and regression puzzles.
- [ ] Make deduction explanations more granular and visual.
- [ ] Add search/resource limits for difficult puzzles.
- [ ] Benchmark across puzzle sizes and candidate densities.
- [ ] Add examples showing propagation versus branching.

## Why “NonoLogic”?

A Nonogram is a logic puzzle built from constraints. NonoLogic is my attempt to make the reasoning behind those constraints visible — one candidate, one deduction, one decision at a time.

---

**NonoLogic — Where logic becomes visible.**
