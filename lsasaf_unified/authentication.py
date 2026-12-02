"""Set NETRC once for a serial CLI or one-worker service. Never log credentials."""
import os
import tempfile
from pathlib import Path
from contextlib import contextmanager
from dotenv import load_dotenv

HOST = 'thredds.lsasvcs.ipma.pt'

def credentials():
    return os.environ['LSASAF_USERNAME'], os.environ['LSASAF_PASSWORD']

def quote(s):
    if any(c in s for c in '\r\n\0'):
        raise ValueError('Invalid credential characters')
    return '"' + s.replace('\\', '\\\\').replace('"', '\\"') + '"'

@contextmanager
def auth_scope(env_file='.env'):
    load_dotenv(env_file)
    # A provisioned NETRC is useful for production and distributed workers.
    if os.environ.get('NETRC'):
        yield
        return
    user, password = credentials()
    with tempfile.TemporaryDirectory() as directory:
        p = Path(directory) / 'netrc'
        p.touch(mode=0o600)
        p.write_text(f'machine {HOST}\n login {quote(user)}\n password {quote(password)}\n', encoding='utf-8')
        p.chmod(0o600)
        os.environ['NETRC'] = str(p)
        try:
            yield
        finally:
            os.environ.pop('NETRC', None)
