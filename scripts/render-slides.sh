#!/usr/bin/env bash
# Print <dir>/slides.html to PDF and export one PNG per page into <dir>/slides/.
# Requires: chromium, pdftoppm (poppler), Noto Sans CJK JP
set -euo pipefail

if [ $# -ne 1 ] || [ ! -f "$1/slides.html" ]; then
  echo "Usage: $0 <dir containing slides.html>" >&2
  exit 1
fi

cd "$1"
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT

chromium --headless --no-pdf-header-footer \
  --print-to-pdf="$tmp/slides.pdf" "file://$PWD/slides.html" 2>/dev/null

rm -rf slides
mkdir slides
pdftoppm -png -scale-to-x 1600 -scale-to-y -1 "$tmp/slides.pdf" slides/
# pdftoppm picks the digit width from the page count, so normalize to the 01.png form
for f in slides/-*.png; do
  n=${f#slides/-}
  mv "$f" "slides/$(printf '%02d' "$((10#${n%.png}))").png"
done

echo "Wrote $(ls slides | wc -l) slides to $1/slides/"
