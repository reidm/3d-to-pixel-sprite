#!/bin/bash
echo "http://127.0.0.1:8000/index.html"
python3 -m http.server 8000 -d .
