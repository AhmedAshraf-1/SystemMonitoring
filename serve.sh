#!/bin/bash

# Purpose:
#   Serve the current project directory over HTTP so you can open reports in a browser.
#   This uses Python's built-in web server (no extra dependencies).
#
# Typical usage:
#   ./serve.sh
#   Then open: http://localhost:8080

set -eu

echo "Starting simple HTTP server on port 8080..."
echo "Access your reports at: http://localhost:8080"
echo "Press Ctrl+C to stop the server"

# Check if Python 3 is available
if command -v python3 &> /dev/null; then
    python3 -m http.server 8080
elif command -v python &> /dev/null; then
    python -m http.server 8080
else
    echo "Error: Python is not installed or not in PATH"
    exit 1
fi
