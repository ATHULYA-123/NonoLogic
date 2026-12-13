# The story behind NonoLogic

I discovered Nonograms and quickly became fascinated by the way a collection of small numerical clues could reveal an entire image. What interested me most was not just completing the puzzle. It was the reasoning: how one deduction changes the possibilities elsewhere, and how a seemingly stuck grid can become solvable after a careful sequence of constraints.

That led to a question:

**Could I build a program that solves a Nonogram and explains why it made each move?**

NonoLogic grew from that question.

## The idea

A conventional solver can return a completed grid. NonoLogic is designed to expose more of the process:

- What arrangements are possible for a line?
- Which cells are shared by every remaining arrangement?
- What changes when a row constrains a column?
- When does deduction stop being enough?
- Which assumption was explored, and what contradiction rejected it?

The goal is to make the logic inspectable rather than treating the answer as a black box.

## The current algorithm

1. **Generate line patterns.** Each clue sequence is expanded into valid arrangements, represented as integer bitmasks.
2. **Filter candidates.** Known filled and empty cells eliminate incompatible patterns.
3. **Find forced cells.** A cell is filled if it appears in every remaining candidate; it is empty if it appears in none.
4. **Propagate constraints.** Row deductions constrain columns, and column deductions constrain rows. The process repeats until no cell changes.
5. **Search when needed.** If the grid remains unresolved, Minimum Remaining Values selects the row or column with the fewest candidates. The solver explores candidates and records branch paths.
6. **Verify.** A completed grid is checked against all original row and column clues.

## What I want to improve

The current implementation is a working solver core, not a claim of optimal performance on every puzzle size. Pattern generation can consume substantial memory when a line has many valid arrangements. I want to measure that behaviour, add explicit resource limits, and make the explanation timeline more visual.

The next step is an interface where someone can enter clues, watch the grid evolve, and inspect the reasoning behind each deduction.

## The personal part

I like mathematics most when an abstract rule becomes something I can see. Nonograms gave me that feeling in a very tangible way. NonoLogic is a small project built around that curiosity — part puzzle, part algorithm, and part attempt to make reasoning visible.

**Where logic becomes visible.**
