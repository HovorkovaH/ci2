# A09 — Single-page ChEMBL lookup with 3D molecule rendering

This application continues A08. It serves one browser page with a SMILES form.
JavaScript submits searches as JSON to Flask without navigating away. The
backend fetches the first matching molecule from ChEMBL, generates its 3D
structure with Open Babel, renders a PNG with POV-Ray, and returns the compound
fields and image URL as JSON. JavaScript updates the existing page with the
result and rendered image.

## Install Windows Subsystem for Linux (WSL)

If WSL and Ubuntu are not already installed, open PowerShell as Administrator
and run:

```powershell
wsl --install -d Ubuntu
```

Restart Windows if requested, then open the installed Ubuntu application and
finish its first-time setup. Run the remaining commands in the Ubuntu (WSL)
terminal, not in Windows PowerShell.

## Clone the repository

```bash
git clone git@github.com:HovorkovaH/ci2.git
cd ci2/A09
```

If SSH authentication is not configured, use
`https://github.com/HovorkovaH/ci2.git` as the clone URL.

## Install system packages and create a virtual environment

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip openbabel povray
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

Check that the command-line tools are available:

```bash
obabel -V
povray --version
```

The application copies `babel_povray3.inc` into a temporary working directory
for each render, so the Open Babel POV-Ray include is available to POV-Ray.
The include is distributed under GPL-2.0; its license text is included in
`COPYING`.

## Run and use the server

```bash
python app.py
```

Open <http://127.0.0.1:5000> in a browser. Enter a SMILES structure such as
`CC(=O)O` (acetic acid) and press **Search**. The page stays open while it
shows the ChEMBL information and generated 3D image. Enter another structure
to replace the displayed result. Stop the server with Ctrl+C in the terminal.

Internet access is required for ChEMBL lookups. The app binds to
`127.0.0.1` by default; `python app.py --port 5001` selects a different port.

## Run tests

```bash
python -m unittest -v
```

## Push to git 

Verify the latest commit and preapre to push to GitHub again
```git commit -a -m "Update project files"```
```git log -1 --oneline```
```git push```

Reload GitHub to show the changes
