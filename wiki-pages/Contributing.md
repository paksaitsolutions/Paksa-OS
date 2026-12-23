# Contributing

Contributions, issue reports and improvement proposals are welcome.

## Report a bug

Use the repository issue tracker and include what you did, expected result, actual result, whether you used a VM or physical machine, computer/model and relevant hardware, live or installed status, Paksa OS version from **System Settings → About this System**, and relevant logs with secrets and personal data removed.

## Propose a change

The repository's `CONTRIBUTING.md` recommends:

1. Fork the repository and create a topic branch.
2. Make one focused change per pull request.
3. Run `scripts/check.sh`.
4. Build with `sudo FAST=1 ./build.sh` where practical.
5. Boot and test the ISO with `./run-vm.sh`.
6. Explain the change and tests in the pull request.
7. Include screenshots for visual changes.

Use placeholders such as `@OS_NAME@` and `@OS_ID@` in overlay files rather than embedding the Paksa identity into generic files.

## Quality guidelines

- Keep changes reproducible.
- Prefer Ubuntu packages and trusted upstream sources.
- Do not embed API keys, OAuth tokens, private signing keys or user data.
- Keep local AI actions explicitly allowlisted and require confirmation for consequential operations.
- Do not overstate security guarantees.
- Keep user documentation aligned with implemented behavior.
- Test changes in a disposable VM before recommending physical installation.

## Security reports

Do not disclose vulnerabilities in public issues. Use the repository's **Security → Report a vulnerability** feature.