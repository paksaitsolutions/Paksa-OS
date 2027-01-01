# Contributing

Everyone can help: test on your computer, report a problem, improve a text or a translation, design or write code.

## Test on your computer

The most useful help right now. Follow the [checklist](Test-on-a-Real-Computer), and tell us what worked and what didn't. You don't need to know how to program.

## Report a bug

Include:
- What you did, what you expected and what happened.
- Paksa OS version and the source commit/ISO build when known.
- Whether you used a VM or physical machine.
- Hardware model, firmware mode and relevant devices.
- Whether the issue occurred in live mode or after installation.
- Relevant logs with credentials and personal information removed.

## Propose a change

1. Fork the repository and create a focused topic branch.
2. Make one coherent change per pull request.
3. Run `scripts/check.sh`.
4. Run `scripts/check.sh --packages` when package manifest or base configuration changes.
5. Build with `sudo FAST=1 ./build.sh` where practical.
6. Boot and test with `./run-vm.sh`.
7. Describe what changed and exactly what you tested.
8. Include screenshots for desktop or installer changes.

## Security-sensitive changes

Changes to Paksa Guard, policy enforcement, privilege helpers, file operations, update signing, OAuth and credential storage require extra care.

- Preserve explicit user approval for consequential Paksa AI actions.
- Do not add arbitrary shell execution or unbounded path access.
- Keep Guard detection and response behavior documented, including false-positive and false-negative limitations.
- Do not weaken TLS certificate verification or package-signature checks.
- Never commit API keys, OAuth tokens, private signing keys or user data.
- Test security-sensitive behavior in a disposable VM and include negative tests.

## Documentation

Update the relevant `wiki-pages/*.md` page and README when behavior or user-facing claims change. The guides are in `wiki-pages/`, and the home page and design in `website/`. `scripts/build-site.py FOLDER` builds the website. Run `scripts/check.sh` to validate internal links when the Markdown dependency is available.

Use `@OS_NAME@` and `@OS_ID@` placeholders in overlay files so downstream builds can customize the distribution.

## License

By contributing, you agree that your contribution is distributed under the repository's GPL-3.0 license, subject to applicable third-party rights.
