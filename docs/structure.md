# fem2cdb structure

How a mesh flows through the tool today. Readers only produce a `Mesh`, writers only consume one, and `mesh.py` sits in the middle so they never know about each other. `fem2cdb_main.py` is the entry point and does the read → convert → write steps itself (there is no separate `translator.py` yet).

Solid boxes exist in the code. Dashed boxes are planned.

```mermaid
flowchart TD
    IN[/"HyperMesh .fem file"/] --> MAIN

    MAIN["fem2cdb_main.py<br>main(): command line<br>convert(): read → to_global → write"]
    ENTRY["fem2cdb command<br>python -m fem2cdb (__main__.py)"] --> MAIN
    RUN["run_fem2cdb.py (repo root)<br>set INPUT_PATH / OUTPUT_PATH, press Run"] -->|"convert()"| MAIN

    subgraph READ["inout/ (reading)"]
        FR["fem_reader.py<br>GRID, CHEXA, CORD2R/C/S,<br>$HMCOMP / $HMNAME groups"]
        NF["nastran_fields.py<br>free field, continuations,<br>shorthand reals, BEGIN BULK → ENDDATA"]
    end

    MESH[("mesh.py<br>Mesh: nodes, elements,<br>coordinate systems, components")]

    subgraph CORE["core/"]
        CO["coordinates.py<br>to_global(): local → global xyz"]
        EM["element_map.py<br>CHEXA 8 → SOLID185<br>CHEXA 20 → SOLID186 + node order"]
    end

    subgraph WRITE["inout/ (writing)"]
        AC["ansys_common.py<br>component names, ID ranges"]
        CW["cdb_writer.py<br>.cdb blocked: ET, NBLOCK,<br>EBLOCK, CMBLOCK"]
        AW["apdl_writer.py<br>.inp: ET, N, EN/EMORE, CM"]
        BW["bdf_writer.py<br>.bdf: GRID, CHEXA"]
    end

    MAIN -->|1. read| FR
    FR --> NF
    FR --> MESH
    MAIN -->|2. convert| CO
    CO --> MESH
    MAIN -->|3. write, format from -f or extension| WRITE
    MESH --> CW
    MESH --> AW
    MESH --> BW
    EM --> CW
    EM --> AW
    AC --> CW
    AC --> AW

    CW --> WB[/"Workbench External Model<br>or MAPDL"/]
    BW --> WB
    AW --> MAPDL[/"MAPDL /INPUT"/]

    TR["translator.py<br>(planned)"]:::planned
    CH["checks.py<br>missing nodes, duplicate IDs,<br>student size limit (planned)"]:::planned
    MAIN -.-> TR
    MAIN -.-> CH
    classDef planned stroke-dasharray: 5 5,color:#888
```

## Build status

```mermaid
flowchart LR
    S1["1. mesh.py +<br>nastran_fields.py ✓"] --> S2["2. fem_reader.py +<br>coordinates.py ✓"]
    S2 --> S3["3. bdf_writer.py ✓"]
    S3 --> S4["4. element_map.py +<br>apdl_writer.py ✓"]
    S4 --> S5["5. cdb_writer.py ✓<br>imports in External Model"]
    S5 --> S6["6. checks.py +<br>polish (next)"]
    S6 --> S7["Later: small/large field,<br>CTETRA, CPENTA, CPYRAM, shells"]
```
