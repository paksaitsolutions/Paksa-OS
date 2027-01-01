# Paksa OS for Business

One system for the office, the branch and the home office: staff log in with their company account, IT sees every computer in one window, and sensitive work can stay on the computer. It is free software, without a price per device.

![The security page of Paksa OS Center](images/security-light.webp)

## What IT gets

| | |
|---|---|
| **Company console** | All computers in one window: alerts, missing protections, waiting updates, encryption. Cut off an attacked computer with one order |
| **Company logins** | Staff log in with Active Directory, also without a connection for as many days as you allow |
| **Policy** | USB storage, camera, websites, online AI, screen lock and who can log in, for each group of computers |
| **Strict rules** | One setting applies [security rules after the CIS Benchmark](Security-Benchmark) for passwords, logins and the network |
| **Logs** | Security events go encrypted to your own server, where your monitoring can use them |
| **Attack detection** | [Paksa Guard](Paksa-Guard) freezes programs that behave like ransomware or are controlled from outside |

Set-up and every setting: [Company Controls](Company-Controls).

## What staff get

- **Office that opens what others send:** Word, Excel and PowerPoint files, mail and calendar for Microsoft 365 and Google accounts.
- **Contracts without paper:** [sign PDFs](Office-and-PDF#pdf-tools) with the certificate of your company, and check the signatures of others.
- **A private AI:** it writes and summarises on the computer itself, so confidential text doesn't leave it, even where online AI is blocked.
- **Less routine:** [automations](Daily-Jobs) file invoices, make PDFs and write the weekly report.

## Built so that it can't be turned against you

- The console can set rules, cut off or reconnect a computer, install updates and lock screens. **It deliberately can't run commands or read files.**
- Every order is signed for one computer. The part that the network can reach doesn't have the key.
- Computers accept no connections from the network for this. They call the console, and only the one whose certificate they know.
- Staff can see in the Center that the company looks after the computer. It doesn't report files, websites, messages or who is logged in.

## What you should know before you start

We would rather tell you now than have you find out later:

- Version 1.0 is **in early development**. Start with a pilot on a few computers that are not critical.
- Company logins are tested with Samba Active Directory, and not yet with Windows Server. Microsoft Entra ID without a domain is not supported.
- The console is tested between two virtual machines and with a simulated list of 1,000 computers, and not yet with many real ones.
- There is no certificate from CIS or another body, and no independent security test yet. Your auditors have to judge your own computers.
- Windows programs that your business depends on may not work. Test them first.

## How to run a pilot

1. Choose three to five computers and people with different work.
2. [Test the hardware](Test-on-a-Real-Computer) from a USB stick.
3. Install with disk encryption, and [join the domain](Company-Controls#company-logins-active-directory).
4. Open the [console](Company-Controls#company-console) and start with the standard level. Switch to strict when everything works.
5. Send the logs to your server, and agree on who reads the alerts and what happens with a frozen program.
6. Practise the emergency: cut a computer off, connect it again, and get files back from a backup.

Questions, or help for your company? [Open a discussion or report on GitHub](https://github.com/paksaitsolutions/Paksa-OS/issues).
