#!/bin/bash

# Purpose:
#   Interactive terminal dashboard (Linux/WSL) using `dialog`.
#   It shows a quick summary (CPU, memory, disk, IP, load, temperature)
#   and provides a small menu to generate full TXT or HTML reports.
#
# Usage:
#   ./gui_monitor.sh
#
# Requirements:
#   - dialog (for the TUI)
#   - common Linux tools: lscpu, free, df, uptime

set -eu

if ! command -v dialog >/dev/null 2>&1; then
    echo "Error: 'dialog' is required for gui_monitor.sh (install it with your package manager)." >&2
    exit 1
fi

TMP_CHOICE_FILE="$(mktemp)"
trap 'rm -f "${TMP_CHOICE_FILE}"' EXIT

# -------------------------------
# Collect system information for the dashboard
# -------------------------------
cpu_info=$(lscpu | grep 'Model name' | awk -F: '{print $2}' | sed 's/^ *//')
memory_info=$(free -h | awk '/Mem:/ {print "Used: "$3" / Total: "$2}')
disk_info=$(df -h / | awk 'NR==2 {print "Used: "$3" / Total: "$2}')
ip_address=$(hostname -I | awk '{print $1}')
load_avg=$(uptime | awk -F'load average:' '{print $2}' | sed 's/^ *//')
datetime=$(date)

if command -v mpstat &> /dev/null; then
    cpu_idle=$(mpstat 1 1 | awk '/Average/ {print $NF}' | tail -1)
    if [ -n "$cpu_idle" ]; then
        cpu_usage=$(awk "BEGIN{printf \"%.1f\", 100 - $cpu_idle}")
    else
        cpu_usage="N/A"
    fi
else
    cpu_usage=$(top -bn1 | awk -F'[, ]+' '/Cpu\(s\)/ {print $3}' | head -1)
    [ -z "$cpu_usage" ] && cpu_usage="N/A"
fi

# -------------------------------
# CPU temperature (Linux sysfs first, fallback to sensors)
# -------------------------------
cpu_temp="Not available"
preferred_temps=""
all_temps=""
for zone in /sys/class/thermal/thermal_zone*; do
    [ -f "$zone/temp" ] || continue
    raw=$(cat "$zone/temp" 2>/dev/null)
    [ -n "$raw" ] || continue
    if [ "$raw" -gt 1000 ] 2>/dev/null; then
        c=$(awk "BEGIN{printf \"%.1f\", $raw/1000}")
    else
        c=$(awk "BEGIN{printf \"%.1f\", $raw}")
    fi
    zone_type=""
    [ -f "$zone/type" ] && zone_type=$(cat "$zone/type" 2>/dev/null)
    all_temps="$all_temps $c"
    if echo "$zone_type" | grep -Ei 'cpu|pkg|package|core|tctl|x86_pkg_temp' >/dev/null; then
        preferred_temps="$preferred_temps $c"
    fi
done

max_temp=$(printf "%s\n" $preferred_temps | awk 'BEGIN{m=""} NF{if(m==""||$1>m)m=$1} END{print m}')
if [ -z "$max_temp" ]; then
    max_temp=$(printf "%s\n" $all_temps | awk 'BEGIN{m=""} NF{if(m==""||$1>m)m=$1} END{print m}')
fi

if [ -n "$max_temp" ]; then
    cpu_temp="$max_temp °C"
elif command -v sensors &> /dev/null; then
    max_temp=$(sensors 2>/dev/null | grep -Ei 'Package id|Tctl|Core [0-9]+|CPU' | sed -n 's/.*+\?\([-0-9.]*\)°C.*/\1/p' | awk 'BEGIN{m=""} NF{if(m==""||$1>m)m=$1} END{print m}')
    [ -n "$max_temp" ] && cpu_temp="$max_temp °C"
fi

# Create the message
msg="Date & Time: $datetime

CPU: $cpu_info ($cpu_usage%)
CPU Temp: $cpu_temp
Memory: $memory_info
Disk: $disk_info
IP Address: $ip_address
Load Average: $load_avg
"

# -------------------------------
# Display summary using dialog
# -------------------------------
dialog --title "System Monitoring Report" --msgbox "$msg" 20 70

dialog --clear --title "System Monitor Dashboard" \
--menu "Choose an option:" 15 50 4 \
1 "Generate Full System Report" \
2 "Generate HTML Report" \
3 "Exit" 2>"${TMP_CHOICE_FILE}"

CHOICE=$(<"${TMP_CHOICE_FILE}")

case $CHOICE in
    1)./monitor.sh
        ;;
    2)
        ./html_report.sh
        ;;
    3)
        echo "Goodbye!"
        ;;
    *)
        echo "Invalid choice."
        ;;
esac
