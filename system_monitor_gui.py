import tkinter as tk
from tkinter import ttk, messagebox
import psutil
import platform
import socket
import time
import threading
import matplotlib.pyplot as plt
from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg
import subprocess
from datetime import datetime
import os
import math
import re
from glob import glob
import shutil

class SystemMonitorGUI:
    def _run_cmd(self, args, timeout=5):
        try:
            result = subprocess.run(
                args,
                capture_output=True,
                text=True,
                timeout=timeout
            )
            return result.returncode, (result.stdout or ""), (result.stderr or "")
        except Exception:
            return 1, "", ""

    def get_gpu_metrics(self):
        info = {
            'name': 'N/A',
            'driver': 'N/A',
            'temperature': 'N/A',
            'utilization': 'N/A',
            'memory': 'N/A'
        }

        if shutil.which('nvidia-smi'):
            code, out, _ = self._run_cmd([
                'nvidia-smi',
                '--query-gpu=name,driver_version,temperature.gpu,utilization.gpu,memory.used,memory.total',
                '--format=csv,noheader,nounits'
            ], timeout=5)
            if code == 0 and out.strip():
                first = out.strip().splitlines()[0]
                parts = [p.strip() for p in first.split(',')]
                if len(parts) >= 6:
                    info['name'] = parts[0] or 'N/A'
                    info['driver'] = parts[1] or 'N/A'
                    info['temperature'] = (f"{parts[2]} °C" if parts[2] else 'N/A')
                    info['utilization'] = (f"{parts[3]} %" if parts[3] else 'N/A')
                    if parts[4] and parts[5]:
                        info['memory'] = f"{parts[4]} MiB / {parts[5]} MiB"
                    return info

        if platform.system() == 'Linux' and shutil.which('lspci'):
            code, out, _ = self._run_cmd(['bash', '-lc', "lspci | grep -iE 'vga|3d|display' | head -1"], timeout=4)
            if code == 0 and out.strip():
                info['name'] = out.strip()
                return info

        if platform.system() == 'Windows':
            code, out, _ = self._run_cmd(['cmd', '/c', 'wmic path win32_VideoController get Name,DriverVersion'], timeout=4)
            lines = [ln.strip() for ln in (out or '').splitlines() if ln.strip()]
            if len(lines) >= 2:
                info['name'] = lines[1]
                return info

        return info

    def _get_linux_smart_device(self):
        code, out, _ = self._run_cmd(['findmnt', '-no', 'SOURCE', '/'], timeout=3)
        root_src = out.strip() if code == 0 else ''
        if not root_src:
            code, out, _ = self._run_cmd(['bash', '-lc', "df / | awk 'END{print $1}'"], timeout=3)
            root_src = out.strip() if code == 0 else ''

        if root_src.startswith('/dev/'):
            if shutil.which('lsblk'):
                code, pk, _ = self._run_cmd(['lsblk', '-no', 'PKNAME', root_src], timeout=3)
                pkname = pk.strip().splitlines()[0] if (code == 0 and pk.strip()) else ''
                if pkname:
                    return f"/dev/{pkname}"
            return re.sub(r'p?\d+$', '', root_src)

        if shutil.which('lsblk'):
            code, out, _ = self._run_cmd(['lsblk', '-ndo', 'NAME,TYPE'], timeout=3)
            if code == 0:
                for ln in out.splitlines():
                    parts = ln.split()
                    if len(parts) >= 2 and parts[1] == 'disk':
                        return f"/dev/{parts[0]}"
        return ''

    def get_smart_status(self):
        if platform.system() == 'Linux':
            if not shutil.which('smartctl'):
                return 'N/A'
            dev = self._get_linux_smart_device()
            if not dev:
                return 'N/A'

            code, out, err = self._run_cmd(['smartctl', '-H', dev], timeout=6)
            text = (out + "\n" + err).strip()
            if code != 0 and shutil.which('sudo'):
                code2, out2, err2 = self._run_cmd(['sudo', '-n', 'smartctl', '-H', dev], timeout=6)
                text = (out2 + "\n" + err2).strip()
                code = code2

            if not text:
                return 'N/A'
            for line in text.splitlines():
                if 'SMART overall-health self-assessment test result:' in line:
                    return line.split(':', 1)[1].strip() or 'AVAILABLE'
                if 'SMART Health Status:' in line:
                    return line.split(':', 1)[1].strip() or 'AVAILABLE'
            up = text.upper()
            if 'PASSED' in up:
                return 'PASSED'
            if 'FAILED' in up:
                return 'FAILED'
            return 'AVAILABLE'

        if platform.system() == 'Windows':
            code, out, _ = self._run_cmd(['cmd', '/c', 'wmic diskdrive get Status'], timeout=4)
            lines = [ln.strip() for ln in (out or '').splitlines() if ln.strip()]
            if len(lines) >= 2:
                return lines[1]
            return 'N/A'

        return 'N/A'

    def get_cpu_temperature(self):
        """Try to get CPU temperature on Windows using WMI or OpenHardwareMonitor. Returns string or 'N/A'."""
        if platform.system() == 'Linux':
            temp = self._get_linux_cpu_temperature()
            return temp if temp else "N/A"
        if platform.system() != 'Windows':
            return "N/A"

        for ns in ("root\\OpenHardwareMonitor", "root\\LibreHardwareMonitor"):
            try:
                import wmi
                w = wmi.WMI(namespace=ns)
                sensors = w.Sensor()
                for sensor in sensors:
                    if sensor.SensorType != u'Temperature':
                        continue
                    name = str(sensor.Name or "")
                    if 'CPU' in name or 'Package' in name or 'Core' in name:
                        return f"{sensor.Value:.1f} °C"
            except Exception:
                pass
        try:
            import wmi
            w = wmi.WMI(namespace="root\\wmi")
            temps = w.MSAcpi_ThermalZoneTemperature()
            if temps:
                celsius = int(temps[0].CurrentTemperature) / 10.0 - 273.15
                return f"{celsius:.1f} °C"
        except Exception:
            pass
        return "N/A"

    def __init__(self, root):
        self.root = root
        self.root.title("System Monitor Pro")
        self.root.geometry("1000x700")
        self.root.minsize(900, 600)
        
        # Configure styles
        self.style = ttk.Style()
        self.style.theme_use('clam')
        self.setup_styles()
        
        # Initialize data storage
        self.cpu_data = [0] * 60
        self.mem_data = [0] * 60
        self.disk_data = [0] * 60
        self.net_data = [0] * 60
        self.time_data = list(range(-60, 0))
        
        # Create main container
        self.main_container = ttk.Frame(root, padding="10")
        self.main_container.pack(fill=tk.BOTH, expand=True)
        
        # Initialize UI
        self.setup_ui()
        
        # Start monitoring
        self.update_interval = 2000  # ms
        self.update_data()
        self.update_gui()
        self.start_periodic_updates()
    
    def setup_styles(self):
        """Configure custom styles for the application"""
        self.style.configure('TFrame', background='#f0f0f0')
        self.style.configure('Header.TFrame', background='#2c3e50')
        self.style.configure('Header.TLabel', 
                           background='#2c3e50', 
                           foreground='white', 
                           font=('Helvetica', 12, 'bold'))
        self.style.configure('Status.TFrame', background='#ecf0f1')
        self.style.configure('Status.TLabel', 
                           background='#ecf0f1',
                           font=('Helvetica', 9))
        self.style.configure('Title.TLabel', 
                           font=('Helvetica', 16, 'bold'),
                           background='#f0f0f0')
        self.style.configure('Metric.TLabel', 
                           font=('Helvetica', 10),
                           background='#f0f0f0')
        self.style.configure('Value.TLabel',
                           font=('Helvetica', 10, 'bold'),
                           background='#f0f0f0')
        self.style.configure('TButton',
                           padding=5)
        self.style.map('TButton',
                      foreground=[('active', '#ffffff')],
                      background=[('active', '#3498db')])
        self.style.configure('TNotebook', 
                           background='#f0f0f0',
                           borderwidth=0)
        self.style.configure('TNotebook.Tab',
                           padding=[15, 5],
                           font=('Helvetica', 10, 'bold'))
        self.style.map('TNotebook.Tab',
                      background=[('selected', '#3498db'), ('active', '#2980b9')],
                      foreground=[('selected', 'white'), ('active', 'white')])
    
    def setup_ui(self):
        """Set up the main user interface"""
        # Header
        header_frame = ttk.Frame(self.main_container, style='Header.TFrame')
        header_frame.pack(fill=tk.X, pady=(0, 10))
        
        title_label = ttk.Label(
            header_frame,
            text="SYSTEM MONITOR PRO",
            style='Header.TLabel'
        )
        title_label.pack(side=tk.LEFT, padx=10, pady=10)
        
        # Status bar
        self.status_var = tk.StringVar()
        self.status_var.set("Ready")
        status_bar = ttk.Frame(self.main_container, style='Status.TFrame', height=20)
        status_bar.pack(fill=tk.X, side=tk.BOTTOM)
        ttk.Label(
            status_bar,
            textvariable=self.status_var,
            style='Status.TLabel'
        ).pack(side=tk.LEFT, padx=10)
        
        # Create notebook for tabs
        self.notebook = ttk.Notebook(self.main_container)
        self.notebook.pack(fill=tk.BOTH, expand=True)
        
        # Create tabs
        self.setup_dashboard_tab()
        self.setup_cpu_tab()
        self.setup_memory_tab()
        self.setup_disk_tab()
        self.setup_network_tab()
        self.setup_processes_tab()
        
        # Add buttons frame
        self.setup_buttons()
        
        # Set initial tab
        self.notebook.select(0)
    
    def setup_dashboard_tab(self):
        """Set up the dashboard tab with system overview"""
        self.dashboard_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.dashboard_tab, text="Dashboard")
        
        # Create frames for dashboard
        top_frame = ttk.Frame(self.dashboard_tab)
        top_frame.pack(fill=tk.X, pady=(0, 10))
        
        # System info frame
        sys_info_frame = ttk.LabelFrame(top_frame, text="System Information", padding=10)
        sys_info_frame.pack(side=tk.LEFT, fill=tk.BOTH, expand=True, padx=(0, 5))
        
        # System info labels
        self.sys_info = {
            'hostname': self.create_info_row(sys_info_frame, "Hostname:", ""),
            'os': self.create_info_row(sys_info_frame, "OS:", ""),
            'platform': self.create_info_row(sys_info_frame, "Platform:", ""),
            'processor': self.create_info_row(sys_info_frame, "Processor:", ""),
            'cores': self.create_info_row(sys_info_frame, "Cores:", ""),
            'boot_time': self.create_info_row(sys_info_frame, "Boot Time:", "")
        }
        
        # CPU frame
        cpu_frame = ttk.LabelFrame(self.dashboard_tab, text="CPU", padding=10)
        cpu_frame.pack(fill=tk.X, pady=5)
        
        # CPU usage bar
        self.cpu_usage_var = tk.DoubleVar()
        self.cpu_usage_bar = ttk.Progressbar(
            cpu_frame, 
            orient='horizontal', 
            length=200, 
            mode='determinate',
            variable=self.cpu_usage_var
        )
        self.cpu_usage_bar.pack(fill=tk.X, pady=5)
        
        # CPU info
        cpu_info_frame = ttk.Frame(cpu_frame)
        cpu_info_frame.pack(fill=tk.X)
        
        self.cpu_info = {
            'usage': self.create_info_row(cpu_info_frame, "Usage:", ""),
            'freq': self.create_info_row(cpu_info_frame, "Frequency:", ""),
            'temp': self.create_info_row(cpu_info_frame, "Temperature:", "N/A")
        }
        
        # Memory frame
        mem_frame = ttk.LabelFrame(self.dashboard_tab, text="Memory", padding=10)
        mem_frame.pack(fill=tk.X, pady=5)
        
        # Memory usage bar
        self.mem_usage_var = tk.DoubleVar()
        self.mem_usage_bar = ttk.Progressbar(
            mem_frame,
            orient='horizontal',
            length=200,
            mode='determinate',
            variable=self.mem_usage_var
        )
        self.mem_usage_bar.pack(fill=tk.X, pady=5)
        
        # Memory info
        mem_info_frame = ttk.Frame(mem_frame)
        mem_info_frame.pack(fill=tk.X)
        
        self.mem_info = {
            'total': self.create_info_row(mem_info_frame, "Total:", ""),
            'available': self.create_info_row(mem_info_frame, "Available:", ""),
            'used': self.create_info_row(mem_info_frame, "Used:", ""),
            'percent': self.create_info_row(mem_info_frame, "Usage:", "")
        }
        
        # Disk frame
        disk_frame = ttk.LabelFrame(self.dashboard_tab, text="Disk", padding=10)
        disk_frame.pack(fill=tk.X, pady=5)
        
        # Disk usage bar
        self.disk_usage_var = tk.DoubleVar()
        self.disk_usage_bar = ttk.Progressbar(
            disk_frame,
            orient='horizontal',
            length=200,
            mode='determinate',
            variable=self.disk_usage_var
        )
        self.disk_usage_bar.pack(fill=tk.X, pady=5)
        
        # Disk info
        disk_info_frame = ttk.Frame(disk_frame)
        disk_info_frame.pack(fill=tk.X)
        
        self.disk_info = {
            'total': self.create_info_row(disk_info_frame, "Total:", ""),
            'used': self.create_info_row(disk_info_frame, "Used:", ""),
            'free': self.create_info_row(disk_info_frame, "Free:", ""),
            'percent': self.create_info_row(disk_info_frame, "Usage:", "")
        }
        
        # Network frame
        net_frame = ttk.LabelFrame(self.dashboard_tab, text="Network", padding=10)
        net_frame.pack(fill=tk.X, pady=5)
        
        # Network info
        net_info_frame = ttk.Frame(net_frame)
        net_info_frame.pack(fill=tk.X)
        
        self.net_info = {
            'hostname': self.create_info_row(net_info_frame, "Hostname:", ""),
            'ip': self.create_info_row(net_info_frame, "IP Address:", ""),
            'sent': self.create_info_row(net_info_frame, "Sent:", ""),
            'recv': self.create_info_row(net_info_frame, "Received:", "")
        }

        gpu_frame = ttk.LabelFrame(self.dashboard_tab, text="GPU", padding=10)
        gpu_frame.pack(fill=tk.X, pady=5)
        gpu_info_frame = ttk.Frame(gpu_frame)
        gpu_info_frame.pack(fill=tk.X)
        self.gpu_info = {
            'name': self.create_info_row(gpu_info_frame, "Name:", "N/A"),
            'util': self.create_info_row(gpu_info_frame, "Utilization:", "N/A"),
            'temp': self.create_info_row(gpu_info_frame, "Temperature:", "N/A"),
            'mem': self.create_info_row(gpu_info_frame, "Memory:", "N/A")
        }

        smart_frame = ttk.LabelFrame(self.dashboard_tab, text="Disk Health (SMART)", padding=10)
        smart_frame.pack(fill=tk.X, pady=5)
        smart_info_frame = ttk.Frame(smart_frame)
        smart_info_frame.pack(fill=tk.X)
        self.smart_info = {
            'status': self.create_info_row(smart_info_frame, "Status:", "N/A")
        }
    
    def setup_cpu_tab(self):
        """Set up the CPU tab with detailed CPU information"""
        self.cpu_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.cpu_tab, text="CPU")
        
        # CPU usage graph
        fig, self.cpu_ax = plt.subplots(figsize=(8, 3), dpi=100)
        self.cpu_line, = self.cpu_ax.plot([], [], 'b-', linewidth=2)
        self.cpu_ax.set_ylim(0, 100)
        self.cpu_ax.set_xlim(-60, 0)
        self.cpu_ax.set_ylabel('Usage %')
        self.cpu_ax.set_title('CPU Usage Over Time')
        self.cpu_ax.grid(True, linestyle='--', alpha=0.7)
        
        self.cpu_canvas = FigureCanvasTkAgg(fig, master=self.cpu_tab)
        self.cpu_canvas.draw()
        self.cpu_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # CPU details frame
        details_frame = ttk.LabelFrame(self.cpu_tab, text="CPU Details", padding=10)
        details_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # CPU details
        self.cpu_details = {
            'physical_cores': self.create_info_row(details_frame, "Physical Cores:", ""),
            'total_cores': self.create_info_row(details_frame, "Total Cores:", ""),
            'max_freq': self.create_info_row(details_frame, "Max Frequency:", ""),
            'min_freq': self.create_info_row(details_frame, "Min Frequency:", ""),
            'current_freq': self.create_info_row(details_frame, "Current Frequency:", ""),
            'cpu_usage': self.create_info_row(details_frame, "CPU Usage:", ""),
            'cpu_temp': self.create_info_row(details_frame, "Temperature:", "N/A")
        }
    
    def setup_memory_tab(self):
        """Set up the Memory tab with detailed memory information"""
        self.mem_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.mem_tab, text="Memory")
        
        # Memory usage graph
        fig, self.mem_ax = plt.subplots(figsize=(8, 3), dpi=100)
        self.mem_line, = self.mem_ax.plot([], [], 'g-', linewidth=2)
        self.mem_ax.set_ylim(0, 100)
        self.mem_ax.set_xlim(-60, 0)
        self.mem_ax.set_ylabel('Usage %')
        self.mem_ax.set_title('Memory Usage Over Time')
        self.mem_ax.grid(True, linestyle='--', alpha=0.7)
        
        self.mem_canvas = FigureCanvasTkAgg(fig, master=self.mem_tab)
        self.mem_canvas.draw()
        self.mem_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Memory details frame
        details_frame = ttk.LabelFrame(self.mem_tab, text="Memory Details", padding=10)
        details_frame.pack(fill=tk.X, padx=10, pady=5)
        
        # Memory details
        self.mem_details = {
            'total': self.create_info_row(details_frame, "Total:", ""),
            'available': self.create_info_row(details_frame, "Available:", ""),
            'used': self.create_info_row(details_frame, "Used:", ""),
            'free': self.create_info_row(details_frame, "Free:", ""),
            'percent': self.create_info_row(details_frame, "Usage:", ""),
            'swap_total': self.create_info_row(details_frame, "Swap Total:", ""),
            'swap_used': self.create_info_row(details_frame, "Swap Used:", ""),
            'swap_free': self.create_info_row(details_frame, "Swap Free:", ""),
            'swap_percent': self.create_info_row(details_frame, "Swap Usage:", "")
        }
    
    def setup_disk_tab(self):
        """Set up the Disk tab with disk usage information"""
        self.disk_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.disk_tab, text="Disk")
        
        # Disk usage graph
        fig, self.disk_ax = plt.subplots(figsize=(8, 3), dpi=100)
        self.disk_line, = self.disk_ax.plot([], [], 'r-', linewidth=2)
        self.disk_ax.set_ylim(0, 100)
        self.disk_ax.set_xlim(-60, 0)
        self.disk_ax.set_ylabel('Usage %')
        self.disk_ax.set_title('Disk Usage Over Time')
        self.disk_ax.grid(True, linestyle='--', alpha=0.7)
        
        self.disk_canvas = FigureCanvasTkAgg(fig, master=self.disk_tab)
        self.disk_canvas.draw()
        self.disk_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Disk details frame
        details_frame = ttk.LabelFrame(self.disk_tab, text="Disk Partitions", padding=10)
        details_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Treeview for disk partitions
        columns = ("Device", "Mount Point", "File System", "Total", "Used", "Free", "Use %")
        self.disk_tree = ttk.Treeview(
            details_frame,
            columns=columns,
            show="headings",
            selectmode="browse"
        )
        
        # Configure columns
        for col in columns:
            self.disk_tree.heading(col, text=col)
            self.disk_tree.column(col, width=100, anchor=tk.W)
        
        self.disk_tree.column("Device", width=100)
        self.disk_tree.column("Mount Point", width=150)
        self.disk_tree.column("File System", width=100)
        self.disk_tree.column("Total", width=100)
        self.disk_tree.column("Used", width=100)
        self.disk_tree.column("Free", width=100)
        self.disk_tree.column("Use %", width=80)
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(details_frame, orient=tk.VERTICAL, command=self.disk_tree.yview)
        self.disk_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.disk_tree.pack(fill=tk.BOTH, expand=True)
    
    def setup_network_tab(self):
        """Set up the Network tab with network statistics"""
        self.network_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.network_tab, text="Network")
        
        # Network usage graph
        fig, self.net_ax = plt.subplots(figsize=(8, 3), dpi=100)
        self.net_line_sent, = self.net_ax.plot([], [], 'b-', linewidth=2, label='Sent')
        self.net_line_recv, = self.net_ax.plot([], [], 'g-', linewidth=2, label='Received')
        self.net_ax.set_ylim(0, 100)
        self.net_ax.set_xlim(-60, 0)
        self.net_ax.set_ylabel('KB/s')
        self.net_ax.set_title('Network Usage Over Time')
        self.net_ax.legend()
        self.net_ax.grid(True, linestyle='--', alpha=0.7)
        
        self.net_canvas = FigureCanvasTkAgg(fig, master=self.network_tab)
        self.net_canvas.draw()
        self.net_canvas.get_tk_widget().pack(fill=tk.BOTH, expand=True, padx=10, pady=10)
        
        # Network details frame
        details_frame = ttk.LabelFrame(self.network_tab, text="Network Interfaces", padding=10)
        details_frame.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Treeview for network interfaces
        columns = ("Interface", "IP Address", "Netmask", "Broadcast", "MTU", "Speed")
        self.net_tree = ttk.Treeview(
            details_frame,
            columns=columns,
            show="headings",
            selectmode="browse"
        )
        
        # Configure columns
        for col in columns:
            self.net_tree.heading(col, text=col)
            self.net_tree.column(col, width=100, anchor=tk.W)
        
        self.net_tree.column("Interface", width=100)
        self.net_tree.column("IP Address", width=150)
        self.net_tree.column("Netmask", width=120)
        self.net_tree.column("Broadcast", width=120)
        self.net_tree.column("MTU", width=80)
        self.net_tree.column("Speed", width=80)
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(details_frame, orient=tk.VERTICAL, command=self.net_tree.yview)
        self.net_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.net_tree.pack(fill=tk.BOTH, expand=True)
    
    def setup_processes_tab(self):
        """Set up the Processes tab with process information"""
        self.processes_tab = ttk.Frame(self.notebook)
        self.notebook.add(self.processes_tab, text="Processes")
        
        # Process controls
        controls_frame = ttk.Frame(self.processes_tab)
        controls_frame.pack(fill=tk.X, padx=10, pady=5)
        
        ttk.Button(
            controls_frame,
            text="Refresh",
            command=self.refresh_processes
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            controls_frame,
            text="End Process",
            command=self.end_process
        ).pack(side=tk.LEFT, padx=5)
        
        # Process search
        search_frame = ttk.Frame(controls_frame)
        search_frame.pack(side=tk.RIGHT, padx=5)
        
        ttk.Label(search_frame, text="Search:").pack(side=tk.LEFT, padx=5)
        self.process_search_var = tk.StringVar()
        self.process_search_var.trace("w", self.filter_processes)
        ttk.Entry(search_frame, textvariable=self.process_search_var, width=20).pack(side=tk.LEFT)
        
        # Process treeview
        columns = ("PID", "Name", "Status", "CPU %", "Memory %", "Username")
        self.process_tree = ttk.Treeview(
            self.processes_tab,
            columns=columns,
            show="headings",
            selectmode="browse"
        )
        
        # Configure columns
        for col in columns:
            self.process_tree.heading(col, text=col)
            self.process_tree.column(col, width=100, anchor=tk.W)
        
        self.process_tree.column("PID", width=80)
        self.process_tree.column("Name", width=200)
        self.process_tree.column("Status", width=100)
        self.process_tree.column("CPU %", width=80)
        self.process_tree.column("Memory %", width=80)
        self.process_tree.column("Username", width=150)
        
        # Add scrollbar
        scrollbar = ttk.Scrollbar(self.processes_tab, orient=tk.VERTICAL, command=self.process_tree.yview)
        self.process_tree.configure(yscroll=scrollbar.set)
        scrollbar.pack(side=tk.RIGHT, fill=tk.Y)
        self.process_tree.pack(fill=tk.BOTH, expand=True, padx=10, pady=5)
        
        # Load initial processes
        self.refresh_processes()
    
    def setup_buttons(self):
        """Set up control buttons"""
        button_frame = ttk.Frame(self.main_container)
        button_frame.pack(fill=tk.X, pady=(10, 0))
        
        ttk.Button(
            button_frame,
            text="Refresh",
            command=self.refresh_all
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame,
            text="Generate Report",
            command=self.generate_report
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame,
            text="Settings",
            command=self.show_settings
        ).pack(side=tk.LEFT, padx=5)
        
        ttk.Button(
            button_frame,
            text="Exit",
            command=self.root.quit
        ).pack(side=tk.RIGHT, padx=5)
    
    def create_info_row(self, parent, label, value=""):
        """Helper method to create a labeled info row"""
        frame = ttk.Frame(parent)
        frame.pack(fill=tk.X, pady=2)
        
        ttk.Label(
            frame,
            text=label,
            style='Metric.TLabel',
            width=15,
            anchor='w'
        ).pack(side=tk.LEFT)
        
        var = tk.StringVar(value=value)
        ttk.Label(
            frame,
            textvariable=var,
            style='Value.TLabel',
            anchor='w'
        ).pack(side=tk.LEFT, fill=tk.X, expand=True)
        
        return var
    
    def update_data(self):
        """Update all monitoring data and keep all arrays the  same length"""
        # Update CPU data
        cpu_percent = psutil.cpu_percent(interval=0.1)
        self.cpu_data.pop(0)
        self.cpu_data.append(cpu_percent)

        # Update memory data
        mem = psutil.virtual_memory()
        self.mem_data.pop(0)
        self.mem_data.append(mem.percent)

        # Update disk data
        disk = psutil.disk_usage('/')
        self.disk_data.pop(0)
        self.disk_data.append(disk.percent)

        # Update network data (placeholder)
        net_io = psutil.net_io_counters()
        self.net_data.pop(0)
        self.net_data.append(net_io.bytes_sent + net_io.bytes_recv)

        # Update time data to always match the length of cpu_data
        self.time_data = list(range(-len(self.cpu_data), 0))
    
    def update_gui(self):
        """Update the GUI with current data"""
        # Update dashboard
        self.update_dashboard()
        
        # Update CPU tab
        self.update_cpu_tab()
        
        # Update memory tab
        self.update_memory_tab()
        
        # Update disk tab
        self.update_disk_tab()
        
        # Update network tab
        self.update_network_tab()
        
        # Update status bar
        self.status_var.set(f"Last updated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    
    def update_dashboard(self):
        """Update the dashboard tab"""
        # System info
        self.sys_info['hostname'].set(socket.gethostname())
        self.sys_info['os'].set(f"{platform.system()} {platform.release()}")
        self.sys_info['platform'].set(platform.platform())
        self.sys_info['processor'].set(platform.processor().split('\n')[0])
        self.sys_info['cores'].set(str(psutil.cpu_count(logical=True)))
        self.sys_info['boot_time'].set(datetime.fromtimestamp(psutil.boot_time()).strftime("%Y-%m-%d %H:%M:%S"))
        
        # CPU info
        cpu_percent = psutil.cpu_percent(interval=0.1)
        self.cpu_usage_var.set(cpu_percent)
        self.cpu_info['usage'].set(f"{cpu_percent:.1f}%")
        try:
            freq = psutil.cpu_freq()
            self.cpu_info['freq'].set(f"{freq.current:.2f} MHz")
        except Exception:
            self.cpu_info['freq'].set("N/A")
        self.cpu_info['temp'].set(self.get_cpu_temperature())
        
        # Memory info
        mem = psutil.virtual_memory()
        self.mem_usage_var.set(mem.percent)
        self.mem_info['total'].set(f"{mem.total / (1024**3):.2f} GB")
        self.mem_info['available'].set(f"{mem.available / (1024**3):.2f} GB")
        self.mem_info['used'].set(f"{mem.used / (1024**3):.2f} GB")
        self.mem_info['percent'].set(f"{mem.percent}%")
        
        # Disk info
        disk = psutil.disk_usage('/')
        self.disk_usage_var.set(disk.percent)
        self.disk_info['total'].set(f"{disk.total / (1024**3):.2f} GB")
        self.disk_info['used'].set(f"{disk.used / (1024**3):.2f} GB")
        self.disk_info['free'].set(f"{disk.free / (1024**3):.2f} GB")
        self.disk_info['percent'].set(f"{disk.percent}%")
        
        # Network info
        self.net_info['hostname'].set(socket.gethostname())
        try:
            self.net_info['ip'].set(socket.gethostbyname(socket.gethostname()))
        except:
            self.net_info['ip'].set("N/A")
        
        net_io = psutil.net_io_counters()
        self.net_info['sent'].set(f"{net_io.bytes_sent / (1024**2):.2f} MB")
        self.net_info['recv'].set(f"{net_io.bytes_recv / (1024**2):.2f} MB")

        gpu = self.get_gpu_metrics()
        self.gpu_info['name'].set(gpu.get('name', 'N/A'))
        self.gpu_info['util'].set(gpu.get('utilization', 'N/A'))
        self.gpu_info['temp'].set(gpu.get('temperature', 'N/A'))
        self.gpu_info['mem'].set(gpu.get('memory', 'N/A'))

        self.smart_info['status'].set(self.get_smart_status())
    
    def update_cpu_tab(self):
        """Update the CPU tab"""
        # Update CPU graph
        self.cpu_line.set_data(self.time_data, self.cpu_data)
        self.cpu_ax.relim()
        self.cpu_ax.autoscale_view()
        self.cpu_canvas.draw()
        try:
            freq = psutil.cpu_freq()
            self.cpu_details['current_freq'].set(f"{freq.current:.2f} MHz")
            self.cpu_details['max_freq'].set(f"{freq.max:.2f} MHz")
            self.cpu_details['min_freq'].set(f"{freq.min:.2f} MHz")
        except Exception:
            self.cpu_details['current_freq'].set("N/A")
            self.cpu_details['max_freq'].set("N/A")
            self.cpu_details['min_freq'].set("N/A")
        self.cpu_details['physical_cores'].set(str(psutil.cpu_count(logical=False)))
        self.cpu_details['total_cores'].set(str(psutil.cpu_count(logical=True)))
        self.cpu_details['cpu_usage'].set(f"{psutil.cpu_percent(interval=0.1)}%")
        self.cpu_details['cpu_temp'].set(self.get_cpu_temperature())
        self.cpu_details['cpu_usage'].set(f"{psutil.cpu_percent(interval=0.1)}%")
    
    def update_memory_tab(self):
        """Update the Memory tab"""
        # Update memory graph
        self.mem_line.set_data(self.time_data, self.mem_data)
        self.mem_ax.relim()
        self.mem_ax.autoscale_view()
        self.mem_canvas.draw()
        
        # Update memory details
        mem = psutil.virtual_memory()
        swap = psutil.swap_memory()
        
        self.mem_details['total'].set(f"{mem.total / (1024**3):.2f} GB")
        self.mem_details['available'].set(f"{mem.available / (1024**3):.2f} GB")
        self.mem_details['used'].set(f"{mem.used / (1024**3):.2f} GB")
        self.mem_details['free'].set(f"{mem.free / (1024**3):.2f} GB")
        self.mem_details['percent'].set(f"{mem.percent}%")
        
        self.mem_details['swap_total'].set(f"{swap.total / (1024**3):.2f} GB")
        self.mem_details['swap_used'].set(f"{swap.used / (1024**3):.2f} GB")
        self.mem_details['swap_free'].set(f"{swap.free / (1024**3):.2f} GB")
        self.mem_details['swap_percent'].set(f"{swap.percent}%")
    
    def update_disk_tab(self):
        """Update the Disk tab"""
        # Update disk graph
        self.disk_line.set_data(self.time_data, self.disk_data)
        self.disk_ax.relim()
        self.disk_ax.autoscale_view()
        self.disk_canvas.draw()
        
        # Update disk details
        for widget in self.disk_tree.get_children():
            self.disk_tree.delete(widget)
        
        for partition in psutil.disk_partitions():
            try:
                usage = psutil.disk_usage(partition.mountpoint)
                self.disk_tree.insert("", "end", values=(
                    partition.device,
                    partition.mountpoint,
                    partition.fstype,
                    f"{usage.total / (1024**3):.1f} GB",
                    f"{usage.used / (1024**3):.1f} GB",
                    f"{usage.free / (1024**3):.1f} GB",
                    f"{usage.percent}%"
                ))
            except:
                continue
    
    def update_network_tab(self):
        """Update the Network tab"""
        # Update network graph
        self.net_line_sent.set_data(self.time_data, self.net_data)
        self.net_line_recv.set_data(self.time_data, self.net_data)
        self.net_ax.relim()
        self.net_ax.autoscale_view()
        self.net_canvas.draw()
        
        # Update network details
        for widget in self.net_tree.get_children():
            self.net_tree.delete(widget)
        
        for name, addrs in psutil.net_if_addrs().items():
            ip_address = "N/A"
            netmask = "N/A"
            broadcast = "N/A"
            mtu = "N/A"
            
            for addr in addrs:
                if addr.family == socket.AF_INET:
                    ip_address = addr.address
                    netmask = addr.netmask
                    broadcast = addr.broadcast
                elif addr.family == -1:  # AF_LINK
                    mtu = addr.netmask if addr.netmask else "N/A"
            
            try:
                stats = psutil.net_if_stats()[name]
                speed = f"{stats.speed} Mbps" if stats.speed > 0 else "N/A"
            except:
                speed = "N/A"
            
            self.net_tree.insert("", "end", values=(
                name,
                ip_address,
                netmask,
                broadcast if broadcast else "N/A",
                mtu,
                speed
            ))
    
    def refresh_processes(self):
        """Refresh the process list"""
        for widget in self.process_tree.get_children():
            self.process_tree.delete(widget)
        
        for proc in psutil.process_iter(['pid', 'name', 'status', 'cpu_percent', 'memory_percent', 'username']):
            try:
                self.process_tree.insert("", "end", values=(
                    proc.info['pid'],
                    proc.info['name'],
                    proc.info['status'],
                    f"{proc.info['cpu_percent']:.1f}%",
                    f"{proc.info['memory_percent']:.1f}%",
                    proc.info['username'][:20] if proc.info['username'] else "N/A"
                ))
            except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                continue
    
    def filter_processes(self, *args):
        """Filter processes based on search text"""
        search_text = self.process_search_var.get().lower()
        
        for item in self.process_tree.get_children():
            values = self.process_tree.item(item)['values']
            if search_text in str(values).lower():
                self.process_tree.item(item, tags=('match',))
                self.process_tree.attrib['show'] = 'match'
            else:
                self.process_tree.item(item, tags=('',))
        
        self.process_tree.tag_configure('match', background='#e6f3ff')
    
    def end_process(self):
        """End the selected process"""
        selected = self.process_tree.selection()
        if not selected:
            messagebox.showwarning("No Selection", "Please select a process to end.")
            return
        
        pid = int(self.process_tree.item(selected[0])['values'][0])
        name = self.process_tree.item(selected[0])['values'][1]
        
        if messagebox.askyesno("Confirm", f"Are you sure you want to end process {name} (PID: {pid})?"):
            try:
                process = psutil.Process(pid)
                process.terminate()
                self.refresh_processes()
                messagebox.showinfo("Success", f"Process {name} (PID: {pid}) has been terminated.")
            except Exception as e:
                messagebox.showerror("Error", f"Failed to terminate process: {str(e)}")
    
    def refresh_all(self):
        """Refresh all data"""
        self.update_data()
        self.update_gui()
        self.status_var.set("Data refreshed successfully")
    
    def generate_report(self):
        """Generate a system report"""
        try:
            timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
            filename = f"system_report_{timestamp}.txt"
            
            with open(filename, 'w') as f:
                f.write("=== System Report ===\n")
                f.write(f"Generated at: {datetime.now()}\n\n")
                
                f.write("=== System Information ===\n")
                f.write(f"Hostname: {socket.gethostname()}\n")
                f.write(f"OS: {platform.system()} {platform.release()}\n")
                f.write(f"Platform: {platform.platform()}\n")
                f.write(f"Processor: {platform.processor()}\n")
                f.write(f"CPU Cores: {psutil.cpu_count(logical=True)} (Physical: {psutil.cpu_count(logical=False)})\n")
                f.write(f"CPU Usage: {psutil.cpu_percent(interval=0.1)}%\n")
                f.write(f"CPU Temperature: {self.get_cpu_temperature()}\n")
                
                mem = psutil.virtual_memory()
                f.write(f"Memory Usage: {mem.percent}% ({mem.used / (1024**3):.2f} GB / {mem.total / (1024**3):.2f} GB)\n")
                
                disk = psutil.disk_usage('/')
                f.write(f"Disk Usage: {disk.percent}% ({disk.used / (1024**3):.2f} GB / {disk.total / (1024**3):.2f} GB)\n")

                f.write(f"SMART Status: {self.get_smart_status()}\n")

                gpu = self.get_gpu_metrics()
                f.write("\n=== GPU ===\n")
                f.write(f"GPU Name: {gpu.get('name', 'N/A')}\n")
                f.write(f"GPU Driver: {gpu.get('driver', 'N/A')}\n")
                f.write(f"GPU Utilization: {gpu.get('utilization', 'N/A')}\n")
                f.write(f"GPU Temperature: {gpu.get('temperature', 'N/A')}\n")
                f.write(f"GPU Memory: {gpu.get('memory', 'N/A')}\n")
                
                f.write("\n=== Top Processes ===\n")
                f.write(f"{'PID':<8} {'Name':<20} {'CPU %':<8} {'Memory %':<10}\n")
                f.write("-" * 50 + "\n")
                
                for proc in sorted(psutil.process_iter(['pid', 'name', 'cpu_percent', 'memory_percent']), 
                                 key=lambda p: p.info['cpu_percent'], 
                                 reverse=True)[:10]:
                    try:
                        f.write(f"{proc.info['pid']:<8} {proc.info['name']:<20} {proc.info['cpu_percent']:<8.1f} {proc.info['memory_percent']:<10.1f}\n")
                    except (psutil.NoSuchProcess, psutil.AccessDenied, psutil.ZombieProcess):
                        continue
            
            messagebox.showinfo("Report Generated", f"System report saved as: {os.path.abspath(filename)}")
            self.status_var.set(f"Report generated: {filename}")
        except Exception as e:
            messagebox.showerror("Error", f"Failed to generate report: {str(e)}")
    
    def show_settings(self):
        """Show settings dialog"""
        settings = tk.Toplevel(self.root)
        settings.title("Settings")
        settings.geometry("400x300")
        settings.transient(self.root)
        settings.grab_set()
        
        ttk.Label(settings, text="Update Interval (ms):").pack(pady=5)
        interval_var = tk.StringVar(value=str(self.update_interval))
        ttk.Entry(settings, textvariable=interval_var).pack(pady=5)
        
        ttk.Label(settings, text="Theme:").pack(pady=5)
        theme_var = tk.StringVar(value=self.style.theme_use())
        theme_menu = ttk.OptionMenu(settings, theme_var, theme_var.get(), *self.style.theme_names())
        theme_menu.pack(pady=5)
        
        def apply_settings():
            try:
                self.update_interval = int(interval_var.get())
                self.style.theme_use(theme_var.get())
                settings.destroy()
                self.status_var.set("Settings applied successfully")
            except ValueError:
                messagebox.showerror("Error", "Please enter a valid number for update interval")
        
        ttk.Button(settings, text="Apply", command=apply_settings).pack(pady=10)
        ttk.Button(settings, text="Cancel", command=settings.destroy).pack(pady=5)
    
    def start_periodic_updates(self):
        """Start the periodic update of data and GUI"""
        self.update_data()
        self.update_gui()
        self.root.after(self.update_interval, self.start_periodic_updates)
    
    def run(self):
        """Run the application"""
        self.root.mainloop()

def main():

    try:
        root = tk.Tk()
        app = SystemMonitorGUI(root)
        app.run()
    except Exception as e:
        import traceback
        print("\n--- ERROR IN SYSTEM MONITOR GUI ---\n")
        traceback.print_exc()
        input("\nPress Enter to exit...")

if __name__ == "__main__":
    main()