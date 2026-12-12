// The Benefit spending page (module 4), on top of /api/spending/ and /api/employees/.
// The API sends money as decimal strings ("11.00"): they are only formatted here,
// never used to calculate. The tax split comes from the API.
const $ = id => document.getElementById(id);
const euro = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'EUR' });
const money = value => euro.format(Number(value));

const BENEFITS = {
  meal: 'Meal card',
  transport: 'Public transport',
  health: 'Health insurance',
  childcare: 'Childcare',
  training: 'Job-related training',
};

let editingId = null; // null: the form records a purchase; a number: it edits that one

async function api(url, method = 'GET', body) {
  const response = await fetch('/api/' + url, {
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

function button(label, className, onclick) {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = label;
  b.className = className;
  b.onclick = onclick;
  return b;
}

function showMonths(split) {
  $('spent').textContent = money(split.spent);
  $('taxFree').textContent = money(split.tax_free);
  $('taxable').textContent = money(split.taxable);

  $('monthRows').replaceChildren();
  for (const month of split.months) {
    const row = $('monthRows').insertRow();
    const label = new Date(month.month + '-01T00:00').toLocaleDateString('en-GB', { month: 'long', year: 'numeric' });
    cell(row, label);
    const detail = cell(row, '', 'detail');
    detail.textContent = month.benefits
      .map(b => `${BENEFITS[b.benefit]} ${money(b.spent)}` +
        (Number(b.taxable) > 0 ? ` (${money(b.taxable)} over the limit)` : ''))
      .join(' · ');
    cell(row, money(month.spent), 'num');
    cell(row, money(month.tax_free), 'num');
    cell(row, money(month.taxable), Number(month.taxable) > 0 ? 'num over' : 'num');
  }
  $('months').hidden = split.months.length === 0;
  $('noMonths').hidden = split.months.length > 0;
}

function showPurchases(purchases) {
  $('purchaseRows').replaceChildren();
  for (const p of purchases) {
    const row = $('purchaseRows').insertRow();
    cell(row, p.date);
    cell(row, BENEFITS[p.benefit]);
    cell(row, p.merchant);
    cell(row, money(p.amount), 'num');
    cell(row, '', 'actions').append(
      button('Edit', '', () => startEdit(p)),
      button('Delete', 'danger', () => remove(p)),
    );
  }
  $('purchases').hidden = purchases.length === 0;
}

async function load() {
  const employee = $('employee').value;
  const year = $('year').value;
  if (!employee || !year) return;
  try {
    const [split, purchases] = await Promise.all([
      api(`spending/employees/${employee}/split?year=${year}`),
      api(`spending/?employee_id=${employee}&year=${year}`),
    ]);
    showMonths(split);
    showPurchases(purchases);
    status('');
  } catch (error) {
    status(error.message, true);
  }
}

function resetForm() {
  editingId = null;
  $('form').reset();
  $('date').value = new Date().toISOString().slice(0, 10);
  $('formTitle').textContent = 'Record a purchase';
  $('save').textContent = 'Record purchase';
  $('cancel').hidden = true;
}

function startEdit(p) {
  editingId = p.id;
  $('benefit').value = p.benefit;
  $('date').value = p.date;
  $('merchant').value = p.merchant;
  $('amount').value = p.amount;
  $('formTitle').textContent = 'Edit purchase #' + p.id;
  $('save').textContent = 'Save changes';
  $('cancel').hidden = false;
  $('form').scrollIntoView({ behavior: 'smooth' });
}

async function remove(p) {
  if (!confirm(`Delete the purchase at ${p.merchant} on ${p.date}?`)) return;
  try {
    await api('spending/' + p.id, 'DELETE');
    if (editingId === p.id) resetForm();
    await load();
  } catch (error) {
    status(error.message, true);
  }
}

$('form').onsubmit = async event => {
  event.preventDefault();
  const body = {
    employee_id: Number($('employee').value),
    benefit: $('benefit').value,
    date: $('date').value,
    merchant: $('merchant').value.trim(),
    amount: $('amount').value, // sent as text, as the API expects
  };
  $('save').disabled = true;
  try {
    if (editingId === null) await api('spending/', 'POST', body);
    else await api('spending/' + editingId, 'PUT', body);
    // Show the year of the purchase, so it is in the tables after saving.
    $('year').value = body.date.slice(0, 4);
    resetForm();
    await load();
  } catch (error) {
    status(error.message, true);
  } finally {
    $('save').disabled = false;
  }
};

async function start() {
  $('benefit').replaceChildren(...Object.entries(BENEFITS).map(([code, name]) => new Option(name, code)));
  $('year').value = new Date().getFullYear();
  resetForm();
  try {
    const employees = await api('employees/');
    if (employees.length === 0) {
      status('');
      $('noEmployees').hidden = false;
      return;
    }
    $('employee').replaceChildren(
      ...employees.map(e => new Option(`${e.name} (${e.department})`, e.id)),
    );
    $('content').hidden = false;
    await load();
  } catch (error) {
    status(error.message, true);
  }
}

$('cancel').onclick = resetForm;
$('employee').onchange = () => { resetForm(); load(); };
$('year').onchange = load;
start();
