#!/usr/bin/env python3
"""Read-only check of a Faber Cloud account. Sends no command to the hood.

Needs aiohttp. Writes faber_data.json without tokens, IDs or IP addresses.
"""

import asyncio
import importlib.util
import json
from pathlib import Path
import readline  # noqa: F401  (input() would cut long addresses at 1024 characters)
import secrets
import ssl
import subprocess
import sys

import aiohttp

from redirect_catcher import catch_redirect

ROOT = Path(__file__).resolve().parent.parent
SPEC = importlib.util.spec_from_file_location(
    "faber_api", ROOT / "custom_components/faber_cloud/api.py"
)
api = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(api)


def ssl_context() -> ssl.SSLContext:
    """Also trust certificates the Mac trusts (antivirus HTTPS scanning)."""
    context = ssl.create_default_context()
    if sys.platform == "darwin":
        pem = subprocess.run(
            [
                "/usr/bin/security",
                "find-certificate",
                "-a",
                "-p",
                "/Library/Keychains/System.keychain",
            ],
            capture_output=True,
            text=True,
            check=False,
        ).stdout
        if pem.strip():
            context.load_verify_locations(cadata=pem)
        # Antivirus certificates often miss fields that strict mode requires.
        context.verify_flags &= ~ssl.VERIFY_X509_STRICT
    return context


def get_address(login_url: str) -> str:
    """Let the user sign in and return the address the page redirects to."""
    if sys.platform != "darwin":
        print(f"Open this page and sign in:\n\n{login_url}\n")
        return input("Paste the com.faberspa.mobile.smarthood://... address from the console: ")
    with catch_redirect() as wait:
        subprocess.run(["/usr/bin/open", login_url], check=True)
        print("Sign in with your Faber e-mail and password in the browser that opened.")
        print("If the browser asks, allow it to open FaberLogin.")
        print("Waiting for up to 10 minutes, press Ctrl+C to cancel...")
        return wait()


def copy_address() -> None:
    """Catch the address for the Home Assistant form and copy it."""
    with catch_redirect() as wait:
        print("Now open the link from the Home Assistant form and sign in. Waiting...")
        address = wait()
    subprocess.run(["/usr/bin/pbcopy"], input=address, text=True, check=True)
    print("The address is in the clipboard. Paste it into the Home Assistant form now.")


async def main() -> None:
    connector = aiohttp.TCPConnector(ssl=ssl_context())
    async with aiohttp.ClientSession(connector=connector) as session:
        if "--check" in sys.argv:
            for url in (api.ASSOCIATOR_BASE, api.APPENGINE_BASE, api.OAUTH_BASE):
                async with session.get(url) as response:
                    print(response.status, url)
            return
        verifier, challenge = api.create_pkce()
        state = secrets.token_urlsafe(16)
        answer = await asyncio.to_thread(
            get_address, api.build_login_url(challenge, state)
        )
        client = api.FaberClient(session)
        await client.login_with_code(api.extract_code(answer, state), verifier)
        print("Signed in, reading data...")
        result = []
        for device_id in await client.get_device_ids():
            info = await client.get_device(device_id)
            hood = {
                "connected": info.get("connected"),
                "interfaces": sorted(info.get("introspection") or {}),
            }
            for name in (api.IF_STATUS, api.IF_FEATURES, api.IF_MOTOR, api.IF_DETAILS):
                hood[name] = await client.get_interface(device_id, name)
            hood[api.IF_DETAILS].pop("location", None)
            result.append(hood)
        text = json.dumps(result, indent=2, ensure_ascii=False)
        (ROOT / "faber_data.json").write_text(text + "\n")
        print(text)
        print(f"\nHoods found: {len(result)}. Saved to faber_data.json")


if __name__ == "__main__":
    try:
        if "--ha" in sys.argv:
            copy_address()
        else:
            asyncio.run(main())
    except KeyboardInterrupt:
        sys.exit("\nCancelled")
    except (api.FaberError, ValueError) as err:
        sys.exit(f"Failed: {err}")
