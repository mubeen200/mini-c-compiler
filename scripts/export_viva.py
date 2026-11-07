"""Verify the viva fixture and export a self-contained demonstration bundle."""

import argparse
import hashlib
import io
import json
from pathlib import Path
import platform
import sys
import zipfile

from mini_c import __version__
from mini_c.dashboard import make_downloads
from mini_c.pipeline import compile_mips
from mini_c.tac_vm import execute_tac


ROOT = Path(__file__).resolve().parents[1]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, default=Path("output/viva"))
    args = parser.parse_args(argv)
    try:
        # Keep physical newlines for byte-exact exports and verification hashes.
        source_bytes = (ROOT / "examples/viva_demo.c").read_bytes()
        input_bytes = (ROOT / "examples/viva_demo.input.txt").read_bytes()
        source = source_bytes.decode("utf-8")
        inputs = input_bytes.decode("utf-8")
        expected = json.loads((ROOT / "examples/viva_demo.expected.json").read_text(encoding="utf-8"))
        compilation = compile_mips(source)
        if not compilation.succeeded:
            for diagnostic in compilation.diagnostics:
                print(diagnostic, file=sys.stderr)
            return 1
        executions = {}
        for label, program in (("original", compilation.tac_program), ("optimized", compilation.optimized_program)):
            result = execute_tac(program, inputs)
            observed = {"stdout": result.stdout,
                        "return_value": result.return_value.value if result.return_value else None,
                        "input_consumed": result.input_consumed}
            if not result.succeeded or observed != expected:
                print(f"[Acceptance Error]: {label} execution differs from the saved expected fixture", file=sys.stderr)
                return 1
            executions[label] = result.to_dict()
        verification = {
            "compiler_version": __version__, "python_version": platform.python_version(),
            "source_sha256": hashlib.sha256(source_bytes).hexdigest(),
            "input_sha256": hashlib.sha256(input_bytes).hexdigest(),
            "expected": expected, "executions": executions,
            "target_execution": "Not run by this exporter; use the actual simulator tests",
        }
        files = {item.name: item.data for item in make_downloads(compilation, source) if item.name != "artifacts.zip"}
        files["input.txt"] = input_bytes
        files["expected_stdout.txt"] = expected["stdout"].encode()
        files["expected.json"] = (json.dumps(expected, indent=2) + "\n").encode()
        files["verification.json"] = (json.dumps(verification, indent=2) + "\n").encode()
        bundle = io.BytesIO()
        with zipfile.ZipFile(bundle, "w", compression=zipfile.ZIP_DEFLATED) as archive:
            for name, data in files.items():
                archive.writestr(name, data)
        files["viva_bundle.zip"] = bundle.getvalue()
        args.output_dir.mkdir(parents=True, exist_ok=True)
        for name, data in files.items():
            (args.output_dir / name).write_bytes(data)
    except (OSError, UnicodeError, ValueError) as error:
        print(f"[Acceptance Error]: {error}", file=sys.stderr)
        return 2
    print(f"Verified original and optimized VM behavior; exported {len(files)} files to {args.output_dir}")
    print("Actual simulator execution remains a separate check.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
