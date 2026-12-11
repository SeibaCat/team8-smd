// CRUD is per plan id. Tax exemptions are per employee and benefit code.
const $ = id => document.getElementById(id);
const labels = {
  meal: 'Meal card', transport: 'Public transport', health: 'Health insurance',
  childcare: 'Childcare', training: 'Training',
};
const months = new Intl.DateTimeFormat('en', { month: 'long', year: 'numeric' });
const params = new URLSearchParams(location.search);
const period = /^\d{4}-(0[1-9]|1[0-2])$/.test(params.get('month'))
  ? new Date(params.get('month') + '-01T12:00:00') : new Date();
period.setDate(1);

let employees = [];
let requestId = 0;
let editing = null;
let deleting = false;
let saving = false;

// The API sends decimal strings. Use whole cents for monetary display arithmetic.
function cents(value) {
  const [whole, fraction = ''] = value.split('.');
  return BigInt(whole) * 100n + BigInt(fraction.padEnd(2, '0'));
}
function money(value) {
  const n = typeof value === 'bigint' ? value : cents(value);
  return '€' + (n / 100n).toLocaleString('en-GB') + '.' + String(n % 100n).padStart(2, '0');
}
// Only non-monetary percentages are converted to numbers for the charts.
function percent(part, total) {
  return total ? Number((part * 1000n + total / 2n) / total) / 10 : 0;
}
function percentLabel(value, part, total) {
  if (value === 100 && part !== total) return part > total ? '>100%' : '<100%';
  return value === 0 && part > 0n ? '<0.1%' : value + '%';
}

async function api(url, method = 'GET', body) {
  const response = await fetch('/api/' + url, {
    method, cache: 'no-store',
    headers: body ? { 'Content-Type': 'application/json' } : {},
    body: body ? JSON.stringify(body) : undefined,
  });
  if (response.status === 204) return;
  const data = await response.json().catch(() => null);
  if (!response.ok || data === null) {
    const detail = data?.detail;
    if (Array.isArray(detail)) throw new Error(detail.map(d => d.msg).join(' '));
    throw new Error(detail || 'Could not load FlexPay data. Refresh and try again.');
  }
  return data;
}

function text(id, value) { $(id).textContent = value; }
function status(message, error = false) {
  text('status', message);
  $('status').hidden = !message;
  $('status').classList.toggle('error', error);
}

function showPeriod() {
  const year = period.getFullYear();
  $('month').replaceChildren();
  for (let i = 0; i < 12; i++) {
    const value = year + '-' + String(i + 1).padStart(2, '0');
    $('month').add(new Option(months.format(new Date(year, i, 1)), value));
  }
  $('month').selectedIndex = period.getMonth();
  text('monthLabel', months.format(period));
  text('year', year);
}

function showEmployee(employee) {
  text('name', employee.name);
  text('dept', employee.department);
  text('avatar', employee.name.trim().split(/\s+/).slice(0, 2).map(w => w[0]).join('').toUpperCase());
}

function showFigures(plan) {
  const total = cents(plan.monthly_total);
  const max = cents(plan.monthly_maximum);
  const used = percent(total, max);
  const exempt = cents(plan.monthly_tax_free);
  const share = percent(exempt, total);
  const over = !plan.within_salary_cap;
  for (const [id, amount] of Object.entries({
    total: plan.monthly_total, free: plan.monthly_tax_free, taxed: plan.monthly_taxable,
    salary: plan.gross_annual_salary, cap: plan.annual_salary_cap,
    annual: plan.annual_total, annualFree: plan.annual_tax_free, annualTaxed: plan.annual_taxable,
  })) text(id, money(amount));

  text('maximum', 'of ' + money(max));
  text('flag', over ? 'Over limit' : max === total ? 'At limit' : 'Within limit');
  text('remaining', over ? money(plan.monthly_excess) + ' over' : money(max - total) + ' available');
  text('used', max ? percentLabel(used, total, max) + ' of limit used' : 'No capacity');
  $('flag').classList.toggle('over', over);
  $('fill').classList.toggle('over', over);
  $('fill').style.width = (over ? 100 : Math.min(used, 100)) + '%';
  text('share', total ? percentLabel(share, exempt, total) : '—');
  $('ring').style.background = total
    ? 'conic-gradient(var(--mint) ' + share + '%, var(--gold) 0)' : '';
  $('warning').hidden = !over;
  if (over) text('warning', 'Over the salary limit. Reduce monthly benefits by ' +
    money(plan.monthly_excess) + ' before running payroll.');
}

function icon(name) {
  const svg = document.createElementNS('http://www.w3.org/2000/svg', 'svg');
  svg.classList.add('icon');
  svg.setAttribute('aria-hidden', 'true');
  const use = document.createElementNS(svg.namespaceURI, 'use');
  use.setAttribute('href', '#' + name);
  svg.append(use);
  return svg;
}

function actions(plan) {
  const tools = document.createElement('div');
  tools.className = 'actions';
  for (const [symbol, verb] of [['edit', 'Edit'], ['remove', 'Delete']]) {
    const button = document.createElement('button');
    button.className = 'plain ' + symbol;
    button.title = verb + ' ' + labels[plan.benefit] + ' allocation #' + plan.id;
    button.setAttribute('aria-label', button.title);
    button.append(icon(symbol));
    button.onclick = () => openEditor(plan, symbol === 'remove');
    tools.append(button);
  }
  return tools;
}

