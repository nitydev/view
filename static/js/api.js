// Backend API client. Every function throws an Error with a displayable message.

export const isAbortError = (err) => err?.name === "AbortError";

async function request(url, options = {}) {
  const res = await fetch(url, options);
  const data = await res.json().catch(() => null);
  if (!res.ok) {
    throw new Error(data?.detail || `HTTP ${res.status}`);
  }
  return data;
}

const workUrl = (workId) => `/api/works/${encodeURIComponent(workId)}`;

export async function fetchWorks({ signal } = {}) {
  const { works } = await request("/api/works", { signal });
  return Array.isArray(works) ? works : [];
}

export const fetchWork = (workId, { signal } = {}) =>
  request(workUrl(workId), { signal });

export const saveWork = (workId, { order, title }) =>
  request(`${workUrl(workId)}/order`, {
    method: "PUT",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ order, title }),
  });

export function uploadImages(workId, files) {
  const body = new FormData();
  Array.from(files).forEach((file) => body.append("files", file));
  return request(`${workUrl(workId)}/upload`, { method: "POST", body });
}
