"""Store a WeRead API key in the current macOS login Keychain."""
import getpass
import os
import re
import subprocess

from collect import SERVICE

SECURITY = "/usr/bin/security"
account = os.getlogin() if os.isatty(0) else os.environ.get("USER", "")
if not re.fullmatch(r"[\w.-]+", account):
    raise SystemExit("Unable to identify the macOS login account.")
token = getpass.getpass("WeRead API key (hidden): ").strip()
if not re.fullmatch(r"wrk-[A-Za-z0-9_-]+", token):
    raise SystemExit("Invalid WeRead token format.")
# Supply the command over stdin so the token is absent from process arguments and output.
command = f'add-generic-password -U -s {SERVICE} -a {account} -w {token}\n'
subprocess.run([SECURITY, "-i"], input=command, text=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
verification = subprocess.run(
    [SECURITY, "find-generic-password", "-s", SERVICE, "-a", account, "-w"],
    capture_output=True, text=True, check=False,
)
if verification.returncode != 0 or verification.stdout.strip() != token:
    raise SystemExit("The Keychain item could not be verified.")
print("WeRead credential saved and verified in the current macOS Keychain.")
