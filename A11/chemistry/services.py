import os
import subprocess
import tempfile
import uuid
from pathlib import Path
from shutil import copy2
from typing import Any, Dict, Optional, Union

from django.conf import settings
from requests.exceptions import RequestException


TOOLS_TIMEOUT_SECONDS = 90
RENDER_SIZE = (900, 700)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"


class ChEMBLServiceError(Exception):
    """Raised when the ChEMBL service cannot complete a molecule lookup."""


class InvalidSMILESError(Exception):
    """Raised when ChEMBL cannot parse the submitted SMILES structure."""


class VisualizationError(Exception):
    """Raised when Open Babel or POV-Ray cannot create a molecule image."""


def _format_phase(value: Optional[Union[str, float]]) -> str:
    if value is None:
        return "Not available"
    try:
        return f"{float(value):g}"
    except (TypeError, ValueError):
        return str(value)


def find_compound(smiles: str) -> Optional[Dict[str, Any]]:
    from chembl_webresource_client.http_errors import (
        BaseHttpException,
        HttpBadRequest,
    )
    from chembl_webresource_client.new_client import new_client

    try:
        records = list(
            new_client.molecule.filter(
                molecule_structures__canonical_smiles__connectivity=smiles
            )[:1]
        )
    except HttpBadRequest as error:
        raise InvalidSMILESError from error
    except (RequestException, BaseHttpException) as error:
        raise ChEMBLServiceError from error

    if not records:
        return None

    record = records[0]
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


def create_molecule_image(smiles: str) -> str:
    generated_dir = Path(settings.GENERATED_IMAGES_DIR)
    include_file = Path(settings.BABEL_POVRAY_INCLUDE)
    if not include_file.is_file():
        raise VisualizationError("The Open Babel POV-Ray include file is missing.")

    image_name = f"{uuid.uuid4().hex}.png"
    image_path = generated_dir / image_name
    generated_dir.mkdir(parents=True, exist_ok=True)

    try:
        with tempfile.TemporaryDirectory(prefix="chemistry-molecule-") as work_dir:
            work_path = Path(work_dir)
            input_path = work_path / "molecule.smi"
            scene_path = work_path / "molecule.pov"
            input_path.write_text(f"{smiles}\n", encoding="utf-8")
            copy2(include_file, work_path / include_file.name)

            subprocess.run(
                [
                    settings.OPENBABEL_EXECUTABLE,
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
                    settings.POVRAY_EXECUTABLE,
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
                    settings.POVRAY_EXECUTABLE,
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
                if rendered_image.read(len(PNG_SIGNATURE)) != PNG_SIGNATURE:
                    raise VisualizationError("POV-Ray output is not a valid PNG image.")
    except subprocess.TimeoutExpired as error:
        image_path.unlink(missing_ok=True)
        raise VisualizationError("Molecule image generation timed out.") from error
    except (OSError, subprocess.SubprocessError) as error:
        image_path.unlink(missing_ok=True)
        raise VisualizationError(
            "Open Babel or POV-Ray could not generate the molecule image."
        ) from error
    except VisualizationError:
        image_path.unlink(missing_ok=True)
        raise

    return image_name
