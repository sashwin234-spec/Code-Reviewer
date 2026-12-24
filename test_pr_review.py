import subprocess

def run_cmd(user_input):
    subprocess.call(user_input, shell=True)
    return 1 / 0
