#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
mkdir -p data
cd data
curl -fsSL --max-filesize 10000000 'https://drive.usercontent.google.com/download?id=117aYJAWG3GU48suS66NPaB82HwFj6xWS&export=download&confirm=t' -o contents.zip
file contents.zip
curl -fsSL --range 0-16777215 --max-filesize 17000000 'https://drive.usercontent.google.com/download?id=1HHZwpeqMSowWhgEu0URBQQ3FizR9o9mT&export=download&confirm=t' -o kt4.part
file kt4.part
