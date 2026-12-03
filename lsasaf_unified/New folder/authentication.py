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
    env_path = Path(env_file)
    # The unified package may live inside the original repo, while the user's
    # existing .env remains at the repo root. Prefer the explicit path.
    if env_path.is_file():
        load_dotenv(env_path)
    elif env_path.name == '.env' and (env_path.parent.parent / '.env').is_file():
        load_dotenv(env_path.parent.parent / '.env')
    else:
        load_dotenv(env_path)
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
