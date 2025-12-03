import subprocess
from pathlib import Path


class IcarusBackend:
    """Simple backend that uses Icarus Verilog (iverilog + vvp-style run)."""

    def __init__(
        self,
        iverilog_cmd: str = 'iverilog',
        compile_args: list[str] | None = None,
    ) -> None:
        self.iverilog_cmd = iverilog_cmd
        self.compile_args = compile_args or ['-g2012']

    def run_testbench(
        self,
        run_dir: str | Path,
        module_name: str,
    ) -> str:
        run_dir = Path(run_dir)
        exe_path = run_dir / f'sim_{module_name}'
        module_source = run_dir / f'{module_name}.sv'
        tb_source = run_dir / f'tb_{module_name}.sv'

        compile_cmd = [
            self.iverilog_cmd,
            *self.compile_args,
            '-o',
            str(exe_path),
            str(module_source),
            str(tb_source),
        ]

        subprocess.run(compile_cmd, check=True)

        result = subprocess.run(
            [f'./{exe_path.name}'],
            cwd=run_dir,
            capture_output=True,
            text=True,
            check=False,
        )

        return result.stdout.strip()
