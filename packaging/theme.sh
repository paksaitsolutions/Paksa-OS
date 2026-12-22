#!/bin/sh
# Makes the @OS_NAME@ colour schemes, login screen and boot splash from the installed KDE Breeze theme.
# Runs when this package or Breeze is updated, so they always match the KDE version.
set -e
share=/usr/share/@OS_ID@
python3 - <<'P'
accent = "@ACCENT@"
acc = ",".join(str(int(accent[i:i+2], 16)) for i in (1, 3, 5))
for v in ("Light", "Dark"):
    sect, out = "", []
    for line in open(f"/usr/share/color-schemes/Breeze{v}.colors", encoding="utf-8"):
        if line.startswith("["): sect = line.strip()
        k = line.split("=")[0]
        if k in ("DecorationFocus", "DecorationHover"): line = f"{k}={acc}\n"
        elif sect == "[Colors:Selection]" and k == "BackgroundNormal": line = f"{k}={acc}\n"
        elif k.startswith("Name["): continue
        elif k == "Name": line = f"Name=@OS_NAME@ {v}\n"
        elif k == "ColorScheme": line = f"ColorScheme=@OS_ID_CAP@{v}\n"
        out.append(line)
    # KDE only finds schemes whose file name starts with a capital letter.
    open(f"/usr/share/color-schemes/@OS_ID_CAP@{v}.colors", "w", encoding="utf-8").writelines(out)
P
t=/usr/share/sddm/themes/@OS_ID@
mkdir -p "$t"; cp -rLf /usr/share/sddm/themes/breeze/. "$t/"
cp "$share/wallpaper-dark.jpg" "$t/background.jpg"
printf '[General]\ntype=image\nbackground=background.jpg\nshowlogo=hidden\n' > "$t/theme.conf.user"
sed -i 's/^Name=.*/Name=@OS_NAME@/; /^Name\[/d; s/^Theme-Id=.*/Theme-Id=@OS_ID@/' "$t/metadata.desktop"
p=/usr/share/plymouth/themes
cp "$p"/spinner/*.png "$p/@OS_ID@/"; cp "$share/watermark.png" "$p/@OS_ID@/watermark.png"
