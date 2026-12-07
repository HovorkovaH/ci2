import sys
import tempfile
import unittest
from pathlib import Path
from subprocess import CompletedProcess
from typing import List
from unittest.mock import patch

from app import (
    ChEMBLServiceError,
    InvalidSMILESError,
    VisualizationError,
    create_molecule_image,
    create_app,
)


COMPOUND = {
    "name": "ACETIC ACID",
    "chembl_id": "CHEMBL539",
    "canonical_smiles": "CC(=O)O",
    "formula": "C2H4O2",
    "molecular_weight": "60.05",
    "molecule_type": "Small molecule",
    "max_phase": "4",
    "first_approval": 1982,
}


class CompoundLookupApiTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.app = create_app()
        self.app.config["TESTING"] = True
        self.app.static_folder = self.temp_dir.name
        self.client = self.app.test_client()

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_home_page_is_the_single_ui_page(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'id="search-form"', response.data)
        self.assertIn(b"app.js", response.data)
        self.assertEqual(self.client.get("/search").status_code, 404)

    @patch("app.find_compound", return_value=COMPOUND)
    @patch("app.subprocess.run")
    def test_json_lookup_generates_and_serves_a_unique_image(
        self, run_process, find_compound
    ):
        png_data = b"\x89PNG\r\n\x1a\nmock"

        def fake_run(command, **kwargs):
            if "--gen3D" in command:
                input_path = Path(command[1])
                self.assertEqual(
                    input_path.read_text(encoding="utf-8").strip(), "CC(=O)O"
                )
                Path(command[command.index("-O") + 1]).write_text(
                    "# POV-Ray scene", encoding="utf-8"
                )
            else:
                output_option = next(arg for arg in command if arg.startswith("+O"))
                Path(output_option[2:]).write_bytes(png_data)
            return CompletedProcess(command, 0, stdout="", stderr="")

        run_process.side_effect = fake_run
        response = self.client.post("/api/compound", json={"smiles": "CC(=O)O"})

        self.assertEqual(response.status_code, 200)
        data = response.get_json()
        self.assertEqual(data["compound"], COMPOUND)
        self.assertEqual(data["submitted_smiles"], "CC(=O)O")
        self.assertEqual(data["image_url"].count(".png"), 1)
        image_response = self.client.get(data["image_url"])
        self.assertEqual(image_response.status_code, 200)
        self.assertEqual(image_response.data, png_data)
        image_response.close()
        self.assertEqual(run_process.call_count, 2)
        self.assertIn("--gen3D", run_process.call_args_list[0].args[0])
        find_compound.assert_called_once_with("CC(=O)O")

    @patch("app.subprocess.run")
    def test_invalid_renderer_output_is_rejected(self, run_process):
        def fake_run(command, **kwargs):
            if "--gen3D" in command:
                Path(command[command.index("-O") + 1]).write_text(
                    "# POV-Ray scene", encoding="utf-8"
                )
            else:
                output_option = next(arg for arg in command if arg.startswith("+O"))
                Path(output_option[2:]).write_bytes(b"not a PNG")
            return CompletedProcess(command, 0, stdout="", stderr="")

        run_process.side_effect = fake_run
        with self.assertRaises(VisualizationError):
            create_molecule_image("CC(=O)O", self.app)

        generated_dir = Path(self.app.static_folder) / "generated"
        self.assertEqual(list(generated_dir.iterdir()), [])

    @patch("app.find_compound")
    def test_missing_smiles_is_rejected(self, find_compound):
        response = self.client.post("/api/compound", json={"smiles": " "})

        self.assertEqual(response.status_code, 400)
        self.assertIn("Enter a SMILES", response.get_json()["error"])
        find_compound.assert_not_called()

    @patch("app.find_compound")
    def test_non_string_smiles_is_rejected(self, find_compound):
        response = self.client.post("/api/compound", json={"smiles": ["CC(=O)O"]})

        self.assertEqual(response.status_code, 400)
        self.assertIn("Enter a SMILES", response.get_json()["error"])
        find_compound.assert_not_called()

    @patch("app.find_compound")
    def test_oversized_smiles_is_rejected(self, find_compound):
        response = self.client.post("/api/compound", json={"smiles": "C" * 501})

        self.assertEqual(response.status_code, 400)
        self.assertIn("500 characters or fewer", response.get_json()["error"])
        find_compound.assert_not_called()

    @patch("app.find_compound", side_effect=InvalidSMILESError)
    def test_invalid_smiles_returns_json_error(self, find_compound):
        response = self.client.post("/api/compound", json={"smiles": "invalid"})

        self.assertEqual(response.status_code, 400)
        self.assertIn("could not parse", response.get_json()["error"])
        find_compound.assert_called_once_with("invalid")

    @patch("app.find_compound", return_value=None)
    def test_missing_compound_returns_not_found(self, find_compound):
        response = self.client.post("/api/compound", json={"smiles": "C"})

        self.assertEqual(response.status_code, 404)
        self.assertIn("No matching compound", response.get_json()["error"])
        find_compound.assert_called_once_with("C")

    @patch("app.find_compound", side_effect=ChEMBLServiceError)
    def test_chembl_failure_returns_json_error(self, find_compound):
        with self.assertLogs("app", level="ERROR"):
            response = self.client.post(
                "/api/compound", json={"smiles": "CC(=O)O"}
            )

        self.assertEqual(response.status_code, 502)
        self.assertIn("ChEMBL could not be reached", response.get_json()["error"])
        find_compound.assert_called_once_with("CC(=O)O")

    @patch("app.find_compound", return_value=COMPOUND)
    @patch("app.create_molecule_image", side_effect=VisualizationError)
    def test_render_failure_returns_json_error(self, create_image, find_compound):
        with self.assertLogs("app", level="ERROR"):
            response = self.client.post(
                "/api/compound", json={"smiles": "CC(=O)O"}
            )

        self.assertEqual(response.status_code, 500)
        self.assertIn(
            "3D image could not be generated", response.get_json()["error"]
        )
        create_image.assert_called_once_with("CC(=O)O", self.app)
        find_compound.assert_called_once_with("CC(=O)O")


def main(args: List[str]) -> None:
    unittest.main(argv=[sys.argv[0], *args])


if __name__ == "__main__":
    main(sys.argv[1:])
