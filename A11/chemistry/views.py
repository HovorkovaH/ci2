import logging

from django.contrib import messages
from django.shortcuts import render
from django.templatetags.static import static

from .forms import SmilesForm
from .models import SmilesSubmission
from .services import (
    ChEMBLServiceError,
    InvalidSMILESError,
    VisualizationError,
    create_molecule_image,
    find_compound,
)


LOGGER = logging.getLogger(__name__)


def home(request):
    return render(request, "chemistry/home.html")


def chembl_search(request):
    form = SmilesForm(request.POST or None)
    compound = None

    if request.method == "POST" and form.is_valid():
        smiles = form.cleaned_data["smiles"]
        SmilesSubmission.objects.create(smiles=smiles)
        try:
            compound = find_compound(smiles)
            if compound is None:
                messages.warning(request, "No matching compound was found in ChEMBL.")
        except InvalidSMILESError:
            messages.error(
                request,
                "ChEMBL could not parse this SMILES. Check the structure and try again.",
            )
        except ChEMBLServiceError:
            LOGGER.exception("ChEMBL lookup failed")
            messages.error(
                request,
                "ChEMBL could not be reached. Please try again later.",
            )

    return render(
        request,
        "chemistry/chembl.html",
        {
            "form": form,
            "compound": compound,
        },
    )


def povray_view(request):
    form = SmilesForm(request.POST or None)
    image_url = None

    if request.method == "POST" and form.is_valid():
        smiles = form.cleaned_data["smiles"]
        SmilesSubmission.objects.create(smiles=smiles)
        try:
            image_name = create_molecule_image(smiles)
            image_url = static(f"generated/{image_name}")
        except VisualizationError:
            LOGGER.exception("Molecule image generation failed")
            messages.error(
                request,
                "The 3D image could not be generated. Check that Open Babel and "
                "POV-Ray are installed and configured.",
            )

    return render(
        request,
        "chemistry/povray.html",
        {
            "form": form,
            "image_url": image_url,
        },
    )
