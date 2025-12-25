#!/usr/bin/env pwsh

$ProjectRoot = Split-Path -Parent $PSScriptRoot
$REPORT = Join-Path $ProjectRoot "report.html"

# Create HTML content
$html = @"
<!DOCTYPE html>
<html>
<head>
    <title>System Report</title>
    <style>
        body { font-family: Arial; margin: 20px; }
        h1 { color: #333; }
        h3 { color: #666; }
        p { background: #f5f5f5; padding: 10px; border-radius: 5px; }
        img { border: 1px solid #ddd; }
    </style>
</head>
<body>
    <h1>System Monitoring Report</h1>
    <hr>
"@

# Get system information using PowerShell
$cpu_info = Get-WmiObject -Class Win32_Processor | Select-Object -ExpandProperty Name
$memory = Get-WmiObject -Class Win32_OperatingSystem
$total_mem = [math]::Round($memory.TotalVisibleMemorySize / 1MB, 2)
$free_mem = [math]::Round($memory.FreePhysicalMemory / 1MB, 2)
$used_mem = $total_mem - $free_mem
$memory_info = "Used: $used_mem GB / Total: $total_mem GB"

$disk = Get-WmiObject -Class Win32_LogicalDisk | Where-Object { $_.DriveType -eq 3 } | Select-Object -First 1
$total_disk = [math]::Round($disk.Size / 1GB, 2)
$free_disk = [math]::Round($disk.FreeSpace / 1GB, 2)
$used_disk = $total_disk - $free_disk
$disk_info = "Used: $used_disk GB / Total: $total_disk GB"

$ip_address = (Get-NetIPAddress -AddressFamily IPv4 -InterfaceAlias "Ethernet*,Wi-Fi*" | Where-Object { $_.IPAddress -notlike "169.254.*" } | Select-Object -First 1).IPAddress
$load_avg = "N/A (Windows)"

# Add system info to HTML
$html += @"
    <h3>CPU Info:</h3><p>$cpu_info</p>
    <h3>Memory:</h3><p>$memory_info</p>
    <h3>Disk:</h3><p>$disk_info</p>
    <h3>IP Address:</h3><p>$ip_address</p>
    <h3>Load Average:</h3><p>$load_avg</p>
"@

# Check if memory chart exists
if (Test-Path (Join-Path $ProjectRoot "memory_chart.png")) {
    $html += '<h2>Memory Usage Chart</h2><img src="memory_chart.png" width="400"/>'
}

$html += @"
    <hr><p>Generated on $(Get-Date)</p>
</body>
</html>
"@

# Write HTML to file
$html | Out-File -FilePath $REPORT -Encoding UTF8

Write-Host "HTML report generated: $REPORT"
Write-Host "Open with: start $REPORT"
