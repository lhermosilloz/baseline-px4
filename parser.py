import socket
import csv
import os
import paramiko
import pandas as pd
import re
import requests
from bs4 import BeautifulSoup
from flask import Flask, redirect, url_for, request, render_template

app = Flask(__name__)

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
            print(f"CSV file for {d_id} does not exist at {csv_path}.")
            return

        # Get the dataframe
        df = pd.read_csv(csv_path)

        if not os.path.exists(all_path):
            # Create a new all-drone-params.csv with headers from transposed individual CSV
            df = df.transpose()
            df.columns = df.iloc[0]
            df = df[1:]  # Remove the first row which is now the header
            df.insert(0, "drone_id", d_id)
        else:
            # Check if drone_id already exists
            all_df = pd.read_csv(all_path)
            if d_id in all_df['drone_id'].values:
                print(f"Drone ID {d_id} already exists in {all_path}. Delete before proceeding.")
                return
            # Just add the new drone's param values as a new row
            df = df.transpose()
            df.columns = df.iloc[0]
            df = df[1:]  # Remove the first row which is now the header
            df.insert(0, "drone_id", d_id)
            # Merge with existing all-drone-params.csv
            df = pd.concat([all_df, df], ignore_index=True, sort=False)
        df.to_csv(all_path, index=False)

    def generate_baseline_csv_interactive(self):
        # This will be the interactive function that lists conflicting params
        # The interactive layer will allow users to choose which params to keep for a baseline
        # Should also add functionality to not compare certain params (like timestamps, unique IDs, etc.)
        # Should also add functionality to have some tolerance for stuff like battery voltage, etc.

        # For now just implement the non-interactive baseline generation for listing conflicts
        curr_dir = os.getcwd()
        all_path = os.path.join(curr_dir, "all-drone-params.csv")

        if not os.path.exists(all_path):
            print(f"No all-drone-params.csv found at {all_path}. Cannot generate baseline.")
            return

        all_df = pd.read_csv(all_path)
        # Need to find a way to list conflicting params across drones
        # Only show columns with conflicting values
        conflicting_params = []
        for col in all_df.columns:
            if col == "drone_id":
                continue
            if all_df[col].nunique(dropna=True) > 1:
                conflicting_params.append(col)
        print("\nConflicting Parameters Across Drones:")
        for param in conflicting_params:
            print(param, f"-> https://docs.px4.io/main/en/advanced_config/parameter_reference#{param}")
            # Print the values for each drone for this param
            print(all_df[["drone_id", param]].dropna())

class Parser:
    def __init__(self, d_id: str, ip: str, w_dir: str):
        self.drone_id = d_id
        self.local_static_ip = ip
        self.working_dir = w_dir
        self.param_list = []       # [("param_name", value), ...]
        self.param_lookup = {}
        self.state = self.save_to_csv()

    def save_to_csv(self, catch=None) -> bool:
        ssh = paramiko.SSHClient()
        ssh.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        csv_path = os.path.join(self.working_dir, "csv")
        if not os.path.exists(csv_path):
            os.makedirs(csv_path)
        os.chdir(csv_path)

        out = f"{self.drone_id}-px4-params.csv"
        full_path = f"{csv_path}/{out}"

        if os.path.exists(full_path):
            ssh.close()
            os.chdir(self.working_dir)
            return True

        try:
            ssh.connect(self.local_static_ip, username="root", password="root", timeout=5, banner_timeout=5, auth_timeout=5)
        except socket.timeout:
            ssh.close()
            os.chdir(self.working_dir)
            return False
        stdin, stdout, stderr = ssh.exec_command("px4-param show")

        pattern = re.compile(r'^\s*x\s*(?:\+)?\s*([A-Za-z0-9_]+)\s*\[[^\]]+\]\s*:\s*(.+?)\s*$')

        for line in stdout:
            m = pattern.search(line)
            if m:
                name, val = m.group(1), float(m.group(2))
                self.param_list.append((name, val))

        # Update the dictionary for faster lookups
        self.param_lookup = dict(self.param_list)

        with open(out, "w", newline="") as csvfile:
            w = csv.writer(csvfile)
            w.writerow(["name", "value"])
            w.writerows(self.param_list)
        ssh.close()
        os.chdir(self.working_dir)
        return True

    def get_param(self, name: str):
        return self.param_lookup[name]

    def get_dict(self):
        return self.param_lookup

    def get_state(self):
        return self.state

def main():
    wrk_dir = os.getcwd()

    # List of drones to parse
    drone_list = [
        ['drone_A', '10.223.0.101', False],
        ['drone_B', '10.223.0.102', False],
        ['drone_C', '10.223.0.103', False],
        ['drone_D', '10.223.0.104', False],
        ['drone_E', '10.223.0.105', False],
        ['drone_F', '10.223.0.106', False],
        ['drone_G', '10.223.0.107', False]
    ]

    for i in range(len(drone_list)):
        d_id, ip, _ = drone_list[i]
        drone_list[i][2] = Parser(d_id, ip, wrk_dir).state

    reader = Reader()

    # Only add params for drones that were successfully parsed
    for d_id, ip, state in drone_list:
        if state:
            reader.add_drone_params(d_id)

    reader.generate_baseline_csv_interactive()

    # On top of parsing, reading, this can be automated and called on the Falcon UI
    # Could later add functionality for automating esc spin tests, motor tests, etc.

def scrape():
    url = "https://docs.px4.io/main/en/advanced_config/parameter_reference"
    response = requests.get(url)
    soup = BeautifulSoup(response.content, 'html.parser')
    paramDescriptions = {}
    # Save it to a csv, so we don't need to scrap everytime
    # Should give us all the parameter names and their descriptions to use on the flask website

@app.route('/')
def home():
    return render_template("index.html")

if __name__ == '__main__':
    main()
    app.run()