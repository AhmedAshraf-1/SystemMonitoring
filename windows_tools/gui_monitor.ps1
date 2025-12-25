#!/usr/bin/env pwsh

Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing

$ProjectRoot = Split-Path -Parent $PSScriptRoot

# Create main form
$form = New-Object System.Windows.Forms.Form
$form.Text = "System Monitor Dashboard"
$form.Size = New-Object System.Drawing.Size(600, 400)
$form.StartPosition = "CenterScreen"

# Get system information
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

$datetime = Get-Date

# Create title label
$titleLabel = New-Object System.Windows.Forms.Label
$titleLabel.Text = "System Monitor Dashboard"
$titleLabel.Font = New-Object System.Drawing.Font("Microsoft Sans Serif", 14, [System.Drawing.FontStyle]::Bold)
$titleLabel.Location = New-Object System.Drawing.Point(150, 20)
$titleLabel.AutoSize = $true
$form.Controls.Add($titleLabel)

# Create info labels
$dateLabel = New-Object System.Windows.Forms.Label
$dateLabel.Text = "Generated: $datetime"
$dateLabel.Font = New-Object System.Drawing.Font("Microsoft Sans Serif", 9)
$dateLabel.Location = New-Object System.Drawing.Point(20, 60)
$dateLabel.AutoSize = $true
$form.Controls.Add($dateLabel)

$cpuLabel = New-Object System.Windows.Forms.Label
$cpuLabel.Text = "CPU: $cpu_info"
$cpuLabel.Font = New-Object System.Drawing.Font("Microsoft Sans Serif", 10)
$cpuLabel.Location = New-Object System.Drawing.Point(20, 100)
$cpuLabel.AutoSize = $true
$form.Controls.Add($cpuLabel)

$memLabel = New-Object System.Windows.Forms.Label
$memLabel.Text = "Memory: $memory_info"
$memLabel.Font = New-Object System.Drawing.Font("Microsoft Sans Serif", 10)
$memLabel.Location = New-Object System.Drawing.Point(20, 130)
$memLabel.AutoSize = $true
$form.Controls.Add($memLabel)

$diskLabel = New-Object System.Windows.Forms.Label
$diskLabel.Text = "Disk: $disk_info"
$diskLabel.Font = New-Object System.Drawing.Font("Microsoft Sans Serif", 10)
$diskLabel.Location = New-Object System.Drawing.Point(20, 160)
$diskLabel.AutoSize = $true
$form.Controls.Add($diskLabel)

# Create buttons
$btnReport = New-Object System.Windows.Forms.Button
$btnReport.Text = "Generate Full Report"
$btnReport.Location = New-Object System.Drawing.Point(20, 220)
$btnReport.Size = New-Object System.Drawing.Size(150, 30)
$btnReport.Add_Click({
    # Generate full report
    $logsDir = Join-Path $ProjectRoot "logs"
    $reportPath = Join-Path $logsDir ("report_{0}.txt" -f (Get-Date -Format 'yyyy-MM-dd_HH-mm-ss'))
    if (-not (Test-Path $logsDir)) { New-Item -ItemType Directory -Path $logsDir | Out-Null }
    
    $report = @"
===== System Monitoring Report =====
Generated on: $(Get-Date)

CPU: $cpu_info
Memory: $memory_info
Disk: $disk_info

===== Additional System Information =====

Process Information:
$(Get-Process | Select-Object Name, CPU, WorkingSet | Format-Table -AutoSize | Out-String)

Service Status:
$(Get-Service | Select-Object Name, Status | Format-Table -AutoSize | Out-String)

Event Log Errors (Last 10):
$(Get-EventLog -LogName Application -EntryType Error -Newest 10 | Select-Object TimeGenerated, Source, Message | Format-Table -AutoSize | Out-String)
"@
    
    $report | Out-File -FilePath $reportPath
    [System.Windows.Forms.MessageBox]::Show("Full report generated: $reportPath", "Report Generated", "OK", "Information")
})

$btnHtml = New-Object System.Windows.Forms.Button
$btnHtml.Text = "Generate HTML Report"
$btnHtml.Location = New-Object System.Drawing.Point(200, 220)
$btnHtml.Size = New-Object System.Drawing.Size(150, 30)
$btnHtml.Add_Click({
    # Call HTML report script
    try {
        & (Join-Path $PSScriptRoot "html_report.ps1")
        [System.Windows.Forms.MessageBox]::Show("HTML report generated: report.html", "HTML Report Generated", "OK", "Information")
        
        # Ask if user wants to open it
        $result = [System.Windows.Forms.MessageBox]::Show("Open HTML report in browser?", "Open Report", "YesNo", "Question")
        if ($result -eq "Yes") {
            Start-Process (Join-Path $ProjectRoot "report.html")
        }
    } catch {
        [System.Windows.Forms.MessageBox]::Show("Error generating HTML report: $_", "Error", "OK", "Error")
    }
})

$btnRefresh = New-Object System.Windows.Forms.Button
$btnRefresh.Text = "Refresh Data"
$btnRefresh.Location = New-Object System.Drawing.Point(380, 220)
$btnRefresh.Size = New-Object System.Drawing.Size(100, 30)
$btnRefresh.Add_Click({
    $form.Close()
    & (Join-Path $PSScriptRoot "gui_monitor.ps1")
})

$btnExit = New-Object System.Windows.Forms.Button
$btnExit.Text = "Exit"
$btnExit.Location = New-Object System.Drawing.Point(20, 270)
$btnExit.Size = New-Object System.Drawing.Size(100, 30)
$btnExit.Add_Click({
    $form.Close()
})

# Add buttons to form
$form.Controls.AddRange(@($btnReport, $btnHtml, $btnRefresh, $btnExit))

# Show the form
$form.ShowDialog()
