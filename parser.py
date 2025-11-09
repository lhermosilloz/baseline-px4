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

class Reader:
    def __init__(self):
        self.all_params = {}

    def add_drone_params(self, d_id: str):
        # New CSV for pandas analysis
        # Should have columns: drone_id, param_name_1, param_name_2, ...
        # When feeding in new drone params, add a new row with the drone_id and param values
        # If param not present for a drone, leave blank or NaN
        # If param already present, update the value for that drone
        # If param is new, add a new column for that param and set NaN for other drones
        curr_dir = os.getcwd()
        all_path = os.path.join(curr_dir, "all-drone-params.csv")
        csv_path = os.path.join(curr_dir, "csv", f"{d_id}-px4-params.csv")

        if not os.path.exists(csv_path):
            print(f"CSV file for drone {d_id} does not exist at {csv_path}.")
            return

        # Get the dataframe
        df = pd.read_csv(csv_path)

        if not os.path.exists(all_path):
            # Create a new all-drone-params.csv with headers from transposed individual CSV
            df = pd.read_csv(csv_path).transpose()

        print(df)


    def generate_baseline_csv_interactive(self):
        pass

class Parser:
    def __init__(self, d_id: str, ip: str, w_dir: str):
        self.drone_id = d_id
        self.local_static_ip = ip
        self.working_dir = w_dir
        self.param_list = []       # [("param_name", value), ...]
        self.param_lookup = {}

        self.save_to_csv()

    def save_to_csv(self, catch=None):
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        try:
            ssh.connect(self.local_static_ip, username="root", password="root", timeout=5, banner_timeout=5, auth_timeout=5)
        except socket.timeout:
            ssh.close()
            return
        stdin, stdout, stderr = ssh.exec_command("px4-param show")

        pattern = re.compile(r'^\s*x\s*(?:\+)?\s*([A-Za-z0-9_]+)\s*\[[^\]]+\]\s*:\s*(.+?)\s*$')

        for line in stdout:
            m = pattern.search(line)
            if m:
                name, val = m.group(1), float(m.group(2))
                self.param_list.append((name, val))

        # Update the dictionary for faster lookups
        self.param_lookup = dict(self.param_list)

        csv_path = os.path.join(self.working_dir, "csv")
        if not os.path.exists(csv_path):
            os.makedirs(csv_path)
        os.chdir(csv_path)

        out = f"{self.drone_id}-px4-params.csv"
        with open(out, "w", newline="") as csvfile:
            w = csv.writer(csvfile)
            w.writerow(["name", "value"])
            w.writerows(self.param_list)
        ssh.close()
        os.chdir(self.working_dir)

    def get_param(self, name: str):
        return self.param_lookup[name]

    def get_dict(self):
        return self.param_lookup

def main():
    wrk_dir = os.getcwd()
    test = Parser('drone_F', '10.223.0.106', wrk_dir)
    reader = Reader()
    reader.add_drone_params('drone_F')
    # On top of parsing, reading, this can be automated and called on the Falcon UI
    # Could later add functionality for automating esc spin tests, motor tests, etc.

if __name__ == '__main__':
    main()