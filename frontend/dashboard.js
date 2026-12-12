// The dashboard: GET /api/savings/dashboard combines Employees, Benefit plans,
// Spending and Payroll. Money arrives as decimal strings and is only turned
// into a number to show it, never to calculate (the API does the maths).
import { api, money, cell, setStatus } from '/savings/api.js';

const $ = id => document.getElementById(id);

function fillYears() {
  const now = new Date().getFullYear();
  for (let y = now + 1; y >= now - 3; y--) $('year').append(new Option(y, y));
  $('year').value = now;
}

function departmentRow(d) {
  const tr = $('departments').insertRow();
  cell(tr, d.department);
  cell(tr, d.employees, 'num');
  cell(tr, money(d.annual_saving), 'num good');
  cell(tr, money(d.annual_flexible_amount), 'num');
  cell(tr, d.annual_budget === null ? 'No budget' : money(d.annual_budget), 'num');

  const used = tr.insertCell();
  if (d.annual_budget !== null && Number(d.annual_budget) > 0) {
    const share = Number(d.annual_flexible_amount) / Number(d.annual_budget);
    const bar = document.createElement('div');
    bar.className = 'bar';
    bar.title = `${Math.round(share * 100)} % of the budget`;
    const fill = document.createElement('div');
    fill.style.width = `${Math.min(share, 1) * 100}%`;
    if (d.over_budget) fill.className = 'over';
    bar.append(fill);
    used.append(bar);
  }
  cell(tr, d.budget_remaining === null ? '–' : money(d.budget_remaining),
       'num ' + (d.over_budget ? 'bad' : ''));
}

function employeeRow(e) {
  const tr = $('people').insertRow();
  cell(tr, e.name);
  cell(tr, e.department);
  cell(tr, money(e.gross_annual_salary), 'num');
  cell(tr, money(e.annual_flexible_amount), 'num');
  cell(tr, money(e.income_tax_without_plan), 'num');
  cell(tr, money(e.income_tax_with_plan), 'num');
  cell(tr, money(e.annual_saving), 'num good');
  cell(tr, money(e.benefit_spending), 'num');
  cell(tr, money(e.net_pay_paid), 'num');
}

async function load() {
  setStatus($('status'), 'Loading the dashboard…');
  try {
    const board = await api(`/dashboard?year=${$('year').value}`);
    const c = board.company;
    $('saving').textContent = money(c.annual_saving);
    $('employees').textContent = c.employees;
    $('flexible').textContent = money(c.annual_flexible_amount);
    $('spent').textContent = money(c.benefit_spending);
    $('netpay').textContent = money(c.net_pay_paid);

    $('departments').replaceChildren();
    board.departments.forEach(departmentRow);
    $('people').replaceChildren();
    board.employees.forEach(employeeRow);

    $('content').hidden = false;
    setStatus($('status'), board.employees.length ? '' :
      'No employees yet: add them on the Employees page.');
  } catch (error) {
    setStatus($('status'), error.message, true);
  }
}

fillYears();
$('year').onchange = load;
load();
