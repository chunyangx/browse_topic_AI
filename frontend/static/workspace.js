import { api } from "./api.js";
import { articleCard, articleDetail, defaultPerspective, statusText } from "./article-view.js";

const byId = (id) => document.getElementById(id);
const searchForm = byId("search-form");
const results = byId("results");
const searchPanel = byId("search-detail");
const savedList = byId("saved-list");
const savedPanel = byId("saved-detail");

const states = new Map();
let searchSelection;
let savedRequest = 0;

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

async function loadSaved() {
  const request = ++savedRequest;
  const status = byId("saved-status");
  const retry = byId("retry-saved");
  const back = byId("back-to-search");
  savedList.replaceChildren();
  articleDetail(savedPanel, null, {}, { empty: "Select a saved article to read its analysis." });
  status.className = "";
  status.textContent = "Loading saved analyses…";
  retry.hidden = true;
  back.hidden = true;
  try {
    const { analyses } = await api.saved();
    if (request !== savedRequest) return;
    status.textContent = analyses.length ? "" : "No saved analyses yet.";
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
          backLabel: "Back to saved articles",
        });
        savedPanel.querySelector("h2").focus();
      }));
    }
  } catch (error) {
    if (request !== savedRequest) return;
    status.className = "error";
    status.textContent = error.message;
    retry.hidden = false;
  }
}

function navigate() {
  const showingSaved = location.hash === "#saved";
  byId("search").hidden = showingSaved;
  byId("saved").hidden = !showingSaved;
  for (const link of document.querySelectorAll("nav a")) {
    if (link.hash === (showingSaved ? "#saved" : "#search")) link.setAttribute("aria-current", "page");
    else link.removeAttribute("aria-current");
  }
  if (showingSaved) loadSaved();
  else {
    savedRequest += 1;
    renderSearchDetail();
  }
}

byId("retry-saved").addEventListener("click", loadSaved);
window.addEventListener("hashchange", navigate);
navigate();
