#!/bin/sh
# Download the open-licensed fonts (OFL / Apache-2.0) and face model into $PROJ.
set -e
P="${PROJ:?set PROJ to the project working directory}"
mkdir -p "$P/fonts" "$P/models"
P=$(cd "$P" && pwd)
B=https://github.com/google/fonts/raw/main/ofl
cd "$P/fonts"
curl -sSL -o AnekBangla.ttf "$B/anekbangla/AnekBangla%5Bwdth,wght%5D.ttf"
curl -sSL -o Galada-Regular.ttf "$B/galada/Galada-Regular.ttf"
for w in SemiBold Bold ExtraBold; do curl -sSLO "$B/poppins/Poppins-$w.ttf"; done
curl -sSL -o MaterialIcons.ttf https://github.com/google/material-design-icons/raw/master/font/MaterialIcons-Regular.ttf
curl -sSL -o "$P/models/haar_face.xml" https://raw.githubusercontent.com/opencv/opencv/4.x/data/haarcascades/haarcascade_frontalface_default.xml
