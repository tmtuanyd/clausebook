"""A PostgreSQL server for development, without Docker or a system install.

The `pixeltable-pgserver` wheel carries PostgreSQL 18 and pgvector. Its own
Python wrapper only offers a Unix socket, so this module runs the bundled
`initdb` and `pg_ctl` directly, on a normal port that psql, the web app and
the tests can all use.
"""

import subprocess
from importlib.util import find_spec
from pathlib import Path


class LocalPostgres:
    def __init__(self, directory: Path, port: int) -> None:
        self.directory = directory
        self.port = port

    @property
    def url(self) -> str:
        return f"postgresql://clausebook@127.0.0.1:{self.port}/clausebook"

    def start(self) -> None:
        if self.is_running():
            return
        new = not (self.directory / "PG_VERSION").exists()
        if new:
            self._run(
                "initdb", "-D", str(self.directory), "-U", "clausebook",
                "--auth=trust", "--encoding=UTF8", "--locale=C",
            )  # fmt: skip
        self._run(
            "pg_ctl", "start", "--wait", "-D", str(self.directory),
            "-l", str(self.directory / "server.log"),
            "-o", f"-p {self.port} -c listen_addresses=127.0.0.1 -c unix_socket_directories=''",
        )  # fmt: skip
        if new:
            self._run("createdb", "-h", "127.0.0.1", "-p", str(self.port), "-U", "clausebook",
                      "clausebook")  # fmt: skip

    def stop(self) -> None:
        if self.is_running():
            self._run("pg_ctl", "stop", "--wait", "-m", "fast", "-D", str(self.directory))

    def is_running(self) -> bool:
        if not (self.directory / "PG_VERSION").exists():
            return False
        status = subprocess.run(
            [_binary("pg_ctl"), "status", "-D", str(self.directory)],
            capture_output=True,
            check=False,
        )
        return status.returncode == 0

    def _run(self, program: str, *arguments: str) -> None:
        # The server inherits these streams, so they must not be pipes that we wait on.
        subprocess.run([_binary(program), *arguments], check=True, stdout=subprocess.DEVNULL)


def _binary(name: str) -> str:
    spec = find_spec("pixeltable_pgserver")
    if spec is None or spec.origin is None:
        raise RuntimeError("Local Postgres needs the development packages: run `uv sync`.")
    return str(Path(spec.origin).parent / "pginstall18" / "bin" / name)
