import argparse
import logging
import sys
from typing import Any, Dict, List, Optional, Union

from flask import Flask, render_template, request
from requests.exceptions import RequestException


LOGGER = logging.getLogger(__name__)


class ChEMBLServiceError(Exception):
    """Raised when the ChEMBL service cannot complete a molecule lookup."""


class InvalidSMILESError(Exception):
    """Raised when ChEMBL cannot parse the submitted SMILES structure."""


def find_compound(smiles: str) -> Optional[Dict[str, Any]]:
    try:
        from chembl_webresource_client.new_client import new_client
    except RequestException as error:
        raise ChEMBLServiceError from error

    from chembl_webresource_client.http_errors import (
        BaseHttpException,
        HttpBadRequest,
    )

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
        "canonical_smiles": structures.get("canonical_smiles") or "Not available",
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


def create_app() -> Flask:
    app = Flask(__name__)

    @app.route("/", methods=["GET", "POST"])
    def index() -> str:
        smiles = ""
        compound = None
        error = None

        if request.method == "POST":
            smiles = request.form.get("smiles", "").strip()
            if not smiles:
                error = "Enter a SMILES structure to search."
            elif len(smiles) > 500:
                error = "SMILES must be 500 characters or fewer."
            else:
                try:
                    compound = find_compound(smiles)
                except InvalidSMILESError:
                    error = (
                        "ChEMBL could not parse this SMILES. "
                        "Check the structure and try again."
                    )
                except ChEMBLServiceError:
                    LOGGER.exception("ChEMBL lookup failed")
                    error = "ChEMBL could not be reached. Please try again later."
                if compound is None and error is None:
                    error = "No matching compound was found in ChEMBL."

        return render_template(
            "index.html",
            smiles=smiles,
            compound=compound,
            error=error,
        )

    return app


def main(args: List[str]) -> None:
    parser = argparse.ArgumentParser(
        description="Search ChEMBL using a SMILES structure."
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
