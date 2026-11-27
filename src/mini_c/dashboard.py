"""Dashboard state, background execution, and exports without a UI dependency."""

from dataclasses import dataclass
import csv
import io
import json
import logging
from threading import Event, Lock, Thread
import zipfile

from mini_c.compiler_types import Phase
from mini_c.optimizer import format_optimization_log
from mini_c.pipeline import compile_mips
from mini_c.runner import compare_compilation
from mini_c.tac_format import format_tac
from mini_c.tac_vm import ExecutionLimits, execute_tac


MAX_DOCUMENT_BYTES = 128 * 1024
DEFAULT_SOURCE = """int factorial(int n) {
    if (n <= 1) return 1;
    return n * factorial(n - 1);
}

int main() {
    int n = input();
    print(factorial(n));
    return 0;
}
"""
EXAMPLES = {
    "Factorial": (DEFAULT_SOURCE, "5\n"),
    "Arrays and loops": ("""int main() {
    int values[5];
    int total = 0;
    for (int i = 0; i < 5; i++) {
        values[i] = i * 2;
        total += values[i];
    }
    print(total);
    return total;
}
""", ""),
    "Types and functions": ("""float add(char letter, float value) {
    return letter + value;
}

int main() {
    print(add('A', 1.5));
    print(true);
    print('C');
    return 0;
}
""", ""),
    "Optimization": ("""int main() {
    int x = input();
    int folded = 2 + 3;
    print(x + 0);
    print(x * 2);
    print(folded);
    return 0;
}
""", "4\n"),
    "Runtime diagnostic": ("""int main() {
    int divisor = input();
    print(7);
    print(10 / divisor);
    return 0;
}
""", "0\n"),
}


def read_document(data: bytes) -> str:
    if len(data) > MAX_DOCUMENT_BYTES:
        raise ValueError("File exceeds the dashboard limit of 128 KiB")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError as error:
        raise ValueError("Choose a UTF-8 source file") from error


def check_document(text: str) -> None:
    if len(text.encode("utf-8")) > MAX_DOCUMENT_BYTES:
        raise ValueError("Source and input each have a dashboard limit of 128 KiB")


def snapshot_tree(node: dict, depth: int = 0) -> str:
    """Render the retained syntax snapshot, even after semantic analysis fails."""
    label = node["node"]
    for key in ("name", "operator", "value", "postfix", "array_size", "data_type", "return_type",
                "inferred_type", "symbol_id", "scope_id"):
        if key in node and node[key] is not None and not isinstance(node[key], (dict, list)):
            label += f" {key}={node[key]!r}"
    lines = ["  " * depth + label]
    for value in node.values():
        children = value if isinstance(value, list) else [value]
        for child in children:
            if isinstance(child, dict) and "node" in child:
                lines.append(snapshot_tree(child, depth + 1))
    return "\n".join(lines)


def json_text(value) -> str:
    return json.dumps(value, indent=2, ensure_ascii=True, allow_nan=False)


@dataclass(frozen=True)
class Download:
    name: str
    mime: str
    data: bytes


def dashboard_compilation_data(compilation) -> dict:
    result = compilation.to_dict()
    if compilation.succeeded:
        result["phases"][-1]["artifact"] = {"assembly": compilation.mips_artifact.assembly}
    return result


