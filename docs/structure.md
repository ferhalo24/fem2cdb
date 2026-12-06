# fem2cdb structure

How a mesh flows through the tool. There is one pipeline, `convert()` in `src/fem2cdb/fem2cdb_main.py`, and both ways of running the tool go through it.

Readers only produce a `Mesh` and writers only consume one, so `mesh.py` sits in the middle and readers and writers never import each other.

Solid boxes exist in the code. The dashed box is planned.

## Flow of information

```mermaid
flowchart TD
    subgraph START["Step 1: start"]
        RUN["run_fem2cdb.py<br>set INPUT_PATH / OUTPUT_PATH, press Run"]
        CLI["fem2cdb command / python -m fem2cdb<br>fem2cdb_main.main()"]
    end

    CONVERT{{"fem2cdb_main.convert()<br>input path, output path, format"}}
    RUN --> CONVERT
    CLI --> CONVERT

    IN[/".fem text file"/] --> NF

    subgraph READ["Step 2: read (inout/)"]
        NF["nastran_fields.py<br>keep BEGIN BULK → ENDDATA,<br>split commas, join + lines,<br>1.5-3 → 1.5e-3"]
        FR["fem_reader.py<br>cards → GRID, CHEXA, CPENTA, CTETRA, CORD2R/C/S<br>$HMCOMP / $HMNAME → components<br>other cards → skipped count"]
        NF -->|"cards and comments"| FR
    end

    CONVERT -->|"read_fem()"| FR
    FR -->|"Mesh (local coordinates)"| MESH

    MESH[("mesh.py: Mesh<br>nodes, elements,<br>coordinate systems, components")]

    subgraph CONV["Step 3: convert (core/)"]
        CO["coordinates.py<br>to_global(): CORD2R/C/S → global xyz"]
    end

    MESH --> CO
    CONVERT -->|"to_global()"| CO
    CO -->|"Mesh (global coordinates)"| MESH2

    MESH2[("Mesh, global")]

    CH["checks.py (planned)<br>missing node refs, unused nodes,<br>collapsed elements, skipped-card summary"]:::planned
    MESH2 -.-> CH

    subgraph WRITE["Step 4: write (inout/), format from -f or output extension"]
        CW["cdb_writer.py<br>.cdb blocked: ET, NBLOCK,<br>EBLOCK, CMBLOCK"]
        AW["apdl_writer.py<br>.inp: ET, N, EN/EMORE, CM"]
        BW["bdf_writer.py<br>.bdf: GRID, CHEXA, CPENTA, CTETRA"]
    end

    EM["core/element_map.py<br>CHEXA 8 / CPENTA 6 / CTETRA 4 → SOLID185,<br>CHEXA 20 / CPENTA 15 → SOLID186,<br>CTETRA 10 → SOLID187, Ansys node order"]
    AC["inout/ansys_common.py<br>component names, ID ranges"]

    MESH2 --> CW
    MESH2 --> AW
    MESH2 --> BW
    EM --> CW
    EM --> AW
    AC --> CW
    AC --> AW

    CW --> WB[/"Workbench External Model"/]
    BW --> WB
    AW --> MAPDL[/"MAPDL /INPUT"/]

    classDef planned stroke-dasharray: 5 5,color:#888
```

## Who does what

| Step | File | Input → output |
|---|---|---|
| Start | `run_fem2cdb.py` or `fem2cdb_main.main()` | paths and format → call to `convert()` |
| Read text | `inout/nastran_fields.py` | `.fem` lines → cards (name + fields) and `$` comments |
| Read mesh | `inout/fem_reader.py` | cards → `Mesh` with nodes in their own coordinate systems |
| Convert | `core/coordinates.py` | `Mesh` → same `Mesh` with every node in global xyz |
| Map elements | `core/element_map.py` | Nastran element → Ansys type and node order (used by the Ansys writers) |
| Write | `inout/cdb_writer.py`, `apdl_writer.py`, `bdf_writer.py` | `Mesh` → output file |
| Check (planned) | `core/checks.py` | `Mesh` → report before writing |

## Build status

```mermaid
flowchart LR
    S1["mesh.py +<br>nastran_fields.py ✓"] --> S2["fem_reader.py +<br>coordinates.py ✓"]
    S2 --> S3["bdf_writer.py ✓"]
    S3 --> S4["element_map.py +<br>apdl_writer.py ✓"]
    S4 --> S5["cdb_writer.py ✓<br>imports in External Model"]
    S5 --> S6["run_fem2cdb.py ✓"]
    S6 --> S7b["CTETRA, CPENTA ✓"]
    S7b --> S7["checks.py (next)"]
    S7 --> S8["Later: CPYRAM,<br>shells, fixed-field input"]
```
