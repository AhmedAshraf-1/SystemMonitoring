# System Monitoring Tool - Usage Guide

## Local Usage (Windows)

### Quick Start
```powershell
# Generate HTML report
powershell -ExecutionPolicy Bypass -File windows_tools\html_report.ps1

# Open report in browser
start report.html

# Start local server for reports
python -m http.server 8080
```

### Available Scripts
- `windows_tools\html_report.ps1` - Generate HTML system report (Windows PowerShell)
- `html_report.sh` - Generate HTML system report (Linux/WSL)
- `serve.sh` - Start local HTTP server on port 8080
- `monitor.sh` - Full system monitoring (Linux only)
- `gui_monitor.sh` - GUI interface (Linux only)

## Docker Usage

### Using Pre-built Image
```bash
# Load the Docker image
docker load < ahmed-system-monitor-tool.tar

# Run the container interactively
docker run -it --rm ahmed-system-monitor-tool:1.0

# Or with docker compose (InfluxDB + separated services)
docker compose up -d --build
```

### Building from Source
```bash
# Build the image
docker build -t ahmed-system-monitor-tool:1.0 .

# Save for distribution
docker save ahmed-system-monitor-tool:1.0 > ahmed-system-monitor-tool.tar

# On the professor's machine:
# docker load < ahmed-system-monitor-tool.tar
# docker run -it --rm ahmed-system-monitor-tool:1.0
```

### Docker Features
- Ubuntu 24.04 based container
- Pre-installed monitoring tools
- InfluxDB integration for time-series data
- Web server for HTML reports

### Docker Services (Compose)
- `collector` - Data collection (runs `monitor.sh` periodically and writes to InfluxDB)
- `reporter` - Reporting (generates Markdown + HTML reports periodically)
- `web` - Web visualization (serves reports on port 8080)
- `influxdb` - Time-series storage (UI/API on port 8086)

### Demo Commands
```bash
# Start everything
docker compose up -d --build

# View running containers
docker compose ps

# Follow logs (optional)
docker compose logs -f collector

# Stop everything
docker compose down
```

### Linux VM (CPU Temperature in Containers)
On a real Linux VM/host, CPU temperature files under `/sys` are usually available. To allow the containers to read them, run compose with the Linux VM override:

```bash
docker compose -f docker-compose.yml -f docker-compose.linuxvm.yml up -d --build
```

This enables privileged mode and mounts `/sys` and `/run/udev` read-only into the `collector` and `reporter` services so CPU temperature can appear in reports.

Note: On Windows/WSL, CPU temperature may show `N/A` because hardware sensor files are not exposed to containers.

### URLs
- InfluxDB UI: `http://localhost:8086`
- Reports web server: `http://localhost:8080`

## Accessing Reports

### Local Server
1. Start server: `powershell -ExecutionPolicy Bypass -File serve.ps1`
2. Open browser: `http://localhost:8080`
3. View generated reports

### Direct File Access
- HTML reports: `report.html`
- Text logs: `logs/report_*.txt`
- Memory charts: `memory_chart.png`

## System Requirements

### Windows Local Usage
- PowerShell 5.1+
- Python 3.x (for web server)
- WSL (optional, for Linux scripts)

### Docker Usage
- Docker Desktop
- 2GB+ RAM
- 5GB+ disk space

## Troubleshooting

### PowerShell Execution Policy
```powershell
Set-ExecutionPolicy -ExecutionPolicy RemoteSigned -Scope CurrentUser
```

### Docker Issues
- Ensure Docker Desktop is running
- Check available disk space
- Verify port 8080 is not in use
