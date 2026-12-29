"""在独立的 Actions 运行机上为 Flutter 和 Hub 提供同源 HTTPS。"""

import base64
import hashlib
import os
import socket
import subprocess
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import NamedTuple


class Endpoint(NamedTuple):
    url: str
    ca: Path
    spki: str


@contextmanager
def temporary_https(
    root: Path, web: Path, hub_port: int = 7310, *, team: bool = False
) -> Iterator[Endpoint]:
    root = root.absolute()
    root.mkdir(mode=0o700, parents=True, exist_ok=True)
    if any(root.iterdir()) or not (web / "index.html").is_file():
        raise ValueError("需要空私有目录和已安装的 Web 构件")
    if socket.gethostbyname("funfleet.test") != "127.0.0.1":
        raise ValueError("测试域名必须仅指向回环")
    env = {"PATH": os.environ["PATH"]}

    def openssl(*args: str, data: bytes | None = None) -> bytes:
        return subprocess.check_output(
            ["openssl", *args], input=data, cwd=root, env=env, stderr=subprocess.DEVNULL
        )

    key = ["-newkey", "rsa:2048", "-nodes", "-sha256"]
    openssl(
        "req",
        "-x509",
        *key,
        "-days",
        "1",
        "-subj",
        "/CN=FunFleet ephemeral CA",
        "-addext",
        "basicConstraints=critical,CA:TRUE",
        "-addext",
        "keyUsage=critical,keyCertSign,cRLSign",
        "-keyout",
        "ca.key",
        "-out",
        "ca.pem",
    )
    openssl(
        "req",
        "-new",
        *key,
        "-subj",
        "/CN=funfleet.test",
        "-keyout",
        "server.key",
        "-out",
        "server.csr",
    )
    (root / "extensions").write_text(
        "subjectAltName=DNS:funfleet.test\nbasicConstraints=critical,CA:FALSE\n"
        "extendedKeyUsage=serverAuth\nauthorityKeyIdentifier=keyid,issuer\n"
    )
    openssl(
        "x509",
        "-req",
        "-in",
        "server.csr",
        "-CA",
        "ca.pem",
        "-CAkey",
        "ca.key",
        "-CAcreateserial",
        "-days",
        "1",
        "-extfile",
        "extensions",
        "-out",
        "server.pem",
    )
    (root / "ca.key").unlink()
    der = openssl("pkey", "-in", "server.key", "-pubout", "-outform", "DER")
    spki = base64.b64encode(hashlib.sha256(der).digest()).decode()
    config = root / "nginx.conf"
    limits = ""
    if team:
        assert hub_port == 8820
        limits = (
            Path(__file__).resolve().parents[1] / "scripts/team-limits.conf"
        ).read_text()
        proxy = (
            Path(__file__).resolve().parents[1] / "scripts/team-proxy.conf"
        ).read_text()
    else:
        proxy = f"""
        location ~ ^/(api/|health$) {{
            proxy_pass http://127.0.0.1:{hub_port};
            proxy_set_header Host $http_host;
            proxy_set_header X-Forwarded-Proto https;
            proxy_set_header X-Forwarded-For $remote_addr;
            proxy_http_version 1.1;
            proxy_set_header Connection "";
            proxy_buffering off;
            proxy_read_timeout 90s;
        }}
"""
    config.write_text(f"""
daemon off;
pid nginx.pid;
error_log error.log crit;
events {{}}
http {{
    {limits}
    log_format safe '$request_method $status';
    access_log access.log safe;
    client_body_temp_path body;
    proxy_temp_path proxy;
    fastcgi_temp_path fastcgi;
    uwsgi_temp_path uwsgi;
    scgi_temp_path scgi;
    server {{
        listen 127.0.0.1:8443 ssl;
        server_name funfleet.test;
        ssl_certificate server.pem;
        ssl_certificate_key server.key;
        ssl_protocols TLSv1.2 TLSv1.3;
        if ($host != funfleet.test) {{ return 421; }}
        if ($ssl_server_name != funfleet.test) {{ return 421; }}
        allow 127.0.0.1;
        deny all;
        client_max_body_size 16m;
        {proxy}
        location / {{
            root "{web.absolute()}";
            types {{
                text/html html;
                text/css css;
                application/javascript js mjs;
                application/wasm wasm;
                application/json json;
                image/png png;
                image/svg+xml svg;
                font/woff2 woff2;
                font/ttf ttf;
            }}
        }}
    }}
}}
""")
    with subprocess.Popen(
        ["nginx", "-e", "stderr", "-p", str(root), "-c", str(config)],
        cwd=root,
        env=env,
    ) as server:
        try:
            for _ in range(100):
                if server.poll() is not None:
                    raise RuntimeError("临时 HTTPS 代理启动失败")
                try:
                    with socket.create_connection(("127.0.0.1", 8443), timeout=1):
                        break
                except ConnectionRefusedError:
                    time.sleep(0.05)
            else:
                raise TimeoutError("临时 HTTPS 代理未监听")
            yield Endpoint("https://funfleet.test:8443", root / "ca.pem", spki)
        finally:
            server.terminate()
            server.wait(timeout=5)
            (root / "server.key").unlink()
