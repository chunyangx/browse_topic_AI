async function request(path, options) {
  let response;
  try {
    response = await fetch(path, { cache: "no-store", ...options });
  } catch {
    throw new Error("Could not reach the server. Try again.");
  }
  const data = await response.json().catch(() => null);
  if (response.status === 404 && data?.detail === "Not Found") {
    throw new Error("The news and analysis service is not enabled on this server.");
  }
  if (!response.ok || !data) {
    const error = new Error(typeof data?.detail === "string" ? data.detail : "The request could not be completed. Try again.");
    error.status = response.status;
    throw error;
  }
  return data;
}

export const api = {
  search: (query) => request(`/api/news?${new URLSearchParams({ q: query })}`),
  history: () => request("/api/analyses"),
  detail: (id) => request(`/api/analyses/${encodeURIComponent(id)}`),
  analyse: (articleId) => request("/api/analyses", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ article_id: articleId }),
  }),
};
