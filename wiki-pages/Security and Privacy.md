# Security and Privacy

Paksa OS is protected from the first start, tells you in plain words what is going on, and keeps your data on your computer. No system can stop every attack, so this page also says what it can't do.

![The security page of Paksa OS Center](images/security-light.webp)

## What protects you

### Against attacks from outside

- **Firewall:** blocks incoming connections from the start.
- **Security updates** install by themselves. Every package is signed and checked.
- **Safe start:** with Secure Boot, the computer starts only signed software. You can also [lock the startup menu](Paksa-Guard#startup-menu-lock).
- **Login:** after too many wrong passwords the account is locked for a few minutes. New passwords need 12 characters.
- **Hardened kernel:** rarely used drivers and network protocols are off, and a program can't simply read the memory of another one.

### Against harmful programs and files

- **[Paksa Guard](Paksa-Guard)** notices signs of an attack, such as ransomware, and freezes the program until you decide.
- **AppArmor** keeps services and apps within their limits.
- **Open safely:** right-click a strange document, and it opens without internet and without your other files.
- **Virus scan** for any file or folder, and for every download with an [automation](Daily-Jobs#automations-when-this-happens-do-that).
- **Safer office files:** macros from strangers don't run, and documents don't load anything from the internet.
- **Apps** come from signed sources, and not from websites.

### On the web

- **Firefox** comes straight from Mozilla, prefers encrypted pages, blocks trackers and includes uBlock Origin against harmful advertising.
- **[Safe Banking](Safe-Banking)** opens your bank in a locked window, and stops when someone could see your screen.
- **Block dangerous sites** is optional, because the free Quad9 service then sees the names of the sites you visit.

### If something goes wrong

- **Encrypted disk:** nobody can read a lost or stolen laptop. Choose it when you install.
- **[Backup](Backup):** encrypted and daily, with older versions, so that ransomware doesn't take your only copy. Unplug the drive afterwards.
- **KeePassXC** gives every account its own strong password.

## Your privacy

- **Paksa OS collects nothing about you.** There is no tracking and no account.
- **The private AI and the private voice work on your computer.** They have no network access at all.
- **An online AI is your choice.** Only then do your words and the files you attach go to OpenAI.
- **This website** uses no cookies, no trackers and nothing from other companies.

What still uses the internet: updates from Ubuntu, Mozilla and us, downloads that you start, and the apps and websites that you use. A computer that belongs to a company can send events and its state to that company, and the Center shows that.

## What it can't do

- It can't promise that a computer is safe. A green sign means that a protection is on, and not that no attacker ever got in.
- Guard watches certain signs, and not every program and file. It doesn't replace the security team or the monitoring of a large company.
- Nothing helps if you give your password to someone, or allow a program that you don't know.
- The project has not been tested by an independent security company yet, and has no certificate. Our [own check against the CIS Benchmark](Security-Benchmark) is public, with everything that is not met.

## Five things you can do

1. Encrypt the disk when you install.
2. Use KeePassXC, with a different password for each account.
3. Make a backup, and unplug the drive afterwards.
4. Let the updates restart the computer when it asks.
5. Read what Guard tells you before you choose **Let it continue**.

## Found a weakness?

Please don't write about it in public. Use **Security → Report a vulnerability** on [GitHub](https://github.com/paksaitsolutions/Paksa-OS/security), with the steps and the effect. See our [security policy](https://github.com/paksaitsolutions/Paksa-OS/blob/main/SECURITY.md).

Engineers can read the [security engineering programme](https://github.com/paksaitsolutions/Paksa-OS/blob/main/docs/SECURITY-ENGINEERING-PROGRAMME.md), with the threat model and the tests that a release has to pass.
