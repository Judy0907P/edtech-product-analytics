#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p data
fetch() {
  curl -fsSL --retry 4 -C - "https://drive.usercontent.google.com/download?id=$2&export=download&confirm=t" -o "data/$1.zip"
  unzip -tq "data/$1.zip"
}
fetch KT1 1AmGcOs5U31wIIqvthn9ARqJMrMTFTcaw
fetch KT2 1qQQshbzyULW5RjMi7u-IhUr2dT_6uMXA
fetch KT3 1TVyGIWU1Mn3UCjjeD6bcZ57YspByUV7-
if [ "${1:-}" != remaining ]; then
  fetch KT4 1HHZwpeqMSowWhgEu0URBQQ3FizR9o9mT
  fetch contents 117aYJAWG3GU48suS66NPaB82HwFj6xWS
fi
