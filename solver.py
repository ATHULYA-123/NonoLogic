"""
NONOLOGIC v1.1
Explainable Nonogram Solver

Features:
- Cached bitmask pattern generation
- Constraint propagation
- Forced-cell explanations based on candidate agreement
- MRV backtracking
- Branch-aware deduction history
- Unique / multiple / no-solution classification
- Performance statistics
"""

from functools import lru_cache
from time import perf_counter


# ============================================================
# 1. PATTERN GENERATION
# ============================================================

@lru_cache(maxsize=2048)
def generate_patterns(length, clues):
    """Return every valid line arrangement as an integer bitmask."""
    if length < 0:
        return ()

    if not clues:
        return (0,)

    if sum(clues) + len(clues) - 1 > length:
        return ()

    patterns = []

    def generate(index, start, mask):
        if index == len(clues):
            patterns.append(mask)
            return

        block = clues[index]
        remaining = sum(clues[index:]) + len(clues[index:]) - 1
        latest = length - remaining

        for position in range(start, latest + 1):
            block_mask = ((1 << block) - 1) << position
            generate(index + 1, position + block + 1,
                     mask | block_mask)

    generate(0, 0, 0)
    return tuple(patterns)


# ============================================================
# 2. INPUT VALIDATION
# ============================================================

def validate_puzzle(row_clues, col_clues):
    if not isinstance(row_clues, (list, tuple)) or not row_clues:
        raise ValueError("Puzzle must contain at least one row.")

    if not isinstance(col_clues, (list, tuple)) or not col_clues:
        raise ValueError("Puzzle must contain at least one column.")

    rows = len(row_clues)
    cols = len(col_clues)

    for name, clue_list, line_length in (
        ("Row", row_clues, cols),
        ("Column", col_clues, rows),
    ):
        for index, clues in enumerate(clue_list):
            if not isinstance(clues, (list, tuple)):
                raise ValueError(
                    f"{name} {index + 1}: clues must be a list or tuple."
                )

            if any(
                not isinstance(n, int) or isinstance(n, bool) or n <= 0
                for n in clues
            ):
                raise ValueError(
                    f"{name} {index + 1}: clues must be positive integers."
                )

            if clues and sum(clues) + len(clues) - 1 > line_length:
                raise ValueError(
                    f"{name} {index + 1}: clues cannot fit."
                )

    row_total = sum(sum(clues) for clues in row_clues)
    col_total = sum(sum(clues) for clues in col_clues)

    if row_total != col_total:
        raise ValueError(
            "Row and column filled-cell totals do not match."
        )


# ============================================================
# 3. GRID AND BITMASK UTILITIES
# ============================================================

def create_grid(rows, cols):
    return [[None for _ in range(cols)] for _ in range(rows)]


def get_line(grid, index, is_row):
    if is_row:
        return grid[index]
    return [grid[r][index] for r in range(len(grid))]


def update_grid(grid, index, pattern, is_row):
    for position, value in enumerate(pattern):
        if value is None:
            continue

        row, col = (index, position) if is_row else (position, index)
        existing = grid[row][col]

        if existing is not None and existing != value:
            return False

        grid[row][col] = value

    return True


def mask_to_cells(mask, length):
    return [1 if mask & (1 << i) else 0 for i in range(length)]


def filter_patterns(patterns, known):
    known_mask = 0
    known_values = 0

    for position, value in enumerate(known):
        if value is None:
            continue

        known_mask |= 1 << position
        if value == 1:
            known_values |= 1 << position

    return tuple(
        pattern for pattern in patterns
        if (pattern & known_mask) == known_values
    )


def get_forced_cells(patterns, length):
    """Return 1/0 for forced cells and None for unresolved cells."""
    if not patterns:
        return None

    all_mask = (1 << length) - 1
    filled_everywhere = all_mask
    filled_anywhere = 0

    for pattern in patterns:
        filled_everywhere &= pattern
        filled_anywhere |= pattern

    forced = []
    for position in range(length):
        bit = 1 << position
        if filled_everywhere & bit:
            forced.append(1)
        elif not (filled_anywhere & bit):
            forced.append(0)
        else:
            forced.append(None)

    return forced


def get_all_candidates(grid, row_clues, col_clues):
    rows = len(grid)
    cols = len(grid[0])

    row_candidates = []
    col_candidates = []

    for index, clues in enumerate(row_clues):
        patterns = generate_patterns(cols, tuple(clues))
        candidates = filter_patterns(patterns, grid[index])
        if not candidates:
            return None, None
        row_candidates.append(candidates)

    for index, clues in enumerate(col_clues):
        line = get_line(grid, index, False)
        patterns = generate_patterns(rows, tuple(clues))
        candidates = filter_patterns(patterns, line)
        if not candidates:
            return None, None
        col_candidates.append(candidates)

    return row_candidates, col_candidates


