import { api } from "./api.js";
import { articleCard, articleDetail, defaultPerspective, element, statusText } from "./article-view.js";

const byId = (id) => document.getElementById(id);
const searchForm = byId("search-form");
const results = byId("results");
const searchPanel = byId("search-detail");
const savedList = byId("saved-list");
const savedPanel = byId("saved-detail");

const states = new Map();
let searchSelection;
let savedRequest = 0;
const bookmarkKey = "browse-topic-ai.bookmarks";

function bookmarkIds() {
  const data = JSON.parse(localStorage.getItem(bookmarkKey) ?? "[]");
  if (!Array.isArray(data) || !data.every((id) => typeof id === "string")) {
    throw new Error("Invalid bookmarks");
  }
  return [...new Set(data)];
}

function bookmarkControl(id) {
  const control = element("div");
  const button = element("button", "Save Analysis");
  button.type = "button";
  const feedback = element("p", "", "meta");
  feedback.setAttribute("role", "status");
  control.append(button, feedback);
  try {
    if (bookmarkIds().includes(id)) button.textContent = "Remove bookmark";
  } catch {
    button.disabled = true;
    feedback.textContent = "Bookmarks are unavailable in this browser.";
  }
  button.addEventListener("click", () => {
    try {
      const ids = bookmarkIds();
      const removing = ids.includes(id);
      localStorage.setItem(bookmarkKey, JSON.stringify(
        removing ? ids.filter((savedId) => savedId !== id) : [id, ...ids],
      ));
      button.textContent = removing ? "Save Analysis" : "Remove bookmark";
      feedback.textContent = removing ? "Bookmark removed." : "Saved on this browser.";
      if (location.hash === "#saved") {
        byId("saved-title").focus();
        loadCollection();
      }
    } catch {
      feedback.textContent = "Could not update bookmarks in this browser.";
    }
  });
  return control;
}

function getState(article) {
  if (!states.has(article.id)) states.set(article.id, {});
  return states.get(article.id);
}

function markSelected(list, articleId) {
  for (const button of list.querySelectorAll("button[data-article-id]")) {
    button.setAttribute("aria-pressed", String(button.dataset.articleId === articleId));
  }
}

function focusSelected(list) {
  list.querySelector('[aria-pressed="true"]')?.focus();
}

function renderSearchDetail(focusHeading = false) {
  const article = searchSelection?.article;
  articleDetail(searchPanel, searchSelection, article ? getState(article) : {}, {
    back: () => focusSelected(results),
    analyse: () => updateAnalysis(article, true),
    reload: () => updateAnalysis(article, false),
    bookmark: bookmarkControl,
  });
  if (focusHeading) searchPanel.querySelector("h2")?.focus();
}

function refreshAnalysis(article) {
  const state = getState(article);
  const button = [...results.querySelectorAll("button[data-article-id]")]
    .find((item) => item.dataset.articleId === article.id);
  const status = state.record ? "completed" : state.pending ? "processing"
    : state.error && !state.readError ? "failed" : state.reference?.status;
  if (button) button.parentElement.querySelector(".article-status").textContent = statusText(status);
  if (searchSelection?.article.id === article.id) {
    const restoreFocus = searchPanel.contains(document.activeElement);
    renderSearchDetail(restoreFocus);
  }
}

async function updateAnalysis(article, generate) {
  const state = getState(article);
  if (state.pending || state.record) return;
  let reading = !generate;
  state.error = null;
  state.readError = false;
  state.pending = generate || state.reference.status === "processing" ? "Analysing article…" : "Loading saved analysis…";
  refreshAnalysis(article);

  try {
    let record = generate ? await api.analyse(article.id) : await api.detail(state.reference.id);
    for (let attempt = 0; record.status === "processing" && attempt < 45; attempt += 1) {
      reading = true;
      state.reference = { id: record.id, status: "processing" };
      await new Promise((resolve) => setTimeout(resolve, 1000));
      record = await api.detail(record.id);
    }
    if (record.status === "failed") {
      reading = false;
      state.reference = { id: record.id, status: "failed" };
      throw new Error(record.message || "Analysis failed. Try again.");
    }
    if (record.status !== "completed") {
      throw new Error("Analysis is still processing. Check again shortly.");
    }
    state.record = record;
  } catch (error) {
    state.error = error.message;
    state.readError = reading;
  } finally {
    state.pending = null;
    refreshAnalysis(article);
  }
}

