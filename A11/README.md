# A11 — Django ChEMBL and POV-Ray chemistry server

A11 is a Django project with one `chemistry` application and three pages:

- **Home** offers links to the two chemistry tools.
- **ChEMBL** accepts a SMILES structure, records each valid submission and its
  receipt time in SQLite, and displays the first matching ChEMBL compound.
- **POV-Ray** accepts a SMILES structure, creates a 3D model with Open Babel,
  records the submitted structure and receipt time, renders a PNG with POV-Ray,
  and displays the image from the project's static files.

All pages extend the shared `chemistry/base.html` template, which provides the
site header and navigation.

## Install prerequisites in WSL/Ubuntu

On Windows, install WSL and Ubuntu from an elevated PowerShell prompt if they
are not already installed:

```powershell
wsl --install -d Ubuntu
```

Restart Windows if requested, open Ubuntu, and complete its first-run setup.
Run the following commands in the Ubuntu terminal. Alternatively, use a native
Ubuntu or other Linux system with Python 3, Open Babel, and POV-Ray.

## Clone the repository

```bash
git clone git@github.com:HovorkovaH/ci2.git
cd ci2/A11
```

If GitHub SSH authentication is not configured, clone with
`https://github.com/HovorkovaH/ci2.git` instead.

## Install system tools and Python dependencies

```bash
sudo apt update
sudo apt install -y python3 python3-venv python3-pip openbabel povray
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
```

The application expects `obabel` and `povray` to be available on `PATH`.
Optional executable paths can be set using the `OPENBABEL_EXECUTABLE` and
`POVRAY_EXECUTABLE` environment variables.

## Create the database and run the server

```bash
export DJANGO_DEBUG=True
python manage.py migrate
python manage.py check
python manage.py runserver
```

`DJANGO_DEBUG=True` lets Django's development server serve the project's static
CSS. For production, turn debug mode off and configure a production static-file
server.

Open <http://127.0.0.1:8000/>. Choose **ChEMBL** to look up a compound and
record the submitted SMILES and UTC receipt time. Choose **POV-Ray** to enter a
SMILES structure and render its 3D image. ChEMBL lookups require Internet
access. Generated PNG files are written to `static/generated/`.


Reload GitHub to show the changes

To run the tests:

```bash
python manage.py test
```

## Push to git 

Verify the latest commit and preapre to push to GitHub again
```git commit -a -m "Update project files"```
```git log -1 --oneline```
```git push```
