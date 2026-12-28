"""Exact minimum set cover, solved fast in pure Python.

Each instance is a universe of U <= 40 elements and M <= 64 subsets,
held as Python integers used as bitmasks.  The solver

* drops empty, duplicate and dominated subsets (a subset contained in
  another can never help a minimum cover),
* renumbers the elements by increasing degree, then by increasing
  conflict-set size, so the lowest set bit of the uncovered mask is
  always a most-constrained uncovered element,
* takes an upper bound from two greedy covers (plain most-new-elements
  and one weighted by element rarity),
* takes a lower bound from the largest subset sizes and from a packing
  of elements no two of which share a subset (at the root, the largest
  greedy packing over every choice of first element),
* and then, for k = lower bound, lower bound + 1, ..., runs a
  depth-first decision search: can k subsets cover what is left?
  It branches on the subsets covering the lowest uncovered element,
  largest gain first, and prunes with the packing bound, with the sum
  of the k largest subset sizes, and by discarding branches whose gain
  leaves more elements than k - 1 subsets could ever cover.

The graders hand the batch over as a file: the program reads the one
``<id>.in`` file in the input directory (``$MAKEFUN_INPUT_DIR``, else
``/input``) and writes ``<id>.out`` in the output directory
(``$MAKEFUN_OUTPUT_DIR``, else ``/output``).  With no input file it
falls back to standard input and standard output, as the brief says.
"""

import os
import sys

sys.setrecursionlimit(10000)


def solve_one(universe, subsets):
    """Minimum number of subsets covering the universe, or -1."""
    if universe == 0:
        return 0
    full = (1 << universe) - 1
    masks = list({mask for mask in subsets if mask})
    covered = 0
    for mask in masks:
        covered |= mask
    if covered != full:
        return -1

    # Largest first; drop every subset contained in an earlier one.
    masks.sort(key=lambda mask: -mask.bit_count())
    kept = []
    for mask in masks:
        for other in kept:
            if mask & ~other == 0:
                break
        else:
            kept.append(mask)
    masks = kept

    # Renumber elements: rarest first, then smallest conflict set.
    degree = [0] * universe
    conflict = [0] * universe
    for mask in masks:
        rest = mask
        while rest:
            bit = rest & -rest
            element = bit.bit_length() - 1
            degree[element] += 1
            conflict[element] |= mask
            rest ^= bit
    order = sorted(
        range(universe),
        key=lambda element: (degree[element], conflict[element].bit_count()),
    )
    position = [0] * universe
    for new, old in enumerate(order):
        position[old] = new
    renumbered = []
    for mask in masks:
        moved = 0
        rest = mask
        while rest:
            bit = rest & -rest
            moved |= 1 << position[bit.bit_length() - 1]
            rest ^= bit
        renumbered.append(moved)
    masks = renumbered  # still largest first

    covering = [[] for _ in range(universe)]  # subsets holding an element
    conflict = [0] * universe  # elements sharing a subset with it
    for mask in masks:
        rest = mask
        while rest:
            bit = rest & -rest
            element = bit.bit_length() - 1
            covering[element].append(mask)
            conflict[element] |= mask
            rest ^= bit

    # prefix[k]: most elements any k subsets could cover between them.
    prefix = [0]
    for mask in masks:
        prefix.append(prefix[-1] + mask.bit_count())

    def greedy(weight):
        uncovered = full
        count = 0
        while uncovered:
            best = 0
            best_key = -1
            for mask in masks:
                gain = mask & uncovered
                if not gain:
                    continue
                if weight is None:
                    key = gain.bit_count()
                else:
                    key = 0.0
                    rest = gain
                    while rest:
                        bit = rest & -rest
                        key += weight[bit.bit_length() - 1]
                        rest ^= bit
                if key > best_key:
                    best_key = key
                    best = mask
            uncovered &= ~best
            count += 1
        return count

    upper = greedy(None)
    rarity = [1.0 / len(covering[element]) for element in range(universe)]
    weighted = greedy(rarity)
    if weighted < upper:
        upper = weighted

    def packing(uncovered, limit):
        """Elements pairwise sharing no subset: each needs its own."""
        count = 0
        available = uncovered
        while available:
            element = (available & -available).bit_length() - 1
            count += 1
            if count > limit:
                return count
            available &= ~conflict[element]
        return count

    # Root packing bound, strengthened cheaply: the greedy packing
    # depends on its first pick, so try every element as that pick
    # (once per instance) and keep the largest packing found.
    lower = packing(full, universe)
    for element in range(universe):
        seeded = 1 + packing(full & ~conflict[element], universe)
        if seeded > lower:
            lower = seeded
    for count in range(1, len(masks) + 1):
        if prefix[count] >= universe:
            if count > lower:
                lower = count
            break
    if lower >= upper:
        return upper

    def can_cover(uncovered, budget, covering=covering,
                  conflict=conflict, prefix=prefix):
        if not uncovered:
            return True
        if budget <= 0:
            return False
        left = uncovered.bit_count()
        if left > prefix[budget]:
            return False
        # Packing bound, inlined: it runs at every node.
        count = 0
        available = uncovered
        while available:
            element = (available & -available).bit_length() - 1
            count += 1
            if count > budget:
                return False
            available &= ~conflict[element]
        # Branch on the subsets covering the rarest uncovered element,
        # largest gain first; a branch gaining less than `need` leaves
        # more than budget - 1 subsets could cover, so skip it (and,
        # the gains being sorted, everything after it).
        element = (uncovered & -uncovered).bit_length() - 1
        candidates = [((mask & uncovered).bit_count(), mask)
                      for mask in covering[element]]
        candidates.sort(reverse=True)
        need = left - prefix[budget - 1]
        for gain, mask in candidates:
            if gain < need:
                break
            if can_cover(uncovered & ~mask, budget - 1):
                return True
        return False

    for budget in range(lower, upper):
        if can_cover(full, budget):
            return budget
    return upper


def solve_batch(data):
    """One answer per instance in the batch, as text lines."""
    numbers = list(map(int, data.split()))
    if not numbers:
        return ""
    answers = []
    index = 1
    for _ in range(numbers[0]):
        universe, count = numbers[index], numbers[index + 1]
        index += 2
        subsets = []
        for _ in range(count):
            size = numbers[index]
            index += 1
            mask = 0
            for element in numbers[index:index + size]:
                mask |= 1 << element
            index += size
            subsets.append(mask)
        answers.append(str(solve_one(universe, subsets)))
    return "\n".join(answers) + "\n"


def main():
    input_dir = os.environ.get("MAKEFUN_INPUT_DIR") or "/input"
    output_dir = os.environ.get("MAKEFUN_OUTPUT_DIR") or "/output"
    names = []
    if os.path.isdir(input_dir):
        names = sorted(name for name in os.listdir(input_dir)
                       if name.endswith(".in"))
    if names:
        os.makedirs(output_dir, exist_ok=True)
        for name in names:
            with open(os.path.join(input_dir, name), "rb") as handle:
                answer = solve_batch(handle.read())
            target = os.path.join(output_dir, name[:-3] + ".out")
            with open(target, "w") as handle:
                handle.write(answer)
    else:
        sys.stdout.write(solve_batch(sys.stdin.buffer.read()))


if __name__ == "__main__":
    main()
