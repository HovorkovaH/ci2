import argparse
import logging
import os
import subprocess
import sys
import tempfile
import uuid
from pathlib import Path
from shutil import copy2
from typing import Any, Dict, List, Optional, Union

from flask import Flask, jsonify, render_template, request, url_for
from requests.exceptions import RequestException


LOGGER = logging.getLogger(__name__)
MAX_SMILES_LENGTH = 500
RENDER_SIZE = (900, 700)
TOOLS_TIMEOUT_SECONDS = 90


class ChEMBLServiceError(Exception):
    """Raised when the ChEMBL service cannot complete a molecule lookup."""


class InvalidSMILESError(Exception):
    """Raised when ChEMBL cannot parse the submitted SMILES structure."""


class VisualizationError(Exception):
    """Raised when Open Babel or POV-Ray cannot create a molecule image."""


def find_compound(smiles: str) -> Optional[Dict[str, Any]]:
    from chembl_webresource_client.http_errors import (
        BaseHttpException,
        HttpBadRequest,
    )
    from chembl_webresource_client.new_client import new_client

    try:
        record = new_client.molecule.filter(
            molecule_structures__canonical_smiles__connectivity=smiles
        )[0]
    except HttpBadRequest as error:
        raise InvalidSMILESError from error
    except (RequestException, BaseHttpException) as error:
        raise ChEMBLServiceError from error

    if not record:
        return None

    structures = record.get("molecule_structures") or {}
    properties = record.get("molecule_properties") or {}
    return {
        "name": record.get("pref_name") or "Name not available",
        "chembl_id": record.get("molecule_chembl_id") or "Not available",
        "canonical_smiles": structures.get("canonical_smiles") or smiles,
        "formula": properties.get("full_molformula") or "Not available",
        "molecular_weight": properties.get("full_mwt") or "Not available",
        "molecule_type": record.get("molecule_type") or "Not available",
        "max_phase": _format_phase(record.get("max_phase")),
        "first_approval": record.get("first_approval") or "Not available",
    }


def _format_phase(value: Optional[Union[str, float]]) -> str:
    if value is None:
        return "Not available"
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return str(value)


def create_molecule_image(smiles: str, app: Flask) -> str:
    generated_dir = Path(app.static_folder) / "generated"
    image_name = f"{uuid.uuid4().hex}.png"
    image_path = generated_dir / image_name
    include_file = Path(app.root_path) / "babel_povray3.inc"

    if not include_file.is_file():
        raise VisualizationError("The Open Babel POV-Ray include file is missing.")

    try:
        generated_dir.mkdir(parents=True, exist_ok=True)
        with tempfile.TemporaryDirectory(prefix="chembl-molecule-") as work_dir:
            work_path = Path(work_dir)
            input_path = work_path / "molecule.smi"
            scene_path = work_path / "molecule.pov"
            input_path.write_text(f"{smiles}\n", encoding="utf-8")
            copy2(include_file, work_path / include_file.name)

            subprocess.run(
                [
                    app.config["OPENBABEL_EXECUTABLE"],
                    str(input_path),
                    "--gen3D",
                    "-O",
                    str(scene_path),
                ],
                check=True,
                capture_output=True,
                text=True,
                timeout=TOOLS_TIMEOUT_SECONDS,
                cwd=work_path,
            )
            if not scene_path.is_file():
                raise VisualizationError("Open Babel did not create a POV-Ray scene.")

            if os.name == "nt":
                povray_command = [
                    app.config["POVRAY_EXECUTABLE"],
                    "/RENDER",
                    str(scene_path),
                    "/EXIT",
                    f"+W{RENDER_SIZE[0]}",
                    f"+H{RENDER_SIZE[1]}",
                    "+FN",
                    f"+O{image_path}",
                ]
            else:
                povray_command = [
                    app.config["POVRAY_EXECUTABLE"],
                    f"+I{scene_path}",
                    f"+O{image_path}",
                    f"+W{RENDER_SIZE[0]}",
                    f"+H{RENDER_SIZE[1]}",
                    "+FN",
                    "-D",
                ]
            subprocess.run(
                povray_command,
                check=True,
                capture_output=True,
                text=True,
                timeout=TOOLS_TIMEOUT_SECONDS,
                cwd=work_path,
            )
            if not image_path.is_file() or image_path.stat().st_size == 0:
                raise VisualizationError("POV-Ray did not create the molecule image.")
            with image_path.open("rb") as rendered_image:
                if rendered_image.read(8) != b"\x89PNG\r\n\x1a\n":
                    raise VisualizationError(
                        "POV-Ray output is not a valid PNG image."
                    )
    except subprocess.TimeoutExpired as error:
        image_path.unlink(missing_ok=True)
        raise VisualizationError("Molecule image generation timed out.") from error
    except (OSError, subprocess.SubprocessError) as error:
        image_path.unlink(missing_ok=True)
        raise VisualizationError(
            "Open Babel or POV-Ray could not generate the image."
        ) from error
    except VisualizationError:
        image_path.unlink(missing_ok=True)
        raise

    return image_name


def create_app() -> Flask:
    app = Flask(__name__)
    app.config["OPENBABEL_EXECUTABLE"] = os.environ.get(
        "OPENBABEL_EXECUTABLE", "obabel"
    )
    app.config["POVRAY_EXECUTABLE"] = os.environ.get("POVRAY_EXECUTABLE", "povray")

    @app.get("/")
    def index() -> str:
        return render_template("index.html")

    @app.post("/api/compound")
    def compound_lookup():
        payload = request.get_json(silent=True)
        submitted_smiles = payload.get("smiles") if isinstance(payload, dict) else None
        if not isinstance(submitted_smiles, str):
            return jsonify(error="Enter a SMILES structure to search."), 400
        smiles = submitted_smiles.strip()
        if not smiles:
            return jsonify(error="Enter a SMILES structure to search."), 400
        if len(smiles) > MAX_SMILES_LENGTH:
            return jsonify(error="SMILES must be 500 characters or fewer."), 400

        try:
            compound = find_compound(smiles)
        except InvalidSMILESError:
            return (
                jsonify(
                    error=(
                        "ChEMBL could not parse this SMILES. "
                        "Check the structure and try again."
                    )
                ),
                400,
            )
        except ChEMBLServiceError:
            LOGGER.exception("ChEMBL lookup failed")
            return (
                jsonify(error="ChEMBL could not be reached. Please try again later."),
                502,
            )

        if compound is None:
            return jsonify(error="No matching compound was found in ChEMBL."), 404

        try:
            image_name = create_molecule_image(compound["canonical_smiles"], app)
        except VisualizationError:
            LOGGER.exception("Molecule image generation failed")
            return (
                jsonify(
                    error=(
                        "The compound was found, but its 3D image "
                        "could not be generated."
                    )
                ),
                500,
            )

        return jsonify(
            compound=compound,
            image_url=url_for("static", filename=f"generated/{image_name}"),
            submitted_smiles=smiles,
        )

    return app


def main(args: List[str]) -> None:
    parser = argparse.ArgumentParser(
        description="Search ChEMBL and render a molecule from its SMILES structure."
    )
    parser.add_argument(
        "--host",
        default="127.0.0.1",
        help="Interface to bind (default: 127.0.0.1)",
    )
    parser.add_argument(
        "--port",
        type=int,
        default=5000,
        help="Port to listen on (default: 5000)",
    )
    options = parser.parse_args(args)
    create_app().run(host=options.host, port=options.port, debug=False)


if __name__ == "__main__":
    main(sys.argv[1:])