# ============================================================
# 4. EXPLAINABLE CONSTRAINT PROPAGATION
# ============================================================

def make_deduction_event(line_name, index, clues, candidates, forced,
                         new_cells, branch_path):
    """Explain why each new cell is forced by all remaining candidates."""
    filled_positions = [i for i, value in enumerate(forced) if value == 1]
    empty_positions = [i for i, value in enumerate(forced) if value == 0]

    return {
        "type": "deduction",
        "line": line_name,
        "index": index + 1,
        "clues": list(clues),
        "candidates_after": len(candidates),
        "new_cells": list(new_cells),
        "filled_positions": filled_positions,
        "empty_positions": empty_positions,
        "reason": (
            "Every remaining valid arrangement agrees on these cells. "
            "Filled cells occur in every candidate; empty cells occur in none."
        ),
        "branch_path": list(branch_path),
    }


def propagate(grid, row_clues, col_clues, stats, branch_path):
    log = []

    while True:
        previous = [row[:] for row in grid]

        row_candidates, col_candidates = get_all_candidates(
            grid, row_clues, col_clues
        )

        if row_candidates is None:
            stats["contradictions"] += 1
            return False, log

        # Analyse rows.
        for index, candidates in enumerate(row_candidates):
            stats["candidate_checks"] += len(candidates)
            forced = get_forced_cells(candidates, len(grid[0]))

            new_cells = [
                (position, value)
                for position, value in enumerate(forced)
                if value is not None and grid[index][position] is None
            ]

            if new_cells:
                log.append(make_deduction_event(
                    "Row", index, row_clues[index], candidates,
                    forced, new_cells, branch_path
                ))

            if not update_grid(grid, index, forced, True):
                stats["contradictions"] += 1
                return False, log

        # Row deductions can constrain columns, so recalculate.
        row_candidates, col_candidates = get_all_candidates(
            grid, row_clues, col_clues
        )

        if row_candidates is None:
            stats["contradictions"] += 1
            return False, log

        # Analyse columns.
        for index, candidates in enumerate(col_candidates):
            stats["candidate_checks"] += len(candidates)
            forced = get_forced_cells(candidates, len(grid))

            new_cells = [
                (position, value)
                for position, value in enumerate(forced)
                if value is not None and grid[position][index] is None
            ]

            if new_cells:
                log.append(make_deduction_event(
                    "Column", index, col_clues[index], candidates,
                    forced, new_cells, branch_path
                ))

            if not update_grid(grid, index, forced, False):
                stats["contradictions"] += 1
                return False, log

        stats["propagation_rounds"] += 1

        if grid == previous:
            return True, log


# ============================================================
# 5. SOLUTION VALIDATION
# ============================================================

def line_runs(cells):
    runs = []
    count = 0
    for cell in cells:
        if cell == 1:
            count += 1
        elif count:
            runs.append(count)
            count = 0
    if count:
        runs.append(count)
    return runs


def verify_solution(grid, row_clues, col_clues):
    if any(cell is None for row in grid for cell in row):
        return False

    if any(line_runs(row) != list(clue)
           for row, clue in zip(grid, row_clues)):
        return False

    for col_index, clue in enumerate(col_clues):
        column = [grid[row][col_index] for row in range(len(grid))]
        if line_runs(column) != list(clue):
            return False

    return True


def is_solved(grid):
    return all(cell is not None for row in grid for cell in row)


# ============================================================
# 6. BRANCH-AWARE BACKTRACKING + MRV
# ============================================================

