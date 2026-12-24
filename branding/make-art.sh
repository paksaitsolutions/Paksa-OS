#!/bin/bash
# Draws the logo, wallpapers and boot/installer images. Colours come from config/os.conf.
# Replace anything in branding/custom/ (same file names) to use your own artwork instead.
set -euo pipefail
cd "$(dirname "$0")"; source ../config/os.conf; mkdir -p out custom
LIGHTER=$(convert -depth 8 "xc:$ACCENT" -modulate 135,85 -depth 8 -format '#%[hex:p{0,0}]' info: | cut -c1-7)
DARKER=$(convert -depth 8 "xc:$ACCENT" -modulate 62,110 -depth 8 -format '#%[hex:p{0,0}]' info: | cut -c1-7)

logo() { # $1=file; three plain shapes, because KDE's icon renderer ignores masks
cat > "$1" <<S
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 64 64" width="64" height="64">
<defs><linearGradient id="g" gradientUnits="userSpaceOnUse" x1="4" y1="14" x2="60" y2="50"><stop offset="0" stop-color="$LIGHTER"/><stop offset="1" stop-color="$DARKER"/></linearGradient></defs>
<g transform="rotate(20 32 32)" fill="url(#g)">
<path d="M29 4.2A28 28 0 0 0 29 59.8A17 28 0 0 1 29 4.2Z"/>
<path d="M32 4A14 28 0 0 0 32 60A7 28 0 0 0 32 4Z"/>
<path d="M35 4.2A28 28 0 0 1 35 59.8A10 28 0 0 0 35 4.2Z"/>
</g></svg>
S
}
logo out/logo.svg

wallpaper() { # name skytop skymid glow planet rim lineopacity
local lines="" a rx
for a in 10 20 30 40 50 60 70 80 90; do
  rx=$(awk -v a=$a 'BEGIN{printf "%.0f",2700*sin(a*3.14159265/180)}')
  lines+="<ellipse cx='0' cy='0' rx='$rx' ry='2700'/>"
done
cat > out/$1.svg <<S
<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 3840 2160" width="3840" height="2160">
<defs>
<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="$2"/><stop offset=".75" stop-color="$3"/></linearGradient>
<radialGradient id="glow" gradientUnits="userSpaceOnUse" cx="2750" cy="1480" r="1750" gradientTransform="translate(0 740) scale(1 .5)"><stop offset="0" stop-color="$4" stop-opacity=".95"/><stop offset=".35" stop-color="$4" stop-opacity=".38"/><stop offset="1" stop-color="$4" stop-opacity="0"/></radialGradient>
<radialGradient id="air" gradientUnits="userSpaceOnUse" cx="1700" cy="4050" r="2900"><stop offset=".93" stop-color="$6" stop-opacity=".55"/><stop offset="1" stop-color="$6" stop-opacity="0"/></radialGradient>
<linearGradient id="rim" gradientUnits="userSpaceOnUse" x1="200" y1="0" x2="3840" y2="0"><stop offset="0" stop-color="$6" stop-opacity=".1"/><stop offset=".7" stop-color="#fff"/><stop offset="1" stop-color="$6" stop-opacity=".4"/></linearGradient>
<linearGradient id="fade" gradientUnits="userSpaceOnUse" x1="0" y1="1350" x2="0" y2="2160"><stop offset="0" stop-color="#fff"/><stop offset="1" stop-color="#fff" stop-opacity=".12"/></linearGradient>
<mask id="f"><rect width="3840" height="2160" fill="url(#fade)"/></mask>
</defs>
<rect width="3840" height="2160" fill="url(#sky)"/>
<rect width="3840" height="2160" fill="url(#glow)"/>
<circle cx="1700" cy="4050" r="2900" fill="url(#air)"/>
<circle cx="1700" cy="4050" r="2700" fill="$5"/>
<g mask="url(#f)"><g transform="translate(1700 4050) rotate(16)" fill="none" stroke="$6" stroke-opacity="$7" stroke-width="4">$lines</g></g>
<circle cx="1700" cy="4050" r="2700" fill="none" stroke="url(#rim)" stroke-width="7"/>
</svg>
S
rsvg-convert out/$1.svg -o out/$1.png
# A little grain stops the smooth gradients from showing bands.
convert out/$1.png \( -size 3840x2160 xc:gray50 -seed 7 +noise Gaussian -colorspace gray -evaluate multiply 0.05 -evaluate add 47.5% \) \
  -compose overlay -composite -quality 93 out/$1.jpg; rm out/$1.png
}
wallpaper wallpaper-dark  "#060d16" "#0f2a38" "#f0a26b" "#050b12" "$LIGHTER" .5 &
wallpaper wallpaper-light "#5f9fb8" "#c9e3e2" "#ffd9b0" "#1d4a58" "$LIGHTER" .5 &
wait
# Your own artwork replaces the generated files
if compgen -G 'custom/*' >/dev/null; then cp custom/* out/; fi
rsvg-convert -w 256 out/logo.svg -o out/logo-256.png
rsvg-convert -w 128 out/logo.svg -o out/logo-128.png
# Boot splash: logo with the name under it
# By file: ImageMagick does not know the font by its name on every computer.
font=$(find /usr/share/fonts -name 'Inter-SemiBold.*' -print -quit); [ -n "$font" ] || { echo "Install the package fonts-inter." >&2; exit 1; }
convert -background none -fill white -font "$font" -pointsize 30 "label:$OS_NAME" out/name.png
convert -background none out/logo-128.png -size 1x22 xc:none out/name.png -gravity center -append out/watermark.png
convert out/wallpaper-dark.jpg -resize 1200x675 -crop 1000x500+100+130 +repage out/welcome.png
convert out/wallpaper-dark.jpg -resize 1920x1080 out/grub.png
