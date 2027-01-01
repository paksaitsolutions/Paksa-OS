# Office and PDF

Write letters, calculate, present, sign contracts and read scans. Everything works without an account and without internet.

![LibreOffice Writer on Paksa OS](images/writer.webp)

## Documents, tables and presentations

**LibreOffice** is installed from the start: Writer for texts, Calc for tables and Impress for presentations. It opens and saves Word, Excel and PowerPoint files. Complicated layouts can look a little different, so check important files before you send them on. Macros from files that you download don't run by themselves.

![A budget in LibreOffice Calc](images/calc.webp)

## PDF tools

Open **PDF tools**, or right-click a PDF. Each result is a new file next to the original, and nothing is sent anywhere.

| Tool | What it does |
|---|---|
| Sign | Adds your digital signature. Create one yourself, or use a certificate file (`.p12`, `.pfx`) from your company or a certificate authority |
| Check signatures | Says in plain words who signed, whether the document was changed, and whether a known authority confirms the name |
| Protect with a password | Encrypts the PDF with AES-256 |
| Make text searchable | Recognises the text in scans and photos, on your own computer. Finds out by itself if it is English, Urdu, Arabic, Hindi or Russian; choose German, French, Spanish, Italian, Portuguese or Turkish yourself, unless it is the language of your computer. Urdu works in Naskh letters, not in Nastaliq or handwriting |
| Combine, Make smaller, Arrange pages | Joins PDFs, shrinks them for email, and moves, rotates or removes pages |

- A signature you create yourself proves that a document was not changed. It does not prove who you are, because nobody confirms your name. For that, use a certificate from your company or a certificate authority. Which signatures are legally binding depends on your country.
- Companies with their own certificate authority can put its certificate (PEM format, ending in `.crt`) in `/usr/local/share/ca-certificates/` and run `sudo update-ca-certificates`. **Check signatures** then confirms the names of their staff. This also makes the computer trust websites with certificates from that authority.
- **Check signatures** works offline, so it cannot tell if a certificate was cancelled early.
- Your key is stored encrypted with your signature password in `~/.local/share/paksa/signature/`. Nobody can recover a forgotten password.
- Text recognition can misread letters and numbers. Check amounts and account numbers yourself.

![PDF tools](images/pdf-tools-light.webp)

## Encrypted email

Evolution can sign and encrypt email in both common ways:

- **With a certificate (S/MIME)**, common in companies: import your `.p12` file in Evolution under **Edit → Preferences → Certificates**, then choose it in your account under **Security**.
- **With OpenPGP**, common among private users: create a key pair in **Kleopatra**, exchange public keys with the other person, then choose your key in your Evolution account under **Security**. Kleopatra also encrypts files.

Only the content is encrypted. The subject, sender and receiver stay readable.

## Open files safely

A document from a stranger can be harmful. Right-click it and choose **Open safely**: it then opens locked in, without internet and without your other files. **Remove hidden details** makes a copy of a picture or document without its location, author and similar data.

## Dictate instead of typing

Press **Windows key + H** and speak. See [Speak to type](Paksa-AI#speak-to-type-in-any-app).

## Home budget

**HomeBank** keeps track of income, spending and your budget, on your own computer. It is one of the [optional apps](Application-Catalogue#optional-apps): install it in **Center → Applications**.
