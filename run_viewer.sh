#!/bin/bash
echo "http://127.0.0.1:8000/examples/iso_sprite_viewer.html"
python3 -m http.server 8000 -d .
