# Contributing to Paksa OS

## Report a bug

Open an issue with:

- What you did, what you expected and what happened
- Whether you were using a virtual machine or a real computer, and which model
- Whether it happened in the live session or after installing
- The Paksa OS version, shown in **System Settings → About this System**

Check logs for passwords or personal details before posting them.

## Propose a change

1. Fork the repository and create a branch.
2. Make one change per pull request.
3. Run `scripts/check.sh`. GitHub runs the same checks on every change.
4. Build with `sudo FAST=1 ./build.sh` and start the ISO with `./run-vm.sh`.
5. In the pull request, say what you changed and how you tested it. Add a screenshot for visual changes.

Use `@OS_NAME@` and `@OS_ID@` instead of writing the name directly in `overlay/`, so that others can build their own version.

By contributing, you agree that your work is licensed under the GPL-3.0.
