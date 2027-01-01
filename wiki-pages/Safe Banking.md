# Safe Banking

Opens your bank in a locked window of its own, and refuses while someone else could see or control your screen. It is made against fake bank sites and phone scams.

![Safe banking before a bank is added](images/safe-banking.webp)

## Set it up once

1. Open **Safe banking** from the start menu and choose **Add a bank**.
2. Type the address from your bank card or from a letter of the bank. Don't take it from a message, an email or a search.
3. From now on, always open your bank from here.

## What it does

- The bank opens in its own locked browser window: no add-ons, no saved passwords or history, and none of your files. Only the bank's own site opens, so a fake site from a message or a search can't take its place. Certificate warnings can't be skipped.
- It does not open while someone else could see or control the screen: a remote-control program such as AnyDesk, TeamViewer or RustDesk is running, or another app can see the screen, as in a video call or a screen recording. If that starts later, the bank's window is closed within seconds. This stops a common phone scam.
- It also waits if Guard has frozen a suspicious program and you have not decided about it yet.
- When you add a bank, addresses with look-alike letters are refused, and an address that is almost the same as a bank you already saved gives a warning.
- Statements that you download are kept in **Bank documents** inside your Documents folder.

## Good to know

- The list of banks starts empty on purpose. The green bar in the window shows the name of the bank's site.
- Nothing is remembered, so some banks ask for a code at each login or see the computer as new. You can copy passwords from KeePassXC.
- If a page is blocked that belongs to your bank or card, add its site under **Change**, in **Other sites it needs**. The common “I'm not a robot” checks are already allowed.
- Networks that open encrypted connections to inspect them, as some companies do, don't work with it.

## Limits

It can't protect a computer that an attacker already controls. A harmful program that already runs in your account could change the saved address or imitate the window, so look at the green bar. Only known remote-control programs are recognised.

> Your bank never asks you to share your screen, install a program, move money to a “safe account”, or tell anyone a password or code. If someone does, hang up and call the number on your bank card.
