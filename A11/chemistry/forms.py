from django import forms


class SmilesForm(forms.Form):
    smiles = forms.CharField(
        label="SMILES structure",
        max_length=500,
        strip=True,
        widget=forms.TextInput(
            attrs={
                "autocomplete": "off",
                "placeholder": "For example: CC(=O)O",
            }
        ),
    )
