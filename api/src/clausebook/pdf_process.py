"""Read a PDF in a process of its own.

PDFium is not thread-safe, and an uploaded PDF is hostile input for a large C++ library. In a
separate process a crash or an endless loop costs that process, not the service. The process
also does not get the service's environment, which holds its secrets.

`anyio.to_process` is not used, because it imports the program's main module again in the
child. On Vercel that module starts the server, and the child never answers.
"""

import os
import pickle
import sys

import anyio

from clausebook.domain.document import DocumentText
from clausebook.pdf import UnreadablePdfError, read_pdf

_TIMEOUT_SECONDS = 25
_one_at_a_time = anyio.CapacityLimiter(1)


async def read_pdf_in_process(data: bytes, max_pages: int) -> DocumentText:
    command = [sys.executable, "-m", "clausebook.pdf_process", str(max_pages)]
    # The host may have added folders to the path that a new interpreter does not know.
    env = {"PYTHONPATH": os.pathsep.join(filter(None, sys.path))}
    if libraries := os.environ.get("LD_LIBRARY_PATH"):
        env["LD_LIBRARY_PATH"] = libraries
    try:
        async with _one_at_a_time:
            with anyio.fail_after(_TIMEOUT_SECONDS):
                finished = await anyio.run_process(command, input=data, check=False, env=env)
    except TimeoutError as error:
        raise UnreadablePdfError("This PDF took too long to read.") from error
    if finished.returncode != 0:
        raise UnreadablePdfError("This PDF could not be read. It may be damaged.")
    result: DocumentText | UnreadablePdfError = pickle.loads(finished.stdout)
    if isinstance(result, UnreadablePdfError):
        raise result
    return result


def _main() -> None:
    result: DocumentText | UnreadablePdfError
    try:
        result = read_pdf(sys.stdin.buffer.read(), int(sys.argv[1]))
    except UnreadablePdfError as error:
        result = error
    sys.stdout.buffer.write(pickle.dumps(result))


if __name__ == "__main__":
    _main()
