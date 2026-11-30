# A08 — ChEMBL SMILES lookup web application

This Flask application accepts a SMILES chemical structure and searches the
ChEMBL database using its molecule-connectivity filter. It displays the first
matching compound, including its ChEMBL ID, preferred name, canonical SMILES,
molecular formula, molecular weight, molecule type, maximum development
phase, and first approval year. The form remains available for another search.

## Clone the repository

```powershell
git clone git@github.com:HovorkovaH/ci2.git
cd ci2
cd A08
```

## Create a virtual environment and install dependencies

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

If PowerShell blocks environment activation, use `.venv\Scripts\python.exe`
instead of `python` in the commands below.

## Run the application

```powershell
python app.py
```

Open <http://127.0.0.1:5000> in a web browser. Enter a SMILES string, such as
`CC(=O)O` for acetic acid, and select **Search**. The first matching record is
shown below the form. Enter another structure in the same form to start a new
lookup. Internet access to the ChEMBL web services is required for searches.

The server binds to `127.0.0.1` by default. To choose another local port:

```powershell
python app.py --port 5001
```

Run the included tests with:

```powershell
python -m unittest
```

## Example page content for acetic acid

After searching for `CC(=O)O`, the compound section displays:

```text
ACETIC ACID
CHEMBL539

Submitted SMILES: CC(=O)O
Canonical SMILES: CC(=O)O
Molecular formula: C2H4O2
Molecular weight: 60.05 g/mol
Molecule type: Small molecule
Maximum development phase: 4
First approval: 1982

Compound data provided by the ChEMBL database.
```
