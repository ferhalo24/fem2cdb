# fem2cdb structure

How a mesh flows through the tool. Readers only produce a `Mesh`, writers only consume one, and `mesh.py` sits in the middle so they never know about each other.

```mermaid
flowchart TD
    IN[/"HyperMesh .fem file<br>(or TestMesh_Cube.txt)"/] --> CLI

    CLI["fem2cdb_main.py (main entry point)<br>fem2cdb input.fem -o out.inp --format inp"] --> TR

    subgraph CORE["core/"]
        TR["translator.py<br>read → transform → validate → write"]
        CO["coordinates.py<br>CORD2R/C/S → global xyz"]
        EM["element_map.py<br>Nastran → Ansys types + node order"]
        CH["checks.py<br>missing nodes, duplicate IDs,<br>student size limit"]
    end

    subgraph READ["inout/ (readers)"]
        NF["nastran_fields.py<br>small / large / free field,<br>continuations, 1.5-3 reals"]
        FR["fem_reader.py<br>GRID, CHEXA, CTETRA, CQUAD4 ..."]
    end

    MESH[("mesh.py<br>Mesh: nodes, elements, groups")]

    subgraph WRITE["inout/ (writers)"]
        BW["bdf_writer.py<br>.bdf"]
        AW["apdl_writer.py<br>.inp (N / EN macro)"]
        CW["cdb_writer.py<br>.cdb blocked (NBLOCK / EBLOCK)"]
    end

    TR -->|1. read| FR
    FR --> NF
    NF --> FR
    FR --> MESH
    TR -->|2. transform| CO
    CO --> MESH
    TR -->|3. validate| CH
    CH -.->|warnings / errors| TR
    MESH --> CH
    TR -->|4. write| WRITE
    MESH --> BW
    MESH --> AW
    MESH --> CW
    EM --> AW
    EM --> CW

    BW --> OUT1[/"Workbench External Model"/]
    CW --> OUT1
    AW --> OUT2[/"MAPDL /INPUT → CDWRITE → .cdb"/]
```

## Build order (from the project plan)

```mermaid
flowchart LR
    S1["1. mesh.py +<br>nastran_fields.py"] --> S2["2. fem_reader.py +<br>coordinates.py"]
    S2 --> S3["3. bdf_writer.py<br>(first usable output)"]
    S3 --> S4["4. element_map.py +<br>apdl_writer.py"]
    S4 --> S5["5. cdb_writer.py"]
    S5 --> S6["6. checks.py +<br>CLI polish"]
```
