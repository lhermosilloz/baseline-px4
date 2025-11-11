import socket
import time
import json
import threading
from datetime import datetime
import subprocess
import csv
import os
import paramiko
import pandas as pd
import re

def main() -> None:
    wrk_dir = os.getcwd()

    ssh = paramiko.SSHClient()
    ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

    try:
        ssh.connect("10.223.0.101", username="root", password="root", timeout=5, banner_timeout=5, auth_timeout=5)
    except socket.timeout:
        print("Connection timed out")
        ssh.close()
    stdin, stdout, stderr = ssh.exec_command("cat /etc/modalai/voxl-vision-hub.conf")

    for line in stdout:
        print(line.strip())
    ssh.close()

# Set up a verifier for all these service active configurations in voxl-inspect-services

if __name__ == "__main__":
    main()