function showRows(benefits, plans) {
  $('rows').replaceChildren();
  $('empty').hidden = plans.length > 0;
  $('items').hidden = plans.length === 0;
  text('count', plans.length + (plans.length === 1 ? ' allocation' : ' allocations'));
  for (const b of benefits) {
    const group = plans.filter(p => p.benefit === b.benefit);
    const row = $('rows').insertRow();
    const type = row.insertCell();
    const badge = document.createElement('span');
    badge.className = b.benefit;
    badge.append(icon(b.benefit));
    const name = document.createElement('div');
    const title = document.createElement('strong');
    title.textContent = labels[b.benefit];
    const providers = document.createElement('small');
    providers.textContent = b.catalogue_providers.join(' · ') || 'No listed providers';
    name.append(title, providers);
    const label = document.createElement('div');
    label.className = 'type';
    label.append(badge, name);
    type.append(label);
    for (const [key, value] of [['Allocated', b.monthly_total],
      ['Tax-free', b.monthly_tax_free], ['Taxable', b.monthly_taxable]]) {
      const cell = row.insertCell();
      cell.dataset.label = key;
      cell.textContent = money(value);
    }
    const tools = row.insertCell();
    if (group.length === 1) {
      tools.append(actions(group[0]));
    } else {
      // Keep the shared exemption on the group, with separate controls for each id.
      for (const plan of group) {
        const sub = $('rows').insertRow();
        sub.className = 'entry';
        sub.insertCell().textContent = 'Allocation #' + plan.id;
        sub.insertCell().textContent = money(plan.monthly_amount);
        sub.insertCell().colSpan = 2;
        sub.insertCell().append(actions(plan));
      }
    }
  }
}

// Ignore late responses if the employee or projection month has changed.
async function load(refresh = false, message = '') {
  const token = ++requestId;
  const selected = $('employee').value || params.get('employee');
  $('content').hidden = true;
  $('add').disabled = true;
  status('Loading plan…');
  showPeriod();
  try {
    if (refresh || !employees.length) {
      const list = await api('employees/');
      if (token !== requestId) return;
      employees = list;
      $('employee').replaceChildren(...list.map(e =>
        new Option(e.name + ' · ' + e.department + ' (#' + e.id + ')', e.id)));
      if (list.some(e => String(e.id) === selected)) $('employee').value = selected;
      $('person').hidden = !list.length;
    }
    if (!employees.length) {
      status('Add an employee in Employees, then refresh this page to create a plan.');
      return;
    }
    const employee = employees[$('employee').selectedIndex];
    showEmployee(employee);
    const [rows, summary] = await Promise.all([
      api('plans/?employee_id=' + employee.id),
      api('plans/employees/' + employee.id + '/summary?month=' + $('month').value),
    ]);
    if (token !== requestId) return;
    const url = new URL(location.href);
    url.searchParams.set('month', $('month').value);
    url.searchParams.set('employee', employee.id);
    history.replaceState(null, '', url);
    showFigures(summary);
    showRows(summary.benefits, rows);
    $('content').hidden = false;
    $('add').disabled = false;
    status(message);
  } catch (err) {
    if (token === requestId) status(err.message + ' Use Refresh to reload.', true);
  }
}

function openEditor(plan, remove = false) {
  editing = plan;
  deleting = remove;
  const employee = employees[$('employee').selectedIndex];
  const title = remove ? 'Delete allocation?' : plan ? 'Edit allocation' : 'Add benefit';
  text('title', title);
  text('context', employee.name + (remove
    ? ' · ' + labels[plan.benefit] + ' · ' + money(plan.monthly_amount) + ' per month' : ''));
  $('problem').hidden = true;
  $('fields').hidden = $('fields').disabled = remove;
  $('benefit').value = plan?.benefit || 'meal';
  $('amount').value = plan?.monthly_amount || '';
  text('save', remove ? 'Delete' : plan ? 'Save changes' : 'Add benefit');
  $('save').classList.toggle('danger', remove);
  $('editor').showModal();
  $(remove ? 'cancel' : plan ? 'amount' : 'benefit').focus();
}

$('form').onsubmit = async event => {
  event.preventDefault();
  if (saving) return;
  const value = $('amount').value.trim().replace(',', '.');
  const valid = /^\d{1,8}([.]\d{1,2})?$/.test(value);
  if (!deleting && (!valid || cents(value) <= 0n)) {
    text('problem', 'Enter a positive amount with up to two decimal places.');
    $('problem').hidden = false;
    $('amount').focus();
    return;
  }
  saving = true;
  $('save').disabled = $('cancel').disabled = true;
  try {
    const url = editing ? 'plans/' + editing.id : 'plans/';
    const method = deleting ? 'DELETE' : editing ? 'PUT' : 'POST';
    const body = deleting ? undefined : {
      employee_id: Number($('employee').value), benefit: $('benefit').value, monthly_amount: value,
    };
    await api(url, method, body);
    $('editor').close();
    await load(false, deleting ? 'Allocation deleted.' : 'Allocation saved.');
  } catch (err) {
    text('problem', err.message);
    $('problem').hidden = false;
  } finally {
    saving = false;
    $('save').disabled = $('cancel').disabled = false;
  }
};

for (const [code, label] of Object.entries(labels)) $('benefit').add(new Option(label, code));
$('editor').oncancel = event => { if (saving) event.preventDefault(); };
$('cancel').onclick = () => $('editor').close();
$('add').onclick = () => openEditor(null);
$('employee').onchange = () => load();
$('refresh').onclick = () => load(true);
$('month').onchange = () => { period.setMonth($('month').selectedIndex); load(); };
$('prev').onclick = () => { period.setMonth(period.getMonth() - 1); load(); };
$('next').onclick = () => { period.setMonth(period.getMonth() + 1); load(); };
load(true);
