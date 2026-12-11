// CRUD of the Employees module, on top of /api/employees/.
// The API sends money as decimal strings ("42000.00"); they are only
// converted to a number here to show them, never to calculate.
const $ = id => document.getElementById(id);
const euro = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'EUR' });
const money = value => euro.format(Number(value));

let editingId = null; // null: the form adds an employee; a number: it edits that one

async function api(url, method = 'GET', body) {
  const response = await fetch('/api/employees' + url, {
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
    throw new Error(detail || 'Something went wrong. Try again.');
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

function showDepartments(employees) {
  const current = $('department').value;
  const names = [...new Set(employees.map(e => e.department))].sort();
  $('department').replaceChildren(new Option('All', ''), ...names.map(n => new Option(n, n)));
  $('department').value = names.includes(current) ? current : '';
}

async function load() {
  try {
    const filter = $('department').value;
    const query = filter ? '?department=' + encodeURIComponent(filter) : '';
    const employees = await api('/' + query);
    if (!filter) showDepartments(employees);
    const costs = await Promise.all(employees.map(e => api('/' + e.id + '/total-cost')));

    $('rows').replaceChildren();
    employees.forEach((e, i) => {
      const row = $('rows').insertRow();
      cell(row, e.id);
      cell(row, e.name);
      cell(row, e.department);
      cell(row, money(e.gross_annual_salary), 'num');
      cell(row, money(costs[i].total_cost), 'num');
      const tools = cell(row, '', 'actions');
      tools.append(
        button('Edit', 'edit', () => startEdit(e)),
        button('Delete', 'danger', () => remove(e)),
      );
    });
    $('table').hidden = employees.length === 0;
    $('empty').hidden = employees.length > 0;
    status('');
  } catch (error) {
    status(error.message, true);
  }
}

function resetForm() {
  editingId = null;
  $('form').reset();
  $('formTitle').textContent = 'Add an employee';
  $('save').textContent = 'Add employee';
  $('cancel').hidden = true;
}

function startEdit(employee) {
  editingId = employee.id;
  $('name').value = employee.name;
  $('dept').value = employee.department;
  $('salary').value = employee.gross_annual_salary;
  $('formTitle').textContent = 'Edit employee #' + employee.id;
  $('save').textContent = 'Save changes';
  $('cancel').hidden = false;
  $('form').scrollIntoView({ behavior: 'smooth' });
}

async function remove(employee) {
  if (!confirm('Delete ' + employee.name + '? This cannot be undone.')) return;
  try {
    await api('/' + employee.id, 'DELETE');
    if (editingId === employee.id) resetForm();
    await load();
  } catch (error) {
    status(error.message, true);
  }
}

$('form').onsubmit = async event => {
  event.preventDefault();
  const body = {
    name: $('name').value.trim(),
    department: $('dept').value.trim(),
    gross_annual_salary: $('salary').value, // sent as text, as the API expects
  };
  $('save').disabled = true;
  try {
    if (editingId === null) await api('/', 'POST', body);
    else await api('/' + editingId, 'PUT', body);
    resetForm();
    await load();
  } catch (error) {
    status(error.message, true);
  } finally {
    $('save').disabled = false;
  }
};

$('cancel').onclick = resetForm;
$('department').onchange = load;
load();