def make_downloads(compilation, source: str) -> tuple[Download, ...]:
    downloads = [Download("program.c", "text/plain", source.encode("utf-8"))]

    def add(name, value, mime="application/json"):
        text = json_text(value) if mime == "application/json" else value
        downloads.append(Download(name, mime, text.encode("utf-8")))

    add("compilation.json", dashboard_compilation_data(compilation))
    for phase in compilation.phases:
        if not phase.succeeded:
            continue
        if phase.phase is Phase.LEXICAL:
            add("tokens.json", phase.artifact)
            stream = io.StringIO(newline="")
            writer = csv.DictWriter(stream, fieldnames=["token_type", "lexeme", "literal_value", "line", "column"])
            writer.writeheader()
            writer.writerows(phase.artifact)
            add("tokens.csv", stream.getvalue(), "text/csv")
        elif phase.phase is Phase.SYNTAX:
            add("ast.json", phase.artifact)
            add("ast.txt", snapshot_tree(phase.artifact), "text/plain")
        elif phase.phase is Phase.SEMANTIC:
            add("annotated_ast.json", phase.artifact["ast"])
            add("symbols.json", phase.artifact["symbols"])
        elif phase.phase is Phase.INTERMEDIATE:
            add("tac.txt", format_tac(compilation.tac_program), "text/plain")
            add("quadruples.json", phase.artifact["quadruples"])
        elif phase.phase is Phase.OPTIMIZATION:
            add("optimization.json", phase.artifact)
            add("optimized_tac.txt", format_tac(compilation.optimized_program), "text/plain")
            add("optimization_log.txt", format_optimization_log(compilation.optimization_result), "text/plain")
        elif phase.phase is Phase.CODE_GENERATION:
            add("program.asm", compilation.mips_artifact.assembly, "text/plain")
    stream = io.BytesIO()
    with zipfile.ZipFile(stream, "w", compression=zipfile.ZIP_DEFLATED) as archive:
        for item in downloads:
            archive.writestr(item.name, item.data)
    downloads.append(Download("artifacts.zip", "application/zip", stream.getvalue()))
    return tuple(downloads)


@dataclass(frozen=True)
class JobSnapshot:
    running: bool
    stdout: str
    result: object | None
    error: str | None


class ExecutionJob:
    """A worker with its own cancellation signal and output snapshot."""

    def __init__(self, compilation, input_text, mode, limits):
        self.mode = mode
        self._cancelled = Event()
        self._lock = Lock()
        self._stdout = []
        self._result = None
        self._error = None
        self._thread = Thread(target=self._run, args=(compilation, input_text, limits), daemon=True)
        self._thread.start()

    def _append(self, chunk):
        with self._lock:
            self._stdout.append(chunk)

    def _run(self, compilation, input_text, limits):
        try:
            if self.mode == "compare":
                result = compare_compilation(compilation, input_text, limits=limits, cancelled=self._cancelled.is_set)
            else:
                program = compilation.optimized_program if self.mode == "optimized" else compilation.tac_program
                result = execute_tac(program, input_text, limits=limits,
                                     cancelled=self._cancelled.is_set, output=self._append)
            with self._lock:
                self._result = result
        except Exception:
            logging.getLogger(__name__).exception("Dashboard execution failed")
            with self._lock:
                self._error = "Execution failed unexpectedly. Check the server log and compile again."

    @property
    def running(self):
        return self._thread.is_alive()

    def cancel(self):
        self._cancelled.set()

    def join(self, timeout=5):
        self._thread.join(timeout)

    def snapshot(self):
        with self._lock:
            return JobSnapshot(self.running, "".join(self._stdout), self._result, self._error)


class DashboardSession:
    """Changing source/input/settings retires jobs instead of publishing stale data."""

    def __init__(self, source=DEFAULT_SOURCE):
        self.source = source
        self.compilation = None
        self.downloads = ()
        self.job = None
        self.input_text = "5\n"
        self.mode = "optimized"
        self.limits = ExecutionLimits(max_output_chars=100_000)

    def clear_execution(self):
        if self.job is not None:
            self.job.cancel()
        self.job = None

    def clear(self):
        self.clear_execution()
        self.compilation = None
        self.downloads = ()

    def set_source(self, source):
        if source != self.source:
            self.clear()
            self.source = source

    def configure_runtime(self, input_text, mode, limits):
        if mode not in {"original", "optimized"}:
            raise ValueError("Choose original or optimized TAC")
        try:
            check_document(input_text)
        except ValueError:
            self.clear_execution()
            raise
        if (input_text, mode, limits) != (self.input_text, self.mode, self.limits):
            self.clear_execution()
            self.input_text, self.mode, self.limits = input_text, mode, limits

    def compile(self):
        self.clear()
        check_document(self.source)
        self.compilation = compile_mips(self.source)
        self.downloads = make_downloads(self.compilation, self.source)
        return self.compilation

    def start(self, *, compare=False):
        if self.compilation is None or not self.compilation.succeeded:
            raise ValueError("Compile successfully before running the program")
        if self.job is not None and self.job.running:
            raise ValueError("Stop the current execution before starting another")
        self.clear_execution()
        self.job = ExecutionJob(self.compilation, self.input_text,
                                "compare" if compare else self.mode, self.limits)
        return self.job
