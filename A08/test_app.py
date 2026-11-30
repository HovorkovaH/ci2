import unittest
from unittest.mock import patch

from app import InvalidSMILESError, create_app


class CompoundLookupPageTests(unittest.TestCase):
    def setUp(self):
        self.client = create_app().test_client()

    def test_home_page_displays_smiles_form(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)
        self.assertIn(b'name="smiles"', response.data)
        self.assertIn(b"Find a compound in ChEMBL", response.data)

    @patch(
        "app.find_compound",
        return_value={
            "name": "ACETIC ACID",
            "chembl_id": "CHEMBL539",
            "canonical_smiles": "CC(=O)O",
            "formula": "C2H4O2",
            "molecular_weight": "60.05",
            "molecule_type": "Small molecule",
            "max_phase": "4",
            "first_approval": 1982,
        },
    )
    def test_search_displays_compound_details(self, find_compound):
        response = self.client.post("/", data={"smiles": "CC(=O)O"})

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"ACETIC ACID", response.data)
        self.assertIn(b"CHEMBL539", response.data)
        self.assertIn(b"C2H4O2", response.data)
        self.assertIn(b"60.05 g/mol", response.data)
        find_compound.assert_called_once_with("CC(=O)O")

    @patch("app.find_compound", return_value=None)
    def test_unknown_structure_shows_no_match_message(self, find_compound):
        response = self.client.post("/", data={"smiles": "C"})

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"No matching compound was found", response.data)
        find_compound.assert_called_once_with("C")

    @patch("app.find_compound")
    def test_empty_smiles_is_rejected_without_lookup(self, find_compound):
        response = self.client.post("/", data={"smiles": "  "})

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"Enter a SMILES structure", response.data)
        find_compound.assert_not_called()

    @patch("app.find_compound")
    def test_oversized_smiles_is_rejected_without_lookup(self, find_compound):
        response = self.client.post("/", data={"smiles": "C" * 501})

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"500 characters or fewer", response.data)
        find_compound.assert_not_called()

    @patch("app.find_compound", side_effect=InvalidSMILESError)
    def test_invalid_smiles_shows_parse_message(self, find_compound):
        response = self.client.post("/", data={"smiles": "not-a-smiles"})

        self.assertEqual(response.status_code, 200)
        self.assertIn(b"ChEMBL could not parse this SMILES", response.data)
        find_compound.assert_called_once_with("not-a-smiles")


if __name__ == "__main__":
    unittest.main()
