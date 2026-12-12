// The page of the Benefits catalogue module (module 2), on top of /api/catalogue/:
// create, read, update and delete benefits, and their tax-free / taxable split.
// The API sends money as decimal strings ("220.00"); they are only converted to
// a number here to show them, never to calculate.
const $ = id => document.getElementById(id);
const euro = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'EUR' });
const money = value => (value === null ? 'No limit' : euro.format(Number(value)));

// The same codes and names as BENEFIT_NAMES in src/flexpay/rules.py.
const BENEFITS = {
  meal: 'Meal card',
  transport: 'Public transport',
  health: 'Health insurance',
  childcare: 'Childcare',
  training: 'Job-related training',
};

let editingId = null; // null: the form adds a benefit; a number: it edits that one

async function api(url, method = 'GET', body) {
  const response = await fetch('/api/catalogue' + url, {
    method,
    cache: 'no-store',
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 204) return null;
  const data = await response.json().catch(() => null);
  if (!response.ok) {
    const detail = data?.detail;
    if (Array.isArray(detail)) throw new Error(detail.map(d => d.msg).join(' '));
    throw new Error(detail || `The server answered ${response.status}. Try again.`);
  }
  return data;
}

const taxSplit = (benefit, amount) =>
  api('/tax-split?' + new URLSearchParams({ benefit, amount }));

function status(message, error = false) {
  $('status').textContent = message;
  $('status').hidden = !message;
  $('status').classList.toggle('error', error);
}

function cell(row, value, className) {
  const td = row.insertCell();
  td.textContent = value;
  if (className) td.className = className;
  return td;
}

function button(label, onclick, className = '') {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = label;
  b.className = className;
  b.onclick = onclick;
  return b;
}

async function load() {
  const filter = $('filter').value;
  const benefits = await api('/' + (filter ? '?benefit=' + filter : ''));
  const splits = await Promise.all(benefits.map(b => taxSplit(b.benefit, b.monthly_price)));

  $('rows').replaceChildren();
  benefits.forEach((b, i) => {
    const split = splits[i];
    const row = $('rows').insertRow();
    cell(row, b.id);
    cell(row, BENEFITS[b.benefit]);
    cell(row, b.provider);
    cell(row, money(b.monthly_price), 'num');
    cell(row, money(split.monthly_limit), 'num');
    cell(row, money(split.tax_free), 'num good');
    cell(row, money(split.taxable), Number(split.taxable) > 0 ? 'num bad' : 'num');
    const actions = cell(row, '', 'actions');
    actions.append(button('Edit', () => startEdit(b)),
                   button('Delete', () => remove(b), 'danger'));
  });
  $('table').hidden = benefits.length === 0;
  $('empty').hidden = benefits.length > 0;
}

function resetForm() {
  editingId = null;
  $('form').reset();
  $('formTitle').textContent = 'Add a benefit';
  $('save').textContent = 'Add benefit';
  $('cancel').hidden = true;
}

function startEdit(b) {
  editingId = b.id;
  $('benefit').value = b.benefit;
  $('provider').value = b.provider;
  $('price').value = b.monthly_price;
  $('formTitle').textContent = `Edit benefit ${b.id}`;
  $('save').textContent = 'Save changes';
  $('cancel').hidden = false;
  $('form').scrollIntoView({ behavior: 'smooth' });
}

async function remove(b) {
  if (!confirm(`Delete ${BENEFITS[b.benefit]} from ${b.provider}?`)) return;
  try {
    await api('/' + b.id, 'DELETE');
    if (editingId === b.id) resetForm();
    await load();
    status('Benefit deleted.');
  } catch (error) {
    status(error.message, true);
  }
}

$('form').onsubmit = async event => {
  event.preventDefault();
  const body = {
    benefit: $('benefit').value,
    provider: $('provider').value.trim(),
    monthly_price: $('price').value, // sent as text, as the API expects
  };
  $('save').disabled = true;
  try {
    if (editingId === null) await api('/', 'POST', body);
    else await api('/' + editingId, 'PUT', body);
    status(editingId === null ? 'Benefit added.' : 'Benefit saved.');
    resetForm();
    await load();
  } catch (error) {
    status(error.message, true);
  } finally {
    $('save').disabled = false;
  }
};

$('splitForm').onsubmit = async event => {
  event.preventDefault();
  const result = $('splitResult');
  try {
    const split = await taxSplit($('splitBenefit').value, $('splitAmount').value);
    result.textContent = `${money(split.amount)} a month: ${money(split.tax_free)} tax free and `
      + `${money(split.taxable)} taxable (monthly limit: ${money(split.monthly_limit)}).`;
    result.className = '';
  } catch (error) {
    result.textContent = error.message;
    result.className = 'bad';
  }
  result.hidden = false;
};

$('cancel').onclick = resetForm;
$('filter').onchange = () => load().catch(error => status(error.message, true));

async function start() {
  const options = () => Object.entries(BENEFITS).map(([code, name]) => new Option(name, code));
  $('benefit').replaceChildren(...options());
  $('splitBenefit').replaceChildren(...options());
  $('filter').append(...options());
  try {
    await load();
    status('');
  } catch (error) {
    status(error.message, true);
  }
}

start();