function selectSearchArticle(article) {
  searchSelection = { article, perspective: defaultPerspective };
  markSelected(results, article.id);
  renderSearchDetail(true);
  const state = getState(article);
  if (!state.record && ["completed", "processing"].includes(state.reference?.status)) {
    updateAnalysis(article, false);
  }
}

searchForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const status = byId("search-status");
  const query = byId("query").value.trim();
  const submit = searchForm.querySelector("button");
  if (submit.disabled) return;
  if (!query) {
    status.className = "error";
    status.textContent = "Enter a topic or keyword.";
    return;
  }

  submit.disabled = true;
  status.className = "";
  status.textContent = "Searching news…";
  searchSelection = null;
  results.replaceChildren();
  renderSearchDetail();
  try {
    const { articles } = await api.search(query);
    status.textContent = articles.length
      ? `${articles.length} ${articles.length === 1 ? "article" : "articles"} for “${query}”`
      : `No recent articles found for “${query}”. Try another topic.`;
    for (const article of articles) {
      const state = getState(article);
      state.reference = article.analysis;
      if (article.analysis?.status === "failed" && !state.pending && !state.record) {
        state.error = "The previous analysis failed. Try again.";
        state.readError = false;
      }
      results.append(articleCard(article, null, () => selectSearchArticle(article)));
      refreshAnalysis(article);
    }
  } catch (error) {
    status.className = "error";
    status.textContent = error.message;
  } finally {
    submit.disabled = false;
  }
});

async function loadCollection() {
  const personal = location.hash === "#saved";
  const request = ++savedRequest;
  const status = byId("saved-status");
  const retry = byId("retry-saved");
  const back = byId("empty-collection-link");
  byId("saved-title").textContent = personal ? "Saved analyses" : "Shared history";
  byId("collection-description").textContent = personal
    ? "Saved on this browser. Bookmarks don’t sync across devices."
    : "Completed analyses are shared and reusable, even after articles age out of search.";
  back.href = personal ? "#history" : "#search";
  back.textContent = personal ? "Browse Shared History" : "Go to Search News";
  savedList.replaceChildren();
  articleDetail(savedPanel, null, {}, { empty: "Select an article to read its analysis." });
  status.className = "";
  status.textContent = "Loading analyses…";
  retry.hidden = true;
  back.hidden = true;
  try {
    let analyses;
    let unavailable = [];
    if (personal) {
      const ids = bookmarkIds();
      const responses = await Promise.allSettled(ids.map((id) => api.detail(id)));
      if (request !== savedRequest) return;
      analyses = [];
      for (const [index, response] of responses.entries()) {
        if (response.status === "fulfilled" && response.value.status === "completed") {
          analyses.push(response.value);
        } else if (response.status === "rejected" && response.reason.status !== 404) {
          throw response.reason;
        } else {
          unavailable.push(ids[index]);
        }
      }
    } else {
      ({ analyses } = await api.history());
    }
    if (request !== savedRequest) return;
    status.textContent = analyses.length || unavailable.length ? "" :
      personal ? "No saved analyses yet." : "No shared analyses yet.";
    back.hidden = Boolean(analyses.length);
    for (const record of analyses) {
      const { article } = record;
      getState(article).record = record;
      refreshAnalysis(article);
      savedList.append(articleCard(article, record, () => {
        const savedSelection = { article, perspective: defaultPerspective };
        markSelected(savedList, article.id);
        articleDetail(savedPanel, savedSelection, { record }, {
          back: () => focusSelected(savedList),
          backLabel: "Back to analyses",
          bookmark: bookmarkControl,
        });
        savedPanel.querySelector("h2").focus();
      }));
    }
    for (const id of unavailable) {
      const row = element("li");
      row.append(element("p", "This bookmarked analysis is no longer available."), bookmarkControl(id));
      savedList.append(row);
    }
  } catch (error) {
    if (request !== savedRequest) return;
    status.className = "error";
    status.textContent = error.message;
    retry.hidden = false;
  }
}

function navigate() {
  const collection = ["#saved", "#history"].includes(location.hash);
  byId("search").hidden = collection;
  byId("saved").hidden = !collection;
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === (collection ? location.hash : "#search")) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (collection) loadCollection();
  else {
    savedRequest += 1;
    renderSearchDetail();
  }
}

byId("retry-saved").addEventListener("click", loadCollection);
window.addEventListener("hashchange", navigate);
navigate();
