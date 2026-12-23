"""Temporarily let this Mac open the Faber app's sign-in address.

Builds a tiny helper app, registers it for the address scheme and removes it
again. The address is kept only in a private temporary folder.
"""

from contextlib import contextmanager
from pathlib import Path
import plistlib
import shutil
import subprocess
import tempfile
import time

SCHEME = "com.faberspa.mobile.smarthood"
LSREGISTER = (
    "/System/Library/Frameworks/CoreServices.framework/Frameworks/"
    "LaunchServices.framework/Support/lsregister"
)


def _run(*command: str) -> None:
    subprocess.run(command, check=True, capture_output=True)


@contextmanager
def catch_redirect():
    """Yield a function that waits for the address and returns it."""
    folder = Path(
        tempfile.mkdtemp(
            prefix="faber-login-",
            # macOS ignores address handlers inside its temporary folders.
            dir=Path.home() / "Library/Caches",
        )
    )
    app, target = folder / "FaberLogin.app", folder / "address"
    try:
        script = (
            "on open location theAddress\n"
            'do shell script "umask 077; printf %s " & quoted form of theAddress'
            f' & " > {target}.part && mv {target}.part {target}"\n'
            "end open location\n"
        )
        _run("/usr/bin/osacompile", "-o", str(app), "-e", script)
        info = app / "Contents/Info.plist"
        data = plistlib.loads(info.read_bytes())
        data["CFBundleIdentifier"] = "local.faber-login-helper"
        data["LSUIElement"] = True
        data["CFBundleURLTypes"] = [
            {"CFBundleURLName": "Faber login", "CFBundleURLSchemes": [SCHEME]}
        ]
        info.write_bytes(plistlib.dumps(data))
        _run("/usr/bin/codesign", "--force", "--sign", "-", str(app))
        _run(LSREGISTER, "-f", str(app))

        def wait(timeout: float = 600) -> str:
            end = time.monotonic() + timeout
            while time.monotonic() < end:
                if target.exists():
                    return target.read_text()
                time.sleep(0.3)
            raise ValueError("the sign-in was not finished within 10 minutes")

        yield wait
    finally:
        subprocess.run([LSREGISTER, "-u", str(app)], capture_output=True, check=False)
        shutil.rmtree(folder, ignore_errors=True)
