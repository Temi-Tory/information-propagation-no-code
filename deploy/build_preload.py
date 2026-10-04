#!/usr/bin/env python3
"""Stage the example networks for a hosted instance from a thesis-data checkout.

    python build_preload.py <thesis-data dir> <out dir>

Copies only analysis inputs (.EDGES, nodepriors / linkprobabilities / capacities / cpm
JSON, node-mapping) from thesis-data, never results or write-up material, and derives
the two networks thesis-data keeps in non-uploadable form:

  rts24-netinjection / rts24-structural   split from case-studies/rts24 (two .EDGES in one folder)
  flagship-flow-benchmark                 Configurations A and B of case-studies/flow-configs-ab,
                                          built exactly as check_flagship_benchmark.jl does

Writes <out>/manifest.json: one entry per network (folder, group, group_order, description),
which preload.sh uses to upload and label each one. Standard library only.
"""
import json
import re
import shutil
import sys
from pathlib import Path

INPUT_FILE = re.compile(
    r"(\.edges$)|((nodepriors?|linkprob|capacit|cpm).*\.json$)|(node[-_ ]?mapping.*\.txt$)",
    re.IGNORECASE,
)
# folders inside a network dir that hold outputs or write-ups, not inputs
SKIP_DIRS = {"_analysis-results", "responses", "thesis_writing_pack", "superseded-bfs-conversion",
             # staged as its own example (below), so net3 keeps a single edge list
             "net3-supply"}

GROUPS = {
    "case": ("Thesis case studies", 1),
    "named": ("Named networks", 2),
    "bnlearn": ("bnlearn benchmarks", 3),
}

# (group, source dir relative to thesis-data or None if derived, network name, note)
NETWORKS = [
    ("case", "case-studies/net3", "net3", "EPANET Net3 water network, integrated case study (Ch. 10)"),
    ("case", "case-studies/net3/net3-supply", "net3-supply", "EPANET Net3 with the demand super-sink, for the capacity analysis (Ch. 10)"),
    ("case", "case-studies/psplib-j301_1", "psplib-j301_1", "PSPLIB j30 project-scheduling benchmark (Ch. 7)"),
    ("case", None, "rts24-netinjection", "IEEE RTS-24, net-injection model (Ch. 6)"),
    ("case", None, "rts24-structural", "IEEE RTS-24, structural-subset model (Ch. 6, for contrast)"),
    ("case", None, "flagship-flow-benchmark", "43-node flagship flow benchmark, Configurations A and B (Ch. 6)"),
    ("case", "case-studies/drone-networks/drone-network-fw-reliant-centralized", "drone-network-fw-reliant-centralized", "Scotland medical-drone design (Ch. 5)"),
    ("case", "case-studies/drone-networks/drone-network-concentrated-minimal", "drone-network-concentrated-minimal", "Scotland medical-drone design (Ch. 5)"),
    ("case", "case-studies/drone-networks/drone-network-vtol-dense-decentralized", "drone-network-vtol-dense-decentralized", "Scotland medical-drone design (Ch. 5)"),
    ("named", "corpus/named-networks/power-network", "power-network", "Power distribution network"),
    ("named", "corpus/named-networks/power-network-scenarios", "power-network-scenarios", "Power network, operating-case scenarios"),
    ("named", "corpus/named-networks/grid-graph", "grid-graph", "4x4 grid"),
    ("named", "corpus/named-networks/KarlNetwork", "KarlNetwork", "Karl network"),
    ("named", "corpus/named-networks/counterexample-n15", "counterexample-n15", "Counterexample network"),
    ("named", "corpus/named-networks/metro_directed_dag_for_ipm", "metro_directed_dag_for_ipm", "Metro network"),
] + [
    ("bnlearn", f"corpus/bnlearn/{n}", n, "bnlearn structure, synthetic Float64 reliabilities")
    for n in [
        "asia-bnlearn", "cancer-bnlearn", "earthquake-bnlearn", "survey-bnlearn", "sachs-bnlearn",
        "child-bnlearn", "insurance-bnlearn", "alarm-bnlearn", "mildew-bnlearn", "hailfinder-bnlearn",
        "barley-bnlearn", "win95pts-bnlearn", "hepar2-bnlearn", "pathfinder-bnlearn", "munin-sub1",
        "pigs-bnlearn", "link-bnlearn", "munin-dag", "water", "water-highvdemo",
        # andes-bnlearn, diabetes-bnlearn: excluded, exact reliability does not complete (memory);
        # see validation/probability/MASTER_FINDINGS.md. diabetes was OOM-killed on the 16 GB host.
    ]
]


# Input files left out of the hosted examples because the analysis they feed cannot run as
# offered there (preload run of 2026-10-03). The network's other inputs stay. Keys are network
# folder names; values are (path relative to the network folder, reason).
EXCLUDE_FILES = {
    "munin-dag": [
        ("capacity/munin-dag-capacities.json",
         "flow with the UI default kFailure=2 needs C(209,2)=21,736 failure combinations, over the 10,000 limit"),
    ],
    "munin-sub1": [
        ("capacity/munin-sub1-capacities.json",
         "data error: node_capacities lists node 187, which is not in the 186-node graph"),
    ],
    "water": [
        ("Interval Conservative/water-capacities.json", "interval capacities; the flow toolkit is Float64 only"),
        ("Interval Optimistic/water-capacities.json", "interval capacities; the flow toolkit is Float64 only"),
    ],
    "water-highvdemo": [
        ("06 Interval Stress/water-highvdemo-capacities.json", "interval capacities; the flow toolkit is Float64 only"),
    ],
}


