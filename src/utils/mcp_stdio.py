"""FastMCP stdio helpers with strict LF line endings across platforms."""

from __future__ import annotations

import importlib
import importlib.util
import os
import sys
from io import TextIOWrapper

import anyio
from mcp.server.stdio import stdio_server


def create_text_stdio():
    """Wrap stdio in UTF-8 text mode without platform newline translation."""
    stdin = anyio.wrap_file(TextIOWrapper(sys.stdin.buffer, encoding="utf-8", newline=""))
    stdout = anyio.wrap_file(TextIOWrapper(sys.stdout.buffer, encoding="utf-8", newline=""))
    return stdin, stdout


async def run_fastmcp_stdio_async(fastmcp):
    """Run a FastMCP server over stdio using strict LF-delimited JSON."""
    stdin, stdout = create_text_stdio()
    async with stdio_server(stdin=stdin, stdout=stdout) as (read_stream, write_stream):
        await fastmcp._mcp_server.run(  # noqa: SLF001 - no public injection point exists yet
            read_stream,
            write_stream,
            fastmcp._mcp_server.create_initialization_options(),
        )


#: Native extensions whose first import deadlocks when it happens on a tool
#: worker thread while the stdio loop is running. Measured on Windows 11,
#: Python 3.12, scipy's OpenBLAS build: `plan_beat_cuts` (librosa -> numba ->
#: scipy.linalg) hung forever inside `ExtensionFileLoader.create_module` for
#: `scipy/linalg/blas.py`. The same call returned in ~10s in-process or from a
#: plain thread, and importing scipy.linalg on the main thread first fixed it.
#: OPENBLAS_NUM_THREADS=1 did not.
WINDOWS_PRELOAD_MODULES = ("scipy.linalg",)
PRELOAD_ENV = "DAVINCI_RESOLVE_MCP_PRELOAD_NATIVE"


def preload_native_extensions(modules=WINDOWS_PRELOAD_MODULES, *, platform=None, environ=None):
    """Import deadlock-prone optional native extensions on the main thread.

    Windows only; set DAVINCI_RESOLVE_MCP_PRELOAD_NATIVE=0 to skip. Modules
    that are not installed are skipped without importing anything, so the
    core install (no scipy) pays nothing. Returns the modules imported.
    """
    platform = sys.platform if platform is None else platform
    environ = os.environ if environ is None else environ
    if not platform.startswith("win") or environ.get(PRELOAD_ENV, "1") == "0":
        return []
    loaded = []
    for name in modules:
        try:
            if importlib.util.find_spec(name.split(".")[0]) is None:
                continue
            importlib.import_module(name)
            loaded.append(name)
        except Exception as exc:  # optional extra; its own tool reports the failure
            print(f"davinci-resolve-mcp: preload of {name} skipped: {exc}", file=sys.stderr)
    return loaded


def run_fastmcp_stdio(fastmcp):
    """Synchronous entrypoint for strict-LF FastMCP stdio."""
    preload_native_extensions()
    anyio.run(lambda: run_fastmcp_stdio_async(fastmcp))
