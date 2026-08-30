# information-propagation-no-code

A no-code workbench for exact information-propagation analysis on directed acyclic
networks: reachability reliability, diamond structure, critical path, and flow
capacity — upload a network, click through the analyses, no Julia required.

Two parts:

| | what | stack |
|---|---|---|
| [`server/`](server/) | HTTP API over the analysis toolkits | Julia + HTTP.jl, depends on the registered [`InformationPropagationAnalysis`](https://github.com/Temi-Tory/InformationPropagationAnalysis.jl) package |
| [`frontend/`](frontend/) | the workbench UI | Angular + Nx |

The algorithms themselves live in the **package**, not here — this repo is the
application layer. It is a periodically re-synced snapshot of the server + UI as
they are developed in the research monorepo; see [`scripts/sync.sh`](scripts/sync.sh).

## Run it

### Server (port 8080)

```bash
cd server
julia --project=. -e 'using Pkg; Pkg.instantiate()'
julia --project=. --threads=auto start_server.jl
```

First start is ~1 min slow and prints a `ProbabilityBoundsAnalysis` precompilation
error — that is [a known upstream issue](https://github.com/Temi-Tory/InformationPropagationAnalysis.jl)
on Julia 1.12; the server loads interpreted and runs correctly.

### Frontend

```bash
cd frontend
npm ci
npx nx serve info-prop-ui        # http://localhost:4200
```

The UI talks to `http://localhost:8080` by default (the `API_CONFIG` injection
token in `libs/shared/api-client`); override it to point elsewhere.

### Sample networks

`data/` has a couple of small networks (`power-network`, `KarlNetwork`) with
Float64 / interval / p-box priors, edge capacities and CPM inputs — upload any of
them to try the workbench.

## Relationship to the package

```
InformationPropagationAnalysis.jl   ← the algorithms, registered in General
        ▲
        │  server/Project.toml depends on it
        │
information-propagation-no-code     ← this repo (server + UI)
```

Requires Julia 1.12+ and Node 20+.