def copy_inputs(src: Path, dst: Path, exclude: frozenset = frozenset()) -> None:
    for f in sorted(src.rglob("*")):
        rel = f.relative_to(src)
        if not f.is_file() or any(p in SKIP_DIRS for p in rel.parts[:-1]):
            continue
        if rel.as_posix() in exclude:
            continue
        if INPUT_FILE.search(f.name):
            (dst / rel).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, dst / rel)


def write_json(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2), encoding="utf-8")


def build_rts24(td: Path, out: Path) -> None:
    src = td / "case-studies/rts24"
    ni = out / "rts24-netinjection"
    (ni).mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "rts24-netinjection.EDGES", ni / "rts24-netinjection.EDGES")
    write_json(ni / "Nameplate/rts24-netinjection-nameplate-capacities.json",
               json.loads((src / "rts24-netinjection-capacities.json").read_text(encoding="utf-8")))
    write_json(ni / "Unconstrained generation/rts24-netinjection-unconstrained-capacities.json",
               json.loads((src / "rts24-netinjection-unconstrained-capacities.json").read_text(encoding="utf-8")))

    st = out / "rts24-structural"
    st.mkdir(parents=True, exist_ok=True)
    shutil.copy2(src / "rts24.EDGES", st / "rts24-structural.EDGES")
    write_json(st / "capacity/rts24-structural-capacities.json",
               json.loads((src / "rts24-capacities.json").read_text(encoding="utf-8")))


def build_flagship(td: Path, out: Path) -> None:
    src = td / "case-studies/flow-configs-ab"
    base = json.loads((src / "edge_capacities_flagship.json").read_text(encoding="utf-8"))
    nodes = json.loads((src / "node_capacities_flagship.json").read_text(encoding="utf-8"))["nodes"]
    caps = {(e["source"], e["destination"]): float(e["capacity"]) for e in base["edges"]}

    # Configuration A: base + direct bypass 132 -> 140 (cap 3). B: A + relaxed gateway feeders.
    # Mirrors check_flagship_benchmark.jl exactly.
    cfg_a = dict(caps)
    cfg_a[(132, 140)] = 3.0
    cfg_b = dict(cfg_a)
    cfg_b.update({
        (128, 134): 5.0, (128, 135): 2.0, (129, 134): 4.0, (129, 135): 4.0,
        (130, 134): 3.0, (130, 135): 5.0, (131, 134): 5.0, (131, 135): 3.0,
        (132, 134): 4.0, (132, 135): 4.0, (133, 134): 2.0, (133, 135): 5.0,
    })

    net = out / "flagship-flow-benchmark"
    net.mkdir(parents=True, exist_ok=True)
    (net / "flagship-flow-benchmark.EDGES").write_text(
        "source,destination\n" + "".join(f"{u},{v}\n" for u, v in sorted(cfg_a)), encoding="utf-8")
    for name, cfg, note in [
        ("Configuration A", cfg_a, "base + direct bypass 132->140 (cap 3)"),
        ("Configuration B", cfg_b, "Configuration A + relaxed gateway feeder capacities"),
    ]:
        write_json(net / name / f"flagship-{name[-1].lower()}-capacities.json", {
            "data_type": "Float64",
            "description": f"Flagship flow benchmark, {name}: {note}. Source: thesis-data case-studies/flow-configs-ab.",
            "edges": [{"source": u, "destination": v, "capacity": c} for (u, v), c in sorted(cfg.items())],
            "nodes": nodes,
        })


def summarise(net: Path) -> tuple[int, int, list[str]]:
    edges_file = next(net.glob("*.[Ee][Dd][Gg][Ee][Ss]"))
    pairs = [l.strip() for l in edges_file.read_text(encoding="utf-8").splitlines()[1:]
             if re.match(r"^\s*\d+\s*,\s*\d+", l)]
    nodes = {int(x) for p in pairs for x in p.split(",")}
    names = [f.name.lower() for f in net.rglob("*.json")]
    kinds = []
    if any("nodeprior" in n for n in names) and any("linkprob" in n for n in names):
        kinds.append("reliability")
    if any("capacit" in n for n in names):
        kinds.append("flow")
    if any("cpm" in n for n in names):
        kinds.append("schedule")
    return len(nodes), len(pairs), kinds


def main() -> None:
    td, out = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).resolve()
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    build_rts24(td, out)
    build_flagship(td, out)

    manifest = []
    for group, rel, name, note in NETWORKS:
        net = out / name
        if rel is not None:
            excluded = EXCLUDE_FILES.get(name, [])
            copy_inputs(td / rel, net, frozenset(p for p, _ in excluded))
            for p, why in excluded:
                print(f"  {name}: left out {p} ({why})")
        n_nodes, n_edges, kinds = summarise(net)
        group_name, group_order = GROUPS[group]
        manifest.append({
            "folder": name,
            "group": group_name,
            "group_order": group_order,
            "description": f"{note} · {n_nodes} nodes, {n_edges} edges · {', '.join(kinds) or 'structure only'}",
            "analyses": kinds,
        })
    write_json(out / "manifest.json", manifest)
    print(f"staged {len(manifest)} networks in {out}")


if __name__ == "__main__":
    main()
