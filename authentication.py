import os
import tempfile

from pathlib import Path
from contextlib import contextmanager
from dotenv import load_dotenv

load_dotenv()


def quote(value):
    if any(c in value for c in "\r\n\0"):
        raise ValueError("Invalid credential characters")

    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


@contextmanager
def lsasaf_auth():

    username = quote(os.environ["LSASAF_USERNAME"])
    password = quote(os.environ["LSASAF_PASSWORD"])

    previous = os.environ.get("NETRC")

    with tempfile.TemporaryDirectory() as directory:

        netrc = Path(directory) / ".netrc"

        netrc.touch(mode=0o600)

        netrc.write_text(
            "machine thredds.lsasvcs.ipma.pt\n"
            f"  login {username}\n"
            f"  password {password}\n",
            encoding="utf-8"
        )

        netrc.chmod(0o600)

        os.environ["NETRC"] = str(netrc)

        try:
            yield

        finally:
            if previous is None:
                os.environ.pop("NETRC", None)
            else:
                os.environ["NETRC"] = previous