#!/bin/bash

# Purpose:
#   Generate a "live" HTML report (report.html) that:
#   - Auto-refreshes in the browser every 5 seconds
#   - Shows CPU temperature prominently
#   - Embeds the full contents of the latest logs/report_*.txt
#
# This is meant to be served by serve.sh or the Docker `web` container:
#   http://localhost:8080/report.html

set -eu

# Output HTML file (served as a static file by python http.server)
REPORT="report.html"

# Pick the newest text report produced by monitor.sh
LATEST_LOG=$(ls -1t logs/report_*.txt 2>/dev/null | head -1)
# Extract the CPU Temperature line from the latest log so it can be highlighted.
CPU_TEMP_DISPLAY="N/A"
if [ -n "$LATEST_LOG" ] && [ -f "$LATEST_LOG" ]; then
  cpu_line=$(grep -m 1 '^CPU Temperature:' "$LATEST_LOG" 2>/dev/null)
  if [ -n "$cpu_line" ]; then
    CPU_TEMP_DISPLAY=${cpu_line#CPU Temperature: }
  fi
fi

{
  echo "<!DOCTYPE html>"
  echo "<html>"
  echo "<head>"
  echo "  <meta charset=\"utf-8\">"
  echo "  <meta http-equiv=\"refresh\" content=\"5\">"
  echo "  <title>System Report (Live)</title>"
  echo "  <style>"
  echo "    body{font-family:Arial;margin:20px;background:#0b1020;color:#e8eefc;}"
  echo "    h1{margin:0 0 6px 0;}"
  echo "    .meta{color:#a9b7d0;margin:0 0 16px 0;}"
  echo "    .links a{color:#7ab7ff;text-decoration:none;margin-right:12px;}"
  echo "    .panel{background:#111a33;border:1px solid #22305a;border-radius:10px;padding:14px;}"
  echo "    pre{white-space:pre-wrap;word-wrap:break-word;margin:0;font-family:ui-monospace, SFMono-Regular, Menlo, Monaco, Consolas, 'Liberation Mono', 'Courier New', monospace;font-size:13px;line-height:1.35;}"
  echo "  </style>"
  echo "</head>"
  echo "<body>"
  echo "  <h1>System Monitoring Report (Live)</h1>"
  echo "  <p class=\"meta\">CPU Temperature: <strong>${CPU_TEMP_DISPLAY}</strong> | Auto-refresh: every 5s | Generated at: $(date)</p>"
  echo "  <div class=\"links\">"
  echo "    <a href=\"/logs/\">Open logs/</a>"
  if [ -n "$LATEST_LOG" ]; then
    rel="${LATEST_LOG#./}"
    echo "    <a href=\"/${rel}\">Open latest TXT</a>"
  fi
  echo "  </div>"
  echo "  <div class=\"panel\">"
  if [ -z "$LATEST_LOG" ]; then
    echo "    <pre>No logs/report_*.txt found yet. Run ./monitor.sh or wait for the collector container to generate logs.</pre>"
  else
    echo "    <pre>"
    sed -e 's/&/\&amp;/g' -e 's/</\&lt;/g' -e 's/>/\&gt;/g' "$LATEST_LOG"
    echo "    </pre>"
  fi
  echo "  </div>"
  echo "</body>"
  echo "</html>"
} > "$REPORT"

echo "HTML live report generated: $REPORT"
