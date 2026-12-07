"use strict";

const form = document.querySelector("#search-form");
const input = document.querySelector("#smiles");
const button = document.querySelector("#submit-button");
const statusMessage = document.querySelector("#status-message");
const result = document.querySelector("#result");

function appendDetail(list, label, value, className = "") {
  const row = document.createElement("div");
  const term = document.createElement("dt");
  const description = document.createElement("dd");
  term.textContent = label;
  description.textContent = value;
  if (className) {
    description.className = className;
  }
  row.append(term, description);
  list.append(row);
}

function displayCompound(data) {
  result.replaceChildren();

  const heading = document.createElement("div");
  heading.className = "result-heading";
  const title = document.createElement("div");
  const eyebrow = document.createElement("p");
  eyebrow.className = "eyebrow";
  eyebrow.textContent = "FIRST MATCH";
  const name = document.createElement("h2");
  name.textContent = data.compound.name;
  title.append(eyebrow, name);

  const chemblLink = document.createElement("a");
  chemblLink.className = "chembl-link";
  chemblLink.href = `https://www.ebi.ac.uk/chembl/compound_report_card/${encodeURIComponent(data.compound.chembl_id)}/`;
  chemblLink.target = "_blank";
  chemblLink.rel = "noopener noreferrer";
  chemblLink.textContent = `${data.compound.chembl_id} ↗`;
  heading.append(title, chemblLink);

  const details = document.createElement("dl");
  details.className = "details";
  appendDetail(details, "Submitted SMILES", data.submitted_smiles, "smiles");
  appendDetail(details, "Canonical SMILES", data.compound.canonical_smiles, "smiles");
  appendDetail(details, "Molecular formula", data.compound.formula);
  appendDetail(details, "Molecular weight", `${data.compound.molecular_weight} g/mol`);
  appendDetail(details, "Molecule type", data.compound.molecule_type);
  appendDetail(details, "Maximum development phase", data.compound.max_phase);
  appendDetail(details, "First approval", String(data.compound.first_approval));

  const image = document.createElement("img");
  image.className = "molecule-image";
  image.src = data.image_url;
  image.alt = `POV-Ray 3D model of ${data.compound.name}`;

  const source = document.createElement("p");
  source.className = "source";
  source.textContent = "Compound information from ChEMBL; 3D model generated with Open Babel and POV-Ray.";

  result.append(heading, details, image, source);
  result.hidden = false;
}

form.addEventListener("submit", async (event) => {
  event.preventDefault();
  statusMessage.hidden = true;
  result.hidden = true;
  button.disabled = true;
  button.textContent = "Searching…";

  try {
    const response = await fetch("/api/compound", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ smiles: input.value.trim() }),
    });
    const data = await response.json();
    if (!response.ok) {
      throw new Error(data.error || "The search could not be completed.");
    }
    displayCompound(data);
  } catch (error) {
    statusMessage.textContent = error.message || "The server could not be reached.";
    statusMessage.hidden = false;
  } finally {
    button.disabled = false;
    button.textContent = "Search";
  }
});
