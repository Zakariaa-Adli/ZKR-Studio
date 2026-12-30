// Local API client: bearer token from sessionStorage, no credentials in URLs after load.
const params = new URLSearchParams(location.search);
const token = params.get('session') || sessionStorage.getItem('zkr_token') || '';
if (params.has('session')) {
  sessionStorage.setItem('zkr_token', token);
  history.replaceState(null, '', location.pathname);
}

export const TOKEN = token;

export async function api(path, options = {}) {
  const opts = { ...options, headers: { Authorization: 'Bearer ' + TOKEN, ...(options.headers || {}) } };
  if (opts.body && !(opts.body instanceof FormData) && typeof opts.body !== 'string') {
    opts.headers['Content-Type'] = 'application/json';
    opts.body = JSON.stringify(opts.body);
  }
  const res = await fetch(path, opts);
  if (!res.ok) {
    let detail = `HTTP ${res.status}`;
    try { detail = (await res.json()).detail || detail; } catch { /* keep status */ }
    throw new Error(detail);
  }
  const ct = res.headers.get('content-type') || '';
  return ct.includes('application/json') ? res.json() : res;
}

export const url = path => path;