def search(grid, row_clues, col_clues, solutions, history, stats,
           branch_path=(), limit=2):
    if len(solutions) >= limit:
        return

    stats["search_nodes"] += 1

    valid, deductions = propagate(
        grid, row_clues, col_clues, stats, branch_path
    )
    history.extend(deductions)

    if not valid:
        history.append({
            "type": "branch_result",
            "branch_path": list(branch_path),
            "result": "contradiction",
            "message": "This branch has no valid continuation.",
        })
        return

    if is_solved(grid):
        if verify_solution(grid, row_clues, col_clues):
            solutions.append([row[:] for row in grid])
            history.append({
                "type": "solution",
                "branch_path": list(branch_path),
                "solution_number": len(solutions),
                "message": "A complete grid passed row and column clue verification.",
            })
        else:
            stats["contradictions"] += 1
            history.append({
                "type": "branch_result",
                "branch_path": list(branch_path),
                "result": "verification_failed",
                "message": "Completed grid failed clue verification.",
            })
        return

    row_candidates, col_candidates = get_all_candidates(
        grid, row_clues, col_clues
    )

    if row_candidates is None:
        stats["contradictions"] += 1
        return

    choices = []

    for index, candidates in enumerate(row_candidates):
        if len(candidates) > 1:
            choices.append((len(candidates), True, index, candidates))

    for index, candidates in enumerate(col_candidates):
        if len(candidates) > 1:
            choices.append((len(candidates), False, index, candidates))

    if not choices:
        return

    # Minimum Remaining Values: branch on the most constrained unresolved line.
    _, is_row, index, candidates = min(choices, key=lambda item: item[0])
    line_name = "Row" if is_row else "Column"

    for candidate_number, candidate in enumerate(candidates, 1):
        if len(solutions) >= limit:
            break

        child_path = tuple(branch_path) + (
            f"{line_name} {index + 1}, candidate {candidate_number}",
        )

        branch = [row[:] for row in grid]
        line_length = len(grid[0]) if is_row else len(grid)
        forced = mask_to_cells(candidate, line_length)

        stats["branches"] += 1
        history.append({
            "type": "branch",
            "line": line_name,
            "index": index + 1,
            "candidate_number": candidate_number,
            "candidate_count": len(candidates),
            "arrangement": forced,
            "branch_path": list(child_path),
            "message": "Assume this candidate arrangement and test its consequences.",
        })

        if update_grid(branch, index, forced, is_row):
            before = len(solutions)
            search(
                branch, row_clues, col_clues, solutions, history, stats,
                child_path, limit
            )

            if len(solutions) == before:
                history.append({
                    "type": "branch_result",
                    "branch_path": list(child_path),
                    "result": "rejected",
                    "message": "This candidate did not produce a valid solution.",
                })


# ============================================================
# 7. STATUS AND DISPLAY
# ============================================================

def get_status(solutions, solution_limit=2):
    if len(solutions) == 0:
        return "NO SOLUTION"

    if len(solutions) >= 2:
        return "MULTIPLE SOLUTIONS (at least 2)"

    if solution_limit == 1:
        return "SOLUTION FOUND (uniqueness not checked)"

    return "UNIQUE SOLUTION"


def display_grid(grid):
    for row in grid:
        print("".join(
            "#" if cell == 1 else "." if cell == 0 else "?"
            for cell in row
        ))


# ============================================================
# 8. MAIN SOLVER
# ============================================================

def solve_nonogram(row_clues, col_clues, solution_limit=2):
    if not isinstance(solution_limit, int) or isinstance(solution_limit, bool) \
            or solution_limit < 1:
        raise ValueError("solution_limit must be a positive integer.")

    validate_puzzle(row_clues, col_clues)

    grid = create_grid(len(row_clues), len(col_clues))
    solutions = []
    history = []

    stats = {
        "search_nodes": 0,
        "candidate_checks": 0,
        "branches": 0,
        "contradictions": 0,
        "propagation_rounds": 0,
    }

    start = perf_counter()
    search(
        grid, row_clues, col_clues, solutions, history, stats,
        branch_path=(), limit=solution_limit
    )
    stats["execution_time"] = perf_counter() - start
    stats["pattern_cache"] = generate_patterns.cache_info()

    return solutions, history, stats


# ============================================================
# 9. COMMAND-LINE DEMO
# ============================================================

if __name__ == "__main__":
    row_clues = [[1], [3], [5], [3], [1]]
    col_clues = [[1], [3], [5], [3], [1]]

    try:
        solutions, history, stats = solve_nonogram(row_clues, col_clues)

        print("\nNONOLOGIC v1.1")
        print("================")
        print("\nSTATUS:", get_status(solutions))

        if solutions:
            print("\nSOLUTION:")
            display_grid(solutions[0])

        print("\nEXPLANATION HISTORY")
        print("-------------------")

        for step, item in enumerate(history, 1):
            path = " > ".join(item.get("branch_path", []))
            prefix = f"[{path}] " if path else ""

            if item["type"] == "deduction":
                print(f"\nSTEP {step}: {prefix}{item['line']} {item['index']}")
                print("Clues:", item["clues"])
                print("Remaining candidates:", item["candidates_after"])
                print("New cells:", item["new_cells"])
                print("Reason:", item["reason"])

            elif item["type"] == "branch":
                print(
                    f"\nSEARCH: {prefix}{item['line']} {item['index']} - "
                    f"candidate {item['candidate_number']}/"
                    f"{item['candidate_count']}"
                )
                print("Assumed arrangement:", item["arrangement"])

            else:
                print(f"\n{item['type'].upper()}: {prefix}{item['message']}")

        print("\nPERFORMANCE")
        print("------------")
        print("Solutions found:", len(solutions))
        print("Search nodes:", stats["search_nodes"])
        print("Branches:", stats["branches"])
        print("Contradictions:", stats["contradictions"])
        print("Propagation rounds:", stats["propagation_rounds"])
        print("Candidate checks:", stats["candidate_checks"])
        print(f"Execution time: {stats['execution_time']:.6f} seconds")
        print("Pattern cache:", stats["pattern_cache"])

    except ValueError as error:
        print("\nPUZZLE ERROR:", error)