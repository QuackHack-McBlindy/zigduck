import asyncio
from dataclasses import dataclass

CLI = "/run/current-system/sw/bin/zigduck-cli"


@dataclass
class CliError(Exception):
    message: str
    stderr: str = ""
    exit_code: int = -1

    def __str__(self) -> str:
        return self.message


async def _run(argv: list[str], timeout: int) -> str:
    try:
        proc = await asyncio.create_subprocess_exec(
            *argv,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
    except FileNotFoundError as e:
        raise CliError(f"Cannot launch {argv[0]}") from e

    try:
        out, err = await asyncio.wait_for(proc.communicate(), timeout)
    except asyncio.TimeoutError:
        try:
            proc.kill()
        except Exception:
            pass
        await proc.wait()
        raise CliError(f"timeout after {timeout}s", "", -1)

    if proc.returncode != 0:
        stderr = err.decode("utf-8", "replace").strip()
        last = stderr.splitlines()[-1] if stderr else f"exit {proc.returncode}"
        raise CliError(last, stderr, proc.returncode)

    return out.decode("utf-8", "replace")


async def run_cli(args: list[str], timeout: int = 20) -> str:
    return await _run([CLI, *args], timeout)


async def run_cmd(argv: list[str], timeout: int = 20) -> str:
    return await _run(argv, timeout)
