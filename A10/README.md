# A10 — Playwright browser tests for the ChEMBL 3D lookup

A10 continues the A09 chemistry web server and adds browser tests using the
Python Playwright module. The tests reproduce a SMILES search in a Chromium
browser, verify that the ChEMBL result is displayed without leaving the home
page, and check that the returned molecule image is a valid PNG.

## Install Windows Subsystem for Linux (WSL)

If WSL and Ubuntu are not already installed, open PowerShell as Administrator
and run:

```powershell
wsl --install -d Ubuntu
```

Restart Windows if requested, then open Ubuntu and complete its first-time
setup. Run the following installation, application, and test commands in the
Ubuntu (WSL) terminal.

## Clone the repository

```bash
git clone git@github.com:HovorkovaH/ci2.git
cd ci2/A10
```

If SSH authentication is not configured, clone from
`https://github.com/HovorkovaH/ci2.git` instead.

## Install the application and browser prerequisites

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip openbabel povray
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python -m playwright install --with-deps chromium
```

The app uses Open Babel and POV-Ray to generate the image. Playwright installs
Chromium for the browser test. Its Python package is installed in the virtual
environment by `requirements.txt`.

## Run the server

In the first Ubuntu terminal, from `ci2/A10`, activate the environment and run:

```bash
source .venv/bin/activate
python app.py
```

The server listens on <http://127.0.0.1:5000>. Keep it running while testing.
If needed, choose a different port with `python app.py --port 5001`.

## Record or update browser interactions

With the server running, use Playwright codegen to record the browser steps:

```bash
python -m playwright codegen --target python --output tests/test_web.py http://127.0.0.1:5000
```

In the opened browser, enter `CC(=O)O` and press **Search**. Stop recording
after the result appears. Review the generated script and keep its reliable
locators and actions while adding pytest assertions, response checks, and
timeouts as in `tests/test_web.py`.

## Run the tests

Open a second Ubuntu terminal, change to `ci2/A10`, and activate the same
virtual environment:

```bash
source .venv/bin/activate
pytest
```

The browser tests use the running server at `http://127.0.0.1:5000`. To use a
server running on another port, set its URL before running pytest:

```bash
A10_BASE_URL=http://127.0.0.1:5001 pytest
```

The end-to-end search needs Internet access to ChEMBL, plus the Open Babel and
POV-Ray commands installed above. The backend tests in `test_app.py` exercise
input validation, JSON errors, and the renderer handoff with isolated mocks.
The browser tests include a deterministic JavaScript/API rendering test and a
live ChEMBL/Open Babel/POV-Ray test, which runs under WSL/Linux.

## Push to git 

Verify the latest commit and preapre to push to GitHub again
```git commit -a -m "Update project files"```
```git log -1 --oneline```
```git push```

Reload GitHub to show the changes
