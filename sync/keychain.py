"""Secrets live in the macOS Keychain, accessed only through /usr/bin/security.

Using the system tool (not a Python library) means Python upgrades never trigger
Keychain approval dialogs. Values are base64-encoded because `security` prints
values containing newlines as hex. Nothing here ever prints a secret.
"""
import base64
import subprocess

SERVICE = "family-school-hub"
SECURITY = "/usr/bin/security"
TIMEOUT = 10


class SecretUnavailable(RuntimeError):
    pass


def store(name: str, value: str) -> None:
    encoded = base64.b64encode(value.encode()).decode()
    # Sent over stdin so the secret never appears in the process list.
    command = f"add-generic-password -U -s {SERVICE} -a {name} -w {encoded}\n"
    result = subprocess.run([SECURITY, "-i"], input=command.encode(), capture_output=True, timeout=TIMEOUT)
    if result.returncode != 0:
        raise SecretUnavailable(f"could not store {name!r} in Keychain (exit {result.returncode})")


def load(name: str) -> str:
    try:
        result = subprocess.run(
            [SECURITY, "find-generic-password", "-s", SERVICE, "-a", name, "-w"],
            capture_output=True, text=True, timeout=TIMEOUT,
        )
    except subprocess.TimeoutExpired:
        raise SecretUnavailable(f"Keychain did not answer for {name!r}") from None
    if result.returncode != 0:
        raise SecretUnavailable(f"{name!r} is not in Keychain")
    return base64.b64decode(result.stdout.strip()).decode()
