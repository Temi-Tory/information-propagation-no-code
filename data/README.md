# Sample networks

Small networks to upload into the workbench. Each has:

- `<name>.EDGES` — the DAG (CSV, `source,destination` header)
- `float/`, `interval/`, `pbox/` — node priors + link probabilities in each value form
- `capacity/` — edge (and node) capacities for flow analysis
- `cpm/` — node durations + edge delays for critical-path analysis

| network | nodes | notes |
|---|---|---|
| `power-network` | 23 | synthetic power-distribution DAG, 3 sources |
| `KarlNetwork` | — | small reference network, all value forms |

More networks are in the research monorepo's `dag_ntwrk_files/`.
