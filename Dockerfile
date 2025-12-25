FROM ubuntu:24.04

# Install system monitoring tools and Python environment
RUN apt update && \
    apt install -y \
    dialog util-linux net-tools iputils-ping coreutils procps bash curl nano \
    sysstat smartmontools lm-sensors pciutils \
    python3 python3-pip python3-tk

# Install Python dependencies
COPY requirements.txt /requirements.txt
RUN pip3 install -r /requirements.txt

# Copy monitoring scripts
COPY serve.sh /serve.sh
COPY monitor.sh /monitor.sh
COPY gui_monitor.sh /gui_monitor.sh
COPY html_report.sh /html_report.sh
COPY memory_chart.py /memory_chart.py


# Make scripts executable
RUN chmod +x /serve.sh /monitor.sh /gui_monitor.sh /html_report.sh /memory_chart.py

# Set up environment for GUI
# ENV DISPLAY=:0 <-- This can be set in docker-compose.yml for flexibility
ENV PYTHONUNBUFFERED=1

# The default command runs a shell, allowing you to manually execute scripts
CMD ["/bin/bash"]