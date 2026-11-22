# React dashboard

The workspace uses React for the interface and Python for compilation,
execution, and artifacts. The [implementation notes](react-dashboard-implementation.md)
map the supplied design screens to live views.

## Run locally

Install Python 3.12+ and Node.js 20.19+ (20.x) or Node.js 22.12+. From the
repository root:

```sh
python -m pip install -e ".[dev]"
npm ci --prefix frontend
npm run build --prefix frontend
python -m mini_c dashboard
```

Open [the workspace](http://127.0.0.1:8501). The command accepts `--host` and
`--port`. The default loopback address is intended for local development and
demonstration. To run from source without installing Python dependencies, set
`PYTHONPATH=src` before the Python command.

## Use the workspace

1. The Factorial example opens compiled with input `5`. Select **Run** for
   output `120`, or **Compare** to execute both TAC versions on the same input.
2. Select an example or open a UTF-8 `.c`, `.mc`, or `.txt` file. Compile edited
   or uploaded source with **Compile** or Control/Command+B.
3. Follow the status bar through all six phases. Inspect tokens, the AST,
   symbol scopes, original and optimized TAC, and the assembly source map.
4. Adjust the execution limits in **Settings**. **Stop** cancels an active run
   or comparison. The console retains available stdout on runtime errors.
5. Use **Artifacts** for individual exports or **Download all** for a ZIP.
   Execution results support separate stdout and JSON downloads.

Source and input each have a 128 KiB UTF-8 limit. Source edits clear prior
compilation and execution results. Input, mode, and limit changes retire prior
execution results. The compiler retains successful phase artifacts on errors.
The built-in execution engine is the TAC VM. For MIPS execution, use the
existing [MARS](mips.md) and [SPIM](spim.md) commands.

## Develop the frontend

Start the Python API and the Vite development server in separate terminals:

```sh
python -m mini_c dashboard --api-only
```

```sh
npm run dev --prefix frontend
```

Open the local address printed by Vite. Vite proxies `/api` to the Python server
at port 8501. The production build places compiled assets under
`src/mini_c/dashboard_static/` for the dashboard server. Build these assets
before building a Python wheel intended to include the dashboard. The compiler
CLI and VM can be installed and run independently of the frontend build.

See [dashboard verification](react-dashboard-verification.md) for test commands
and expected results.
