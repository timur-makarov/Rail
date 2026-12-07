"""The calculator."""

import sys


def main(argv: list[str]) -> int:
    op, a, b = argv[0], int(argv[1]), int(argv[2])
    if op == "add":
        print(a + b)
        return 0
    if op == "mul":
        print(a * b)
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
