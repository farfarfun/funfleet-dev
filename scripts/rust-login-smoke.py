"""Run from the workspace root with the previous debug binary and Python cryptography."""
import os
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import sleep

BASELINE = '9c1bdc1b0c4760908feac428f7f10dbb7d0f8ac9'


def run(root):
    # Reuse the signed OIDC provider and HTTP client from the frozen baseline.
    from console_login import BOOTSTRAP, Client, finish, fixture, provider, running

    with provider() as issuer:
        suite = fixture(root, issuer)
        with running(suite):
            # The Rust debug fixture pins the callback origin to its own loopback
            # port. Keep that Origin while sending HTTP through the new Hub.
            with socket.socket() as sock:
                sock.bind(('127.0.0.1', 0))
                suite.port = sock.getsockname()[1]
            env = dict(PATH=os.environ['PATH'], HOME=str(root),
                       FUNFLEET_LOGIN='casdoor', FUNFLEET_PORT=str(suite.port),
                       FUNFLEET_IDENTITY_URL=suite.url, FUNFLEET_TEAM_ORIGIN=suite.url,
                       FUNFLEET_RUNNER_TOKEN=suite.worker)
            hub = subprocess.Popen(['./funfleet', 'hub'], env=env, stdout=subprocess.DEVNULL)
            try:
                browser = Client(suite)
                for _ in range(100):
                    assert hub.poll() is None
                    try:
                        browser.call('GET', '/health')
                        break
                    except ConnectionRefusedError:
                        sleep(0.1)
                else:
                    raise TimeoutError('FunFleet launch')
                caps = '/api/v2/capabilities'
                assert browser.call('GET', caps)['bindingRequired']
                finish(browser, browser.start('owner', bootstrap=BOOTSTRAP))
                assert not browser.call('GET', caps)['bindingRequired']
                for attempt in range(2):
                    if attempt:
                        finish(browser, browser.start('owner'))
                    me = browser.call('GET', '/api/v2/me')
                    assert me['console'] and me['role'] == 'owner'
                    login = browser.call('POST', '/api/auth', {'casdoor': me['session']})
                    headers = {'Authorization': 'Bearer ' + login['token']}
                    browser.call('GET', '/api/storage/sqlite', headers=headers)
                    browser.call('POST', '/api/v2/auth/logout', {}, headers={'X-FunFleet-Session': me['session']})
                    browser.call('GET', '/api/storage/sqlite', status=401, headers=headers)
                print('Rust identity + HAPI: binding, signed callback, owner session, logout and repeat login passed')
            finally:
                hub.terminate()
                hub.wait(timeout=8)


with TemporaryDirectory() as directory:
    root = Path(directory)
    files = subprocess.check_output(['git', 'ls-tree', '--name-only', BASELINE + ':test'], text=True)
    for name in files.splitlines():
        if name.endswith('.py') and name.startswith(('team', 'console_login')):
            (root / name).write_bytes(subprocess.check_output(['git', 'show', BASELINE + ':test/' + name]))
    sys.path.insert(0, directory)
    run(root)
