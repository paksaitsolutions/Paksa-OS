# Device Setup & Recovery Wizard

Status: structured diagnosis engine integrated into Device Doctor; guided repair history remains planned  
Target: Paksa OS Center / Device Doctor  
Scope: guided setup and recovery for printers and Bluetooth devices

## Purpose

Give non-technical users one place to diagnose common printer and Bluetooth problems, understand the likely cause, apply a narrowly scoped repair with approval, and verify the result. This is an orchestration layer over existing Device Doctor capabilities, not a second hardware-detection or repair engine.

## Entry points

- Paksa OS Center: **Devices → Setup & Recovery**
- Device Doctor: **Open recovery assistant**
- Contextual entry points from printer queue and Bluetooth device diagnostics.

The wizard must work without Paksa AI or a cloud connection. AI may explain a finding, but it is not the authority for diagnosis, permissions, or repair execution.

## User journey

1. **Choose a device or problem.** Show detected printers and Bluetooth adapters/devices, plus a manual category when discovery is unavailable.
2. **Inspect.** Run read-only checks and show exactly which checks ran, their evidence, and any unavailable checks.
3. **Explain.** Present one likely cause at a time, confidence (high/medium/low), and the evidence supporting it. Do not present a guess as a confirmed fault.
4. **Propose a repair.** Describe the exact operation, expected impact, and any interruption or data-loss risk.
5. **Approve.** Require explicit confirmation for every state-changing operation. No bundled hidden actions.
6. **Apply.** Call an existing, narrowly scoped privileged helper or desktop settings application. Never construct a shell command from device names, user input, or diagnostic output.
7. **Verify.** Re-run the relevant read-only checks and, where appropriate, ask the user to print a test page or confirm pairing in the desktop UI.
8. **Record.** Store a local, bounded recovery history with timestamp, device identity (minimize serials), checks, approved action identifier, and verification outcome.

## Diagnostic workflows

### Printers

Read-only checks should cover:

- CUPS service availability and socket reachability.
- CUPS queue state, accepting-jobs state, and reported reasons.
- USB visibility and bound kernel driver.
- Network reachability only for the selected printer address; do not scan the LAN.
- Driverless IPP Everywhere/AirPrint capability where advertised.
- Installed backend/filter availability and recent relevant CUPS errors.
- Whether a queue already exists for the selected device.

Suggested explanations include service unavailable, queue paused, printer unreachable, consumables/paper/cover warning, unsupported backend, and missing driver. Evidence must be displayed with each explanation.

Approved repair actions may include starting/restarting the CUPS service, resuming a paused queue, clearing a selected failed job after warning, opening the packaged printer setup UI, or opening the printer's properties. Preserve queued jobs by default. Never download, compile, or execute a third-party driver automatically.

Verification must check service state, queue state and device reachability again. A test page is always user-initiated.

### Bluetooth

Read-only checks should cover:

- Adapter presence and rfkill state.
- Bluetooth service state.
- Controller power and discoverability state.
- Device paired/trusted/connected state as exposed by BlueZ.
- Relevant recent BlueZ errors.
- Audio profile/routing status only when the selected device is an audio device.

Suggested explanations include no adapter detected, radio blocked, service unavailable, adapter powered off, pairing not completed, device out of range, and connected device with an audio-routing problem.

Approved repair actions may include unblocking the radio, starting/restarting the Bluetooth service, powering the selected adapter, or opening KDE Bluetooth Settings. Pairing, trusting, connecting, removing a device, and entering a PIN/passkey remain user-driven in the desktop UI. Never auto-trust or silently pair a device.

Verification must re-read adapter and device state. A successful command dispatch alone is not proof of a successful connection.

## Safety and privacy requirements

- Default diagnostics are read-only.
- No arbitrary shell execution and no shell interpolation.
- Use fixed action identifiers and validated typed parameters.
- Privileged operations must go through existing Polkit-authorized helpers; do not add a broad root daemon API.
- Never fetch or execute driver installers automatically.
- Do not expose Wi-Fi credentials, Bluetooth link keys, or full hardware serial numbers in logs.
- Do not scan other network devices. Probe only an explicitly selected printer.
- Keep recovery history local, bounded, and inspectable by the user.
- Every repair has a cancellation path where technically safe.
- If a check or verification is unavailable, report **Not verified**, not **Fixed**.

## Proposed internal interface

The first structured diagnosis layer is implemented in `device_recovery.py` and is now displayed by Device Doctor alongside the existing detailed report. It maps current read-only observations to stable check IDs, confidence levels, diagnosis IDs and supporting evidence. It does not execute repairs or turn unavailable data into a confirmed fault. The remaining wizard interface and recovery history are still planned.\n\nThe target UI should consume structured results rather than parse terminal output:

- `DeviceSummary`: stable local ID, kind, display name, connection type, availability.
- `DiagnosticCheck`: check ID, status (pass/warn/fail/unavailable), safe evidence, timestamp.
- `Diagnosis`: cause ID, confidence, supporting check IDs, explanation key.
- `RepairProposal`: fixed action ID, typed parameters, impact text, confirmation requirement.
- `RepairResult`: dispatched, completed, failed, cancelled, or unsupported; include a safe reason code.
- `VerificationResult`: verified, not_verified, or failed, with the checks that support the result.

The UI must not infer success from `dispatched` or `completed`; only a successful post-action verification may display **Fixed**.

## Implementation sequence

1. Inventory and reuse existing printer, Bluetooth, and Device Doctor checks.
2. Define shared result types and stable diagnosis/action identifiers.
3. Implement the read-only inventory and diagnostic orchestration.
4. Add printer diagnosis mappings and verification.
5. Add Bluetooth diagnosis mappings and verification.
6. Connect only existing approved repair helpers; add no new privileged surface unless a specific missing operation is demonstrated.
7. Add recovery history and accessible UI states.
8. Add unit tests for diagnosis mapping, unsafe input rejection, action authorization, cancellation, and verification failures.
9. Run repository validation and test in a disposable VM with USB and virtual/network printer and Bluetooth test scenarios.

## Acceptance criteria

- A user can diagnose a missing/offline printer and a Bluetooth adapter/pairing issue without using a terminal.
- Every diagnosis shows its evidence and distinguishes confirmed facts from likely causes.
- All changes require an explicit per-action approval.
- The wizard never downloads or executes third-party drivers and never auto-pairs/trusts Bluetooth devices.
- Existing queues, saved devices, and unrelated network settings are preserved.
- A repair is labelled successful only after a fresh verification check.
- Diagnostics still work without internet access, cloud AI, or an API key.
- Automated tests cover success, partial data, unavailable checks, malformed device input, denied approval, failed repair, and failed post-repair verification.
