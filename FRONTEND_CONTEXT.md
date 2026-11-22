# Mini-C frontend context

The active frontend is the React app in `frontend/`. Run and development
commands are in the [dashboard guide](docs/dashboard.md).

- `frontend/src/App.jsx` owns navigation, the shared toolbar, and settings.
- `frontend/src/WorkspaceView.jsx` owns the source editor, input, and workbench.
- `frontend/src/AstView.jsx` and `frontend/src/Inspectors.jsx` render compiler
  artifacts and source mappings.
- `frontend/src/ExecutionView.jsx` renders the TAC terminal, run results,
  comparisons, and runtime diagnostics.
- `frontend/src/workspace.js` owns request coordination and invalidation.
- `src/mini_c/dashboard_server.py` serves assets and the compiler API.
- `src/mini_c/dashboard.py` implements workspace, execution, and export behavior.

The [design implementation notes](docs/react-dashboard-implementation.md)
map the Stitch handoff to these components. The
[verification guide](docs/react-dashboard-verification.md) covers browser and API
tests.
