// The page of the Savings & budgets report module: scenarios (create, read,
// update, delete and their tax result) and department budgets.
import { api, button, cell, money, setStatus } from './api.js';

const $ = id => document.getElementById(id);
let employees = new Map();   // id -> employee, from /api/employees/
let editingScenario = null;  // null: the form adds; a number: it edits that scenario
let editingBudget = null;

const status = (message, error = false) => setStatus($('status'), message, error);

// ---------- scenarios ----------

function resetScenarioForm() {
  editingScenario = null;
  $('scenarioForm').reset();
  $('scenarioTitle').textContent = 'Add a scenario';
  $('saveScenario').textContent = 'Add scenario';
  $('cancelScenario').hidden = true;
}

function editScenario(s) {
  editingScenario = s.id;
  $('employee').value = s.employee_id;
  $('salary').value = s.gross_annual_salary;
  $('flexible').value = s.monthly_flexible_amount;
  $('scenarioTitle').textContent = `Edit scenario ${s.id}`;
  $('saveScenario').textContent = 'Save changes';
  $('cancelScenario').hidden = false;
  $('scenarioForm').scrollIntoView({ behavior: 'smooth' });
}

async function deleteScenario(s) {
  if (!confirm(`Delete scenario ${s.id}?`)) return;
  try {
    await api(`/${s.id}`, 'DELETE');
    if (editingScenario === s.id) resetScenarioForm();
    await loadScenarios();
    status('Scenario deleted.');
  } catch (error) {
    status(error.message, true);
  }
}

async function loadScenarios() {
  const scenarios = await api('/');
  const results = await Promise.all(scenarios.map(s => api(`/${s.id}/result`)));
  $('scenarios').replaceChildren();
  scenarios.forEach((s, i) => {
    const r = results[i];
    const tr = $('scenarios').insertRow();
    cell(tr, s.id);
    cell(tr, employees.get(s.employee_id)?.name ?? `#${s.employee_id}`);
    cell(tr, money(s.gross_annual_salary), 'num');
    cell(tr, money(s.monthly_flexible_amount), 'num');
    cell(tr, money(r.income_tax_without_plan), 'num');
    cell(tr, money(r.income_tax_with_plan), 'num');
    const saved = cell(tr, money(r.annual_saving), 'num good');
    if (!r.within_salary_cap) {
      saved.title = `Over the 30 % cap (${money(r.annual_salary_cap)} a year): only the cap counts`;
      saved.textContent += ' *';
    }
    cell(tr, money(r.monthly_saving), 'num');
    const actions = tr.insertCell();
    actions.className = 'actions';
    actions.append(button('Edit', () => editScenario(s)),
                   button('Delete', () => deleteScenario(s), 'danger'));
  });
  $('scenarioTable').hidden = scenarios.length === 0;
  $('noScenarios').hidden = scenarios.length > 0;
}

$('scenarioForm').onsubmit = async event => {
  event.preventDefault();
  const body = {
    employee_id: Number($('employee').value),
    monthly_flexible_amount: $('flexible').value,
  };
  if ($('salary').value) body.gross_annual_salary = $('salary').value;
  try {
    if (editingScenario) await api(`/${editingScenario}`, 'PUT', body);
    else await api('/', 'POST', body);
    status(editingScenario ? 'Scenario saved.' : 'Scenario added.');
    resetScenarioForm();
    await loadScenarios();
  } catch (error) {
    status(error.message, true);
  }
};
$('cancelScenario').onclick = resetScenarioForm;

// ---------- budgets ----------

function resetBudgetForm() {
  editingBudget = null;
  $('budgetForm').reset();
  $('year').value = new Date().getFullYear();
  $('budgetTitle').textContent = 'Add a budget';
  $('saveBudget').textContent = 'Add budget';
  $('cancelBudget').hidden = true;
}

function editBudget(b) {
  editingBudget = b.id;
  $('department').value = b.department;
  $('year').value = b.year;
  $('budget').value = b.annual_budget;
  $('budgetTitle').textContent = `Edit the ${b.department} budget`;
  $('saveBudget').textContent = 'Save changes';
  $('cancelBudget').hidden = false;
}

async function deleteBudget(b) {
  if (!confirm(`Delete the ${b.year} budget of ${b.department}?`)) return;
  try {
    await api(`/budgets/${b.id}`, 'DELETE');
    if (editingBudget === b.id) resetBudgetForm();
    await loadBudgets();
    status('Budget deleted.');
  } catch (error) {
    status(error.message, true);
  }
}

async function loadBudgets() {
  const budgets = await api('/budgets/');
  $('budgets').replaceChildren();
  for (const b of budgets) {
    const tr = $('budgets').insertRow();
    cell(tr, b.year);
    cell(tr, b.department);
    cell(tr, money(b.annual_budget), 'num');
    const actions = tr.insertCell();
    actions.className = 'actions';
    actions.append(button('Edit', () => editBudget(b)),
                   button('Delete', () => deleteBudget(b), 'danger'));
  }
  $('budgetTable').hidden = budgets.length === 0;
  $('noBudgets').hidden = budgets.length > 0;
}

$('budgetForm').onsubmit = async event => {
  event.preventDefault();
  const body = {
    department: $('department').value.trim(),
    year: Number($('year').value),
    annual_budget: $('budget').value,
  };
  try {
    if (editingBudget) await api(`/budgets/${editingBudget}`, 'PUT', body);
    else await api('/budgets/', 'POST', body);
    status(editingBudget ? 'Budget saved.' : 'Budget added.');
    resetBudgetForm();
    await loadBudgets();
  } catch (error) {
    status(error.message, true);
  }
};
$('cancelBudget').onclick = resetBudgetForm;

// ---------- start ----------

async function start() {
  try {
    const list = await api('/', 'GET', undefined, '/api/employees');
    employees = new Map(list.map(e => [e.id, e]));
    $('employee').replaceChildren(...list.map(e => new Option(`${e.name} (${e.department})`, e.id)));
    $('departments').replaceChildren(
      ...[...new Set(list.map(e => e.department))].sort().map(d => new Option(d)));
    if (list.length === 0) {
      status('Add employees on the Employees page first: a scenario belongs to an employee.');
      $('saveScenario').disabled = true;
    } else {
      status('');
    }
    resetBudgetForm();
    await Promise.all([loadScenarios(), loadBudgets()]);
  } catch (error) {
    status(error.message, true);
  }
}

start();
