// The page of the Payroll module: payslips (create, read, update, delete) and
// their calculated result, gross salary -> taxable base -> income tax -> net pay.
import { api, button, cell, money, setStatus } from '/savings/api.js';

const $ = id => document.getElementById(id);
const payroll = (url, method, body) => api(url, method, body, '/api/payroll');

let employees = new Map();  // id -> employee, from /api/employees/
let editing = null;         // null: the form makes a payslip; a number: it edits that one
let selected = null;        // the payslip shown in the breakdown

const status = (message, error = false) => setStatus($('status'), message, error);
const employeeName = id => employees.get(id)?.name ?? `#${id}`;

// "2026-03" -> "March 2026"
const monthName = month => new Date(`${month}-01T00:00`).toLocaleDateString(
  'en-GB', { month: 'long', year: 'numeric' });

// "2026-03" for the current month, in local time.
const thisMonth = () => {
  const now = new Date();
  return `${now.getFullYear()}-${String(now.getMonth() + 1).padStart(2, '0')}`;
};

// ---------- the calculated result of one payslip ----------

function showBreakdown(p) {
  selected = p.id;
  $('breakdownTitle').textContent = `Payslip of ${employeeName(p.employee_id)}, ${monthName(p.month)}`;
  $('bGross').textContent = money(p.monthly_gross_salary);
  $('bBenefits').textContent = money(p.monthly_flexible_amount);
  $('bBase').textContent = money(p.monthly_taxable_base);
  $('bTax').textContent = money(p.monthly_income_tax);
  $('bNet').textContent = money(p.net_pay);
  const taxed = Number(p.monthly_flexible_amount) - Number(p.monthly_tax_free);
  $('bExplain').textContent = Number(p.monthly_flexible_amount) === 0
    ? 'No benefit plan: the whole salary is taxed and paid in cash.'
    : `Of the ${money(p.monthly_flexible_amount)} paid as benefits, ${money(p.monthly_tax_free)} `
      + 'is tax-free and comes off the taxable base'
      + (taxed > 0 ? `; the other ${money(taxed)} is taxed like salary. ` : '. ')
      + 'Net pay is the cash: the gross salary minus the benefits and the income tax.';
  $('breakdown').hidden = false;
  for (const tr of $('rows').rows) tr.classList.toggle('selected', Number(tr.dataset.id) === p.id);
}

// ---------- the list ----------

async function load() {
  const params = new URLSearchParams();
  if ($('filterEmployee').value) params.set('employee_id', $('filterEmployee').value);
  if ($('filterMonth').value) params.set('month', $('filterMonth').value);
  const payslips = await payroll(`/?${params}`);
  $('rows').replaceChildren();
  for (const p of payslips) {
    const tr = $('rows').insertRow();
    tr.dataset.id = p.id;
    cell(tr, p.id);
    cell(tr, employeeName(p.employee_id));
    cell(tr, monthName(p.month));
    cell(tr, money(p.monthly_gross_salary), 'num');
    cell(tr, money(p.monthly_flexible_amount), 'num');
    cell(tr, money(p.monthly_tax_free), 'num');
    cell(tr, money(p.monthly_taxable_base), 'num');
    cell(tr, money(p.monthly_income_tax), 'num');
    cell(tr, money(p.net_pay), 'num good');
    const actions = tr.insertCell();
    actions.className = 'actions';
    actions.append(button('View', () => showBreakdown(p)),
                   button('Edit', () => edit(p)),
                   button('Delete', () => remove(p), 'danger'));
  }
  $('table').hidden = payslips.length === 0;
  $('empty').hidden = payslips.length > 0;
  $('empty').textContent = params.size
    ? 'No payslips match these filters.'
    : 'No payslips yet. Make the first one below.';
  const shown = payslips.find(p => p.id === selected);
  if (shown) showBreakdown(shown);
  else $('breakdown').hidden = true;
}

// ---------- make, edit and delete ----------

function resetForm() {
  editing = null;
  $('form').reset();
  $('month').value = thisMonth();
  $('formTitle').textContent = 'Make a payslip';
  $('save').textContent = 'Make payslip';
  $('formHint').textContent = 'The salary and the benefit plan are taken as they are now.';
  $('cancel').hidden = true;
}

function edit(p) {
  editing = p.id;
  $('employee').value = p.employee_id;
  $('month').value = p.month;
  $('formTitle').textContent = `Edit payslip ${p.id}`;
  $('save').textContent = 'Save and recalculate';
  $('formHint').textContent =
    'Saving takes the salary and the benefit plan again, as they are now.';
  $('cancel').hidden = false;
  $('form').scrollIntoView({ behavior: 'smooth' });
}

async function remove(p) {
  if (!confirm(`Delete the payslip of ${employeeName(p.employee_id)} for ${monthName(p.month)}?`)) return;
  try {
    await payroll(`/${p.id}`, 'DELETE');
    if (editing === p.id) resetForm();
    await load();
    status('Payslip deleted.');
  } catch (error) {
    status(error.message, true);
  }
}

$('form').onsubmit = async event => {
  event.preventDefault();
  const body = { employee_id: Number($('employee').value), month: $('month').value };
  try {
    const p = editing ? await payroll(`/${editing}`, 'PUT', body) : await payroll('/', 'POST', body);
    status(editing ? 'Payslip saved and recalculated.' : 'Payslip made.');
    resetForm();
    selected = p.id;
    await load();
  } catch (error) {
    status(error.message, true);
  }
};
$('cancel').onclick = resetForm;
$('filterEmployee').onchange = () => load().catch(error => status(error.message, true));
$('filterMonth').onchange = () => load().catch(error => status(error.message, true));

// ---------- start ----------

async function start() {
  try {
    const list = await api('/', 'GET', undefined, '/api/employees');
    employees = new Map(list.map(e => [e.id, e]));
    const options = () => list.map(e => new Option(`${e.name} (${e.department})`, e.id));
    $('employee').replaceChildren(...options());
    $('filterEmployee').append(...options());
    if (list.length === 0) {
      status('Add employees on the Employees page first: a payslip belongs to an employee.');
      $('save').disabled = true;
    } else {
      status('');
    }
    resetForm();
    await load();
  } catch (error) {
    status(error.message, true);
  }
}

start();
