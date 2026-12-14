import sys
import tempfile
from pathlib import Path
from subprocess import CompletedProcess
from types import ModuleType, SimpleNamespace
from unittest.mock import patch

from django.test import TestCase, override_settings
from django.urls import reverse

from .models import SmilesSubmission
from .services import (
    ChEMBLServiceError,
    VisualizationError,
    create_molecule_image,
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


class ChemistryPageTests(TestCase):
    def test_home_page_has_navigation_and_two_functions(self):
        response = self.client.get(reverse("chemistry:home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Explore chemical structures")
        self.assertContains(response, reverse("chemistry:chembl"))
        self.assertContains(response, reverse("chemistry:povray"))
        self.assertEqual(self.client.get("/admin/").status_code, 404)
        self.assertTemplateUsed(response, "chemistry/base.html")
        self.assertTemplateUsed(response, "chemistry/home.html")

    @patch("chemistry.views.find_compound", return_value=COMPOUND)
    def test_chembl_page_records_smiles_and_renders_first_match(self, find_compound):
        response = self.client.post(
            reverse("chemistry:chembl"),
            {"smiles": " CC(=O)O "},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ACETIC ACID")
        self.assertContains(response, "CHEMBL539")
        self.assertContains(response, "C2H4O2")
        find_compound.assert_called_once_with("CC(=O)O")

        submission = SmilesSubmission.objects.get()
        self.assertEqual(submission.smiles, "CC(=O)O")
        self.assertIsNotNone(submission.received_at)
        self.assertIsNotNone(submission.received_at.tzinfo)

    @patch("chemistry.views.find_compound", return_value=None)
    def test_no_chembl_match_still_records_smiles(self, find_compound):
        response = self.client.post(
            reverse("chemistry:chembl"),
            {"smiles": "C"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "No matching compound was found in ChEMBL")
        self.assertEqual(SmilesSubmission.objects.get().smiles, "C")
        find_compound.assert_called_once_with("C")

    @patch("chemistry.views.find_compound", return_value=COMPOUND)
    def test_each_chembl_submission_creates_its_own_history_record(self, find_compound):
        for _ in range(2):
            response = self.client.post(
                reverse("chemistry:chembl"),
                {"smiles": "CC(=O)O"},
            )
            self.assertEqual(response.status_code, 200)

        self.assertEqual(SmilesSubmission.objects.count(), 2)
        self.assertEqual(
            list(SmilesSubmission.objects.values_list("smiles", flat=True)),
            ["CC(=O)O", "CC(=O)O"],
        )
        self.assertEqual(find_compound.call_count, 2)

    @patch("chemistry.views.find_compound", side_effect=ChEMBLServiceError)
    def test_chembl_failure_still_records_received_smiles(self, find_compound):
        with self.assertLogs("chemistry.views", level="ERROR"):
            response = self.client.post(
                reverse("chemistry:chembl"),
                {"smiles": "CC(=O)O"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "ChEMBL could not be reached")
        self.assertEqual(
            list(SmilesSubmission.objects.values_list("smiles", flat=True)),
            ["CC(=O)O"],
        )
        find_compound.assert_called_once_with("CC(=O)O")

    @patch("chemistry.views.find_compound")
    def test_invalid_or_empty_form_does_not_create_history(self, find_compound):
        response = self.client.post(
            reverse("chemistry:chembl"),
            {"smiles": " "},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "This field is required")
        self.assertEqual(SmilesSubmission.objects.count(), 0)
        find_compound.assert_not_called()

    @patch(
        "chemistry.views.create_molecule_image",
        return_value="acetic-acid.png",
    )
    def test_povray_page_embeds_generated_static_image(self, create_image):
        response = self.client.post(
            reverse("chemistry:povray"),
            {"smiles": "CC(=O)O"},
        )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Rendered molecule")
        self.assertContains(response, "/static/generated/acetic-acid.png")
        self.assertEqual(SmilesSubmission.objects.get().smiles, "CC(=O)O")
        create_image.assert_called_once_with("CC(=O)O")

    @patch("chemistry.views.create_molecule_image", side_effect=VisualizationError)
    def test_povray_failure_shows_message(self, create_image):
        with self.assertLogs("chemistry.views", level="ERROR"):
            response = self.client.post(
                reverse("chemistry:povray"),
                {"smiles": "CC(=O)O"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "The 3D image could not be generated")
        create_image.assert_called_once_with("CC(=O)O")


class MoleculeImageServiceTests(TestCase):
    def test_chembl_service_extracts_first_record_properties(self):
        expected_filter = {
            "molecule_structures__canonical_smiles__connectivity": "CC(=O)O"
        }
        record = {
            "pref_name": "ACETIC ACID",
            "molecule_chembl_id": "CHEMBL539",
            "molecule_structures": {"canonical_smiles": "CC(=O)O"},
            "molecule_properties": {"full_molformula": "C2H4O2", "full_mwt": "60.05"},
            "molecule_type": "Small molecule",
            "max_phase": "4.0",
            "first_approval": 1982,
        }

        class FakeQuerySet:
            def __getitem__(self, item):
                self.requested_slice = item
                return [record]

        class FakeMolecule:
            def filter(self, **filters):
                self.filters = filters
                return query_set

        query_set = FakeQuerySet()
        molecule = FakeMolecule()
        client_module = ModuleType("chembl_webresource_client.new_client")
        client_module.new_client = SimpleNamespace(molecule=molecule)
        errors_module = ModuleType("chembl_webresource_client.http_errors")
        errors_module.BaseHttpException = type("BaseHttpException", (Exception,), {})
        errors_module.HttpBadRequest = type(
            "HttpBadRequest", (errors_module.BaseHttpException,), {}
        )

        with patch.dict(
            sys.modules,
            {
                "chembl_webresource_client.new_client": client_module,
                "chembl_webresource_client.http_errors": errors_module,
            },
        ):
            from .services import find_compound

            compound = find_compound("CC(=O)O")

        self.assertEqual(compound["name"], "ACETIC ACID")
        self.assertEqual(compound["chembl_id"], "CHEMBL539")
        self.assertEqual(compound["formula"], "C2H4O2")
        self.assertEqual(compound["molecular_weight"], "60.05")
        self.assertEqual(compound["max_phase"], "4")
        self.assertEqual(query_set.requested_slice, slice(None, 1))
        self.assertEqual(molecule.filters, expected_filter)

    def test_pipeline_runs_openbabel_then_povray_and_saves_png(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            include_file = root / "babel_povray3.inc"
            include_file.write_text("// include", encoding="utf-8")
            output_dir = root / "static" / "generated"

            with override_settings(
                BASE_DIR=root,
                BABEL_POVRAY_INCLUDE=include_file,
                GENERATED_IMAGES_DIR=output_dir,
                OPENBABEL_EXECUTABLE="obabel-test",
                POVRAY_EXECUTABLE="povray-test",
            ):
                from django.conf import settings

                with patch("chemistry.services.subprocess.run") as run:
                    def complete_process(command, **kwargs):
                        if command[0] == settings.OPENBABEL_EXECUTABLE:
                            self.assertEqual(
                                Path(command[1]).read_text(encoding="utf-8"),
                                "CC(=O)O\n",
                            )
                            self.assertTrue(
                                (kwargs["cwd"] / "babel_povray3.inc").is_file()
                            )
                            Path(command[command.index("-O") + 1]).write_text(
                                "# generated POV scene",
                                encoding="utf-8",
                            )
                        else:
                            output_option = next(
                                argument
                                for argument in command
                                if argument.startswith("+O")
                            )
                            Path(output_option[2:]).write_bytes(
                                b"\x89PNG\r\n\x1a\nrendered image"
                            )
                        return CompletedProcess(command, 0, stdout="", stderr="")

                    run.side_effect = complete_process
                    image_name = create_molecule_image("CC(=O)O")

            image_path = output_dir / image_name
            self.assertTrue(image_path.is_file())
            self.assertTrue(image_path.read_bytes().startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertEqual(run.call_count, 2)
            self.assertIn("--gen3D", run.call_args_list[0].args[0])

    def test_invalid_renderer_output_is_removed(self):
        with tempfile.TemporaryDirectory() as temp_dir:
            root = Path(temp_dir)
            include_file = root / "babel_povray3.inc"
            include_file.write_text("// include", encoding="utf-8")
            output_dir = root / "static" / "generated"

            with override_settings(
                BASE_DIR=root,
                BABEL_POVRAY_INCLUDE=include_file,
                GENERATED_IMAGES_DIR=output_dir,
                OPENBABEL_EXECUTABLE="obabel-test",
                POVRAY_EXECUTABLE="povray-test",
            ):
                with patch("chemistry.services.subprocess.run") as run:
                    def complete_process(command, **kwargs):
                        if command[0] == "obabel-test":
                            Path(command[command.index("-O") + 1]).write_text(
                                "# scene",
                                encoding="utf-8",
                            )
                        else:
                            output_option = next(
                                argument
                                for argument in command
                                if argument.startswith("+O")
                            )
                            Path(output_option[2:]).write_bytes(b"not a PNG")
                        return CompletedProcess(command, 0, stdout="", stderr="")

                    run.side_effect = complete_process
                    with self.assertRaises(VisualizationError):
                        create_molecule_image("CC(=O)O")

            self.assertEqual(list(output_dir.iterdir()), [])
