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

## What is supported

- Input: free-field `.fem` files as HyperMesh writes them (comma separated, `+` continuation lines, Windows line endings, shorthand numbers like `1.5-3`). Only the section between `BEGIN BULK` and `ENDDATA` is read.
- Cards: `GRID`, `CHEXA` with 8 nodes (SOLID185) or 20 nodes (SOLID186), and `CORD2R`, `CORD2C`, `CORD2S` coordinate systems. Nodes in local systems are converted to global coordinates.
- Groups: elements are grouped by HyperMesh component (`$HMCOMP` / `$HMNAME`), which become components in Ansys.

## Not supported yet

- Small and large fixed-field formats (8- and 16-character columns).
- Tetra, penta, pyramid and shell elements (`CTETRA`, `CPENTA`, `CPYRAM`, `CTRIA3`, `CQUAD4`, ...).
- `INCLUDE` files and `CORD1x` coordinate systems.
- Materials, properties, loads, boundary conditions, contacts, rigids and 1D elements. These are left out on purpose.

## Project layout

See [docs/structure.md](docs/structure.md) for a diagram of how the code fits together, and [CLAUDE.md](CLAUDE.md) for development rules.
