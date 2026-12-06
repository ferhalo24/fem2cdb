# fem2cdb

Convert the **mesh** of a HyperMesh / OptiStruct `.fem` file into a file Ansys can read. The main output is a blocked `.cdb` file, which Ansys Workbench imports through an **External Model** system.

Why: HyperMesh Student exports `.fem`, but Ansys Student has no `.fem` reader.

fem2cdb translates nodes and elements only. Materials, properties, loads and boundary conditions are set up in Ansys afterwards.

## Quick start (no installation)

The easiest way, for example for students:

1. Download the repo: on GitHub click **Code → Download ZIP** and unzip it (or `git clone` it).
2. Open `run_fem2cdb.py` in the unzipped folder, in VS Code or any editor.
3. At the top, set your files:
   ```python
   INPUT_PATH = r"C:\Users\me\Desktop\bracket.fem"
   OUTPUT_PATH = r"C:\Users\me\Desktop\bracket.cdb"
   ```
   Keep the `r` before the quotes so Windows backslashes work. The output extension picks the format (`.cdb`, `.inp` or `.bdf`). A plain file name like `"bracket.fem"` means a file in the same folder as the script.
4. Run it: press **Run** in VS Code, or type `py run_fem2cdb.py` in a terminal in that folder.

It prints how many nodes and elements it wrote. All you need is Python 3.10 or newer.

## Install as a command (optional)

You need Python 3.10 or newer. No other packages are needed.

```
py -m pip install git+https://github.com/ferhalo24/fem2cdb
```

On macOS or Linux, use `python3 -m pip` instead of `py -m pip`. To work on the code itself, clone the repo and run `py -m pip install -e . pytest` inside it.

## Usage

```
fem2cdb model.fem -o model.cdb
```

The output format comes from the extension you give with `-o`:

| Output | Use |
|---|---|
| `model.cdb` | Blocked Ansys database file. Use this for Workbench External Model. |
| `model.inp` | APDL commands (`N`, `EN`). Read it in MAPDL with `/INPUT`. Handy for checking. |
| `model.bdf` | Nastran bulk data, mesh only. External Model can read this too. |

To pick the format yourself, add `-f cdb`, `-f inp` or `-f bdf`. If the `fem2cdb` command isn't found (common on Windows), run the same thing as:

```
py -m fem2cdb model.fem -o model.cdb
```

fem2cdb prints how many nodes and elements it wrote, and lists any cards it skipped (for example materials or properties), so you can see what was left out.

## Import into Ansys Workbench

1. In Workbench, drag **External Model** (under Component Systems) onto the Project Schematic.
2. Double-click **Setup**, and in the table click the file cell to browse to your `.cdb` file.
3. In the file's properties, set **Application Source** to **ANSYS**.
4. Set the **Unit System** to the units your HyperMesh model uses. For a model drawn in millimetres, choose a **mm** system. fem2cdb doesn't change units.
5. Update the External Model, then connect it to the **Model** cell of a structural analysis (for example Static Structural).
6. Each HyperMesh component appears as a Named Selection. Assign materials and, for shells later on, thicknesses in Mechanical.

## Input requirements

Before converting, make sure your `.fem` file meets these:

1. **Free-field format (comma separated).** Lines must look like `GRID,1,,10.0,0.0,0.0,`, not fixed 8- or 16-character columns. HyperMesh's OptiStruct export writes free field by default, so a plain export usually works. Open the file in a text editor to check: if the `GRID` and element lines have commas between the values, it's fine. If they're lined up in columns with no commas, look in HyperMesh's export options for the free / fixed field format setting and choose free (comma) format.
2. **Solid hexa, penta and tetra elements only (for now).** The mesh must be made of `CHEXA` (8 or 20 nodes), `CPENTA` (6 or 15 nodes) and `CTETRA` (4 or 10 nodes) elements. Pyramids, shells and beams are not converted yet (see below). If the file has them, fem2cdb leaves them out and lists them on the "Skipped" line it prints, so always read that line: a mesh with skipped elements is incomplete.
3. **Everything in one file.** `INCLUDE` files are not followed.
4. **Know your units.** fem2cdb copies coordinates as they are. If you meshed in millimetres, choose a millimetre unit system in Workbench.

## Supported elements

| HyperMesh / Nastran card | Nodes | Ansys element | Status |
|---|---|---|---|
| `CHEXA` | 8 | SOLID185 | Supported |
| `CHEXA` | 20 | SOLID186 | Supported |
| `CTETRA` | 4 | SOLID185 (tetrahedral form, K = L, M = N = O = P) | Supported |
| `CTETRA` | 10 | SOLID187 | Supported |
| `CPENTA` (wedge) | 6 | SOLID185 (prism form, K = L, O = P) | Supported |
| `CPENTA` (wedge) | 15 | SOLID186 (prism form) | Supported |
| `CPYRAM` | 5 / 13 | SOLID185 / SOLID186 | Not yet |
| `CTRIA3`, `CQUAD4`, `CTRIA6`, `CQUAD8` (shells) | 3-8 | SHELL181 / SHELL281 | Not yet |
| `CBAR`, `CBEAM`, `CROD` (beams) | 2 | BEAM188 / LINK180 | Not yet |

The Ansys element type in the `.cdb` only describes the element's shape. Workbench Mechanical normally picks the element formulation for your analysis when it reads the mesh, so a thermal or coupled-field analysis should still get its own elements. It's worth checking this the first time you run a new analysis type.

## What is supported

- Input: free-field `.fem` files as HyperMesh writes them (comma separated, `+` continuation lines, Windows line endings, shorthand numbers like `1.5-3`). Only the section between `BEGIN BULK` and `ENDDATA` is read.
- Cards: `GRID`, `CHEXA` with 8 nodes (SOLID185) or 20 nodes (SOLID186), `CPENTA` with 6 nodes (SOLID185) or 15 nodes (SOLID186), `CTETRA` with 4 nodes (SOLID185) or 10 nodes (SOLID187), and `CORD2R`, `CORD2C`, `CORD2S` coordinate systems. Nodes in local systems are converted to global coordinates.
- Groups: elements are grouped by HyperMesh component (`$HMCOMP` / `$HMNAME`), which become components in Ansys.

## Not supported yet

- Small and large fixed-field formats (8- and 16-character columns).
- Pyramid and shell elements (`CPYRAM`, `CTRIA3`, `CQUAD4`, ...).
- `INCLUDE` files and `CORD1x` coordinate systems.
- Materials, properties, loads, boundary conditions, contacts, rigids and 1D elements. These are left out on purpose.

## Project layout

See [docs/structure.md](docs/structure.md) for a diagram of how the code fits together, and [CLAUDE.md](CLAUDE.md) for development rules.
