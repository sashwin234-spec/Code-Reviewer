import subprocess

def run_user_command(cmd):
    subprocess.call(cmd, shell=True)
    return 1 / 0
