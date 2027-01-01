#!/usr/bin/env python3
"""Allocate a Paksa ISO version from the new versioned workflow run number."""
import argparse
import re


def version_for_run(number):
    """1 -> 2.0.1, 9 -> 2.0.9, 10 -> 3.0.0; reruns reuse the number."""
    if type(number) is not int or not 1 <= number <= 999999999:
        raise ValueError("build number must be a positive integer up to 999999999")
    major, patch = divmod(number, 10)
    return f"{2 + major}.0.{patch}"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_number")
    args = parser.parse_args()
    if not re.fullmatch(r"[1-9][0-9]{0,8}", args.run_number):
        parser.error("invalid workflow run number")
    print(version_for_run(int(args.run_number)))


if __name__ == "__main__":
    main()
