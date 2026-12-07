import base64
import os
import shutil
from typing import Iterator
from urllib.parse import urljoin

import pytest
from playwright.sync_api import Browser, Page, expect, sync_playwright


BASE_URL = os.environ.get("A10_BASE_URL", "http://127.0.0.1:5000").rstrip("/")
ACETIC_ACID_SMILES = "CC(=O)O"
TINY_PNG = base64.b64decode(
    "iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mP8/x8AAwMCAO+/l2cAAAAASUVORK5CYII="
)


@pytest.fixture(scope="session")
def browser() -> Iterator[Browser]:
    with sync_playwright() as playwright:
        browser_instance = playwright.chromium.launch(headless=True)
        yield browser_instance
        browser_instance.close()


@pytest.fixture
def page(browser: Browser) -> Iterator[Page]:
    context = browser.new_context()
    current_page = context.new_page()
    yield current_page
    context.close()


def test_home_page_has_smiles_form_and_stays_on_one_page(page: Page) -> None:
    page.goto(BASE_URL)

    expect(page).to_have_title("ChEMBL 3D molecule lookup")
    expect(page.get_by_role("heading", name="Explore a molecule")).to_be_visible()
    expect(page.get_by_label("SMILES structure")).to_be_visible()
    expect(page.get_by_role("button", name="Search")).to_be_visible()
    expect(page).to_have_url(f"{BASE_URL}/")


def test_codegen_search_interaction_updates_page_from_json(page: Page) -> None:
    """Keep the codegen-recorded goto, fill, and click flow under assertions."""
    compound = {
        "name": "ACETIC ACID",
        "chembl_id": "CHEMBL539",
        "canonical_smiles": ACETIC_ACID_SMILES,
        "formula": "C2H4O2",
        "molecular_weight": "60.05",
        "molecule_type": "Small molecule",
        "max_phase": "4",
        "first_approval": 1982,
    }
    request_payloads = []
    image_responses = []

    def fulfill_lookup(route) -> None:
        request_payloads.append(route.request.post_data_json)
        route.fulfill(
            status=200,
            json={
                "compound": compound,
                "submitted_smiles": ACETIC_ACID_SMILES,
                "image_url": "/static/generated/codegen.png",
            },
        )

    def remember_image_response(response) -> None:
        if response.url.endswith("/static/generated/codegen.png"):
            image_responses.append(response)

    page.route("**/api/compound", fulfill_lookup)
    page.on("response", remember_image_response)
    page.route(
        "**/static/generated/codegen.png",
        lambda route: route.fulfill(
            status=200,
            content_type="image/png",
            body=TINY_PNG,
        ),
    )
    page.goto(BASE_URL)

    smiles_input = page.get_by_role("textbox", name="SMILES structure")
    smiles_input.fill(ACETIC_ACID_SMILES)
    with page.expect_response(
        lambda response: response.url.endswith("/api/compound")
        and response.request.method == "POST"
    ) as api_response:
        page.get_by_role("button", name="Search").click()

    response = api_response.value
    assert response.status == 200
    assert request_payloads == [{"smiles": ACETIC_ACID_SMILES}]
    payload = response.json()
    assert payload["compound"]["chembl_id"] == "CHEMBL539"
    assert payload["compound"]["formula"] == "C2H4O2"

    expect(page).to_have_url(f"{BASE_URL}/")
    expect(page.get_by_role("heading", name="ACETIC ACID")).to_be_visible()
    expect(page.get_by_text("CHEMBL539")).to_be_visible()
    expect(page.get_by_text("C2H4O2")).to_be_visible()
    expect(page.get_by_text("60.05 g/mol")).to_be_visible()
    image = page.get_by_role("img", name="POV-Ray 3D model of ACETIC ACID")
    expect(image).to_be_visible()
    page.wait_for_function(
        """() => {
          const image = document.querySelector(".molecule-image");
          return image !== null && image.complete && image.naturalWidth > 0;
        }"""
    )
    assert len(image_responses) == 1
    image_response = image_responses[0]
    assert image_response.status == 200
    assert image_response.body().startswith(b"\x89PNG\r\n\x1a\n")


@pytest.mark.live
@pytest.mark.skipif(
    os.name == "nt" or not shutil.which("obabel") or not shutil.which("povray"),
    reason="The real ChEMBL/Open Babel/POV-Ray workflow is supported in WSL/Linux.",
)
def test_live_acetic_acid_search_returns_chembl_record_and_rendered_png(
    page: Page,
) -> None:
    page.set_default_timeout(120_000)
    page.goto(BASE_URL)
    page.get_by_role("textbox", name="SMILES structure").fill(ACETIC_ACID_SMILES)

    with page.expect_response(
        lambda response: response.url.endswith("/api/compound")
        and response.request.method == "POST",
        timeout=120_000,
    ) as api_response:
        page.get_by_role("button", name="Search").click()

    response = api_response.value
    assert response.status == 200, response.text()
    payload = response.json()
    assert payload["submitted_smiles"] == ACETIC_ACID_SMILES
    assert payload["compound"]["name"] == "ACETIC ACID"
    assert payload["compound"]["chembl_id"] == "CHEMBL539"
    assert payload["compound"]["canonical_smiles"] == ACETIC_ACID_SMILES
    assert payload["compound"]["formula"] == "C2H4O2"

    expect(page).to_have_url(f"{BASE_URL}/")
    expect(page.get_by_role("heading", name="ACETIC ACID")).to_be_visible()
    expect(page.get_by_text("CHEMBL539")).to_be_visible()
    expect(page.get_by_text("C2H4O2")).to_be_visible()
    image = page.get_by_role("img", name="POV-Ray 3D model of ACETIC ACID")
    expect(image).to_be_visible()
    page.wait_for_function(
        """() => {
          const image = document.querySelector(".molecule-image");
          return image !== null && image.complete && image.naturalWidth > 0;
        }""",
        timeout=120_000,
    )

    image_response = page.request.get(urljoin(BASE_URL + "/", payload["image_url"]))
    assert image_response.status == 200
    image_bytes = image_response.body()
    assert image_bytes.startswith(b"\x89PNG\r\n\x1a\n")
    assert len(image_bytes) > 100
    image_response.dispose()


def test_empty_smiles_is_rejected_by_the_browser_form(page: Page) -> None:
    page.goto(BASE_URL)
    api_requests = []
    page.on(
        "request",
        lambda request: api_requests.append(request.url)
        if request.url.endswith("/api/compound")
        else None,
    )

    smiles_input = page.get_by_label("SMILES structure")
    expect(smiles_input).to_have_attribute("required", "")
    assert smiles_input.evaluate("(input) => !input.checkValidity()")
    page.get_by_role("button", name="Search").click()
    assert not api_requests
    expect(page.get_by_role("heading", name="Explore a molecule")).to_be_visible()
    expect(page).to_have_url(f"{BASE_URL}/")
