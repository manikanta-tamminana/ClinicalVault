const button = document.querySelector('#run-query');
const result = document.querySelector('#result');
const builderButton = document.querySelector('#run-builder-query');
const builderResult = document.querySelector('#builder-result');
const catalogStatus = document.querySelector('#catalog-status');
const diagnosisSelect = document.querySelector('#diagnosis-filter');
const drugSelect = document.querySelector('#drug-filter');
const labSelect = document.querySelector('#lab-filter');
const labCriteria = document.querySelector('#lab-criteria');
const unitSelect = document.querySelector('#lab-unit');
let catalog = null;

function fillOptions(select, entries, valueOf, labelOf, emptyLabel) {
  select.replaceChildren();
  const empty = document.createElement('option');
  empty.value = '';
  empty.textContent = emptyLabel;
  select.append(empty);
  for (const entry of entries) {
    const option = document.createElement('option');
    option.value = valueOf(entry);
    option.textContent = labelOf(entry);
    select.append(option);
  }
}

function showCount(target, payload) {
  target.replaceChildren();
  if (payload.status === 'SUPPRESSED') {
    target.textContent = payload.message;
    return;
  }
  const count = document.createElement('strong');
  count.textContent = new Intl.NumberFormat().format(payload.count);
  target.append(count, document.createTextNode(' distinct patients meet this definition.'));
}

async function loadCatalog() {
  try {
    const response = await fetch('/api/v1/catalog', {headers: {'Accept': 'application/json'}});
    if (!response.ok) throw new Error('The local code catalog is unavailable.');
    catalog = await response.json();
    fillOptions(
      diagnosisSelect,
      Object.entries(catalog.diagnoses),
      ([code]) => code,
      ([code, name]) => `${code} · ${name || 'Unlabeled diagnosis'}`,
      'Any diagnosis'
    );
    fillOptions(
      drugSelect,
      Object.entries(catalog.medications),
      ([code]) => code,
      ([code, name]) => `${code} · ${name || 'Unlabeled medication'}`,
      'Any medication'
    );
    fillOptions(
      labSelect,
      Object.entries(catalog.labs).filter(([, lab]) => lab.numeric_comparable),
      ([code]) => code,
      ([code, lab]) => `${code} · ${lab.description || 'Numeric lab'}`,
      'Any lab'
    );
    catalogStatus.textContent = 'Catalog contains source-profiled codes only. No patient records are returned.';
    builderButton.disabled = false;
  } catch (error) {
    catalogStatus.textContent = error.message;
    builderButton.disabled = true;
  }
}

labSelect.addEventListener('change', () => {
  const lab = catalog?.labs[labSelect.value];
  labCriteria.hidden = !lab;
  if (!lab) return;
  fillOptions(
    unitSelect,
    lab.units,
    unit => unit,
    unit => unit || 'unitless',
    'Choose unit'
  );
  unitSelect.value = lab.units[0] ?? '';
});

button.addEventListener('click', async () => {
  button.disabled = true;
  result.hidden = false;
  result.className = 'result';
  result.textContent = 'Calculating the aggregate from the local data store…';
  try {
    const response = await fetch('/api/v1/research/canonical', {headers: {'Accept': 'application/json'}});
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail?.message || 'The local API could not complete the request.');
    showCount(result, payload);
  } catch (error) {
    result.classList.add('error');
    result.textContent = `${error.message} Start the API locally and check that data has been ingested.`;
  } finally {
    button.disabled = false;
  }
});

document.querySelector('#cohort-form').addEventListener('submit', async event => {
  event.preventDefault();
  const body = {};
  if (diagnosisSelect.value) body.diagnosis_code = diagnosisSelect.value;
  if (drugSelect.value) body.drug_code = drugSelect.value;
  if (labSelect.value) {
    const threshold = Number(document.querySelector('#lab-threshold').value);
    if (!Number.isFinite(threshold)) {
      builderResult.hidden = false;
      builderResult.className = 'result error';
      builderResult.textContent = 'Enter a finite numeric lab threshold.';
      return;
    }
    body.lab_code = labSelect.value;
    body.lab_unit = unitSelect.value;
    body.lab_operator = document.querySelector('#lab-operator').value;
    body.lab_threshold = threshold;
  }
  if (!Object.keys(body).length) {
    builderResult.hidden = false;
    builderResult.className = 'result error';
    builderResult.textContent = 'Choose at least one diagnosis, medication, or lab criterion.';
    return;
  }
  builderButton.disabled = true;
  builderResult.hidden = false;
  builderResult.className = 'result';
  builderResult.textContent = 'Calculating the constrained aggregate…';
  try {
    const response = await fetch('/api/v1/cohorts/query', {
      method: 'POST',
      headers: {'Accept': 'application/json', 'Content-Type': 'application/json'},
      body: JSON.stringify(body)
    });
    const payload = await response.json();
    if (!response.ok) throw new Error(payload.detail?.message || 'The local API could not complete the request.');
    showCount(builderResult, payload);
  } catch (error) {
    builderResult.classList.add('error');
    builderResult.textContent = error.message;
  } finally {
    builderButton.disabled = false;
  }
});

loadCatalog();
