// Small helpers for the Savings page and the dashboard, on top of /api/savings/.

const euro = new Intl.NumberFormat('en-GB', { style: 'currency', currency: 'EUR' });

// The API sends money as decimal strings ("720.00"): only formatted here.
export const money = value => euro.format(Number(value));

export async function api(url, method = 'GET', body, base = '/api/savings') {
  const response = await fetch(base + url, {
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

export function cell(row, value, className) {
  const td = row.insertCell();
  td.textContent = value;
  if (className) td.className = className;
  return td;
}

export function button(label, onclick, className = '') {
  const b = document.createElement('button');
  b.type = 'button';
  b.textContent = label;
  b.className = className;
  b.onclick = onclick;
  return b;
}

export function setStatus(element, message, error = false) {
  element.textContent = message;
  element.hidden = !message;
  element.classList.toggle('error', error);
}
