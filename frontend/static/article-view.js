const perspectives = {
  public_perception: { option: "Public perception", title: "Estimated public sentiment", note: "AI estimate, not measured public opinion." },
  article_tone: { option: "Article tone", title: "Article tone", note: "AI assessment of the framing in the excerpt." },
  business_impact: { option: "Business impact", title: "Business impact", note: "AI assessment of potential impact, not a guaranteed outcome." },
};
export const defaultPerspective = "public_perception";

export function element(tag, content, className) {
  const node = document.createElement(tag);
  if (content) node.textContent = content;
  if (className) node.className = className;
  return node;
}

const dates = new Intl.DateTimeFormat(undefined, { dateStyle: "medium", timeStyle: "short" });
const formatDate = (iso) => dates.format(new Date(iso));

export function statusText(status) {
  return {
    completed: "Analysed · View analysis",
    failed: "Analysis failed",
    processing: "Analysing article…",
  }[status] ?? "Not analysed";
}

export function articleLink(article) {
  let url;
  try {
    url = new URL(article.url);
  } catch {
    return element("span", "Original link unavailable", "muted");
  }
  if (!["https:", "http:"].includes(url.protocol)) {
    return element("span", "Original link unavailable", "muted");
  }
  const link = element("a", "Read original article ↗");
  link.href = url.href;
  link.target = "_blank";
  link.rel = "noopener noreferrer";
  return link;
}

function articleExcerpt(article) {
  return article.excerpt || "No excerpt supplied.";
}

export function articleCard(article, record, onSelect) {
  const card = element("li");
  const select = element("button", article.title);
  select.type = "button";
  select.dataset.articleId = article.id;
  select.setAttribute("aria-pressed", "false");
  select.addEventListener("click", onSelect);
  const status = element("p", record
    ? `Analysed ${formatDate(record.analysed_at)} · Estimated public sentiment: ${record.perspectives.public_perception.label}`
    : statusText(article.analysis?.status), "article-status");
  card.append(
    select,
    element("p", `${article.source} · Published ${formatDate(article.published_at)}`),
    ...(!record ? [element("p", `Article excerpt: ${articleExcerpt(article)}`)] : []),
    status,
    ...(!record ? [articleLink(article)] : []),
  );
  return card;
}

function assessmentView(container, record, perspective) {
  const definition = perspectives[perspective];
  const result = record.perspectives[perspective];
  const label = result.label ? result.label[0].toUpperCase() + result.label.slice(1) : "Not applicable";
  const subject = result.target ? ` · ${result.target}` : "";
  container.replaceChildren(
    element("h4", `${definition.title}${subject}: ${label}`),
    element("p", result.rationale),
    element("p", definition.note, "muted"),
  );
}

function perspectiveSelector(selection, record, assessment, name) {
  const fieldset = element("fieldset");
  fieldset.append(element("legend", "Sentiment perspective"));
  for (const [value, definition] of Object.entries(perspectives)) {
    const input = element("input");
    input.type = "radio";
    input.name = name;
    input.value = value;
    input.checked = selection.perspective === value;
    input.addEventListener("change", () => {
      selection.perspective = value;
      if (record) assessmentView(assessment, record, value);
    });
    const label = element("label");
    label.append(input, definition.option);
    fieldset.append(label);
  }
  return fieldset;
}

export function articleDetail(panel, selection, state, actions = {}) {
  if (!selection) {
    panel.replaceChildren(element("p", actions.empty ?? "Select an article to view its details.", "muted"));
    return;
  }
  const { article } = selection;
  const heading = element("h2", article.title, "article-title");
  heading.tabIndex = -1;
  const back = element("button", actions.backLabel ?? "Back to results", "mobile-back");
  back.type = "button";
  back.addEventListener("click", () => actions.back());
  const analysis = element("div", "", "analysis");
  panel.replaceChildren(
    back,
    heading,
    element("p", `${article.source} · Published ${formatDate(article.published_at)}`, "meta"),
    element("h3", "Article excerpt"),
    element("p", articleExcerpt(article)),
    articleLink(article),
    analysis,
  );

  const record = state.record;
  if (record) {
    const assessment = element("div", "", "assessment");
    assessment.setAttribute("aria-live", "polite");
    assessmentView(assessment, record, selection.perspective);
    analysis.append(
      element("h3", "AI summary"),
      element("p", "Based on the available article excerpt, not the full article.", "muted"),
      element("p", record.summary),
      perspectiveSelector(selection, record, assessment, panel.id),
      assessment,
      element("p", `In shared history · Analysed ${formatDate(record.analysed_at)}`, "meta"),
      actions.bookmark(record.id),
    );
    return;
  }

  analysis.append(
    element("h3", "Article analysis"),
    element("p", "AI analysis is based on the available article excerpt, not the full article.", "muted"),
    perspectiveSelector(selection, null, null, panel.id),
    element("p", "One analysis saves all three standard perspectives. Choose which one to see first.", "muted"),
  );
  if (state.pending || state.error) {
    const status = element("p", state.pending || state.error, state.error ? "error" : undefined);
    status.setAttribute("role", state.error ? "alert" : "status");
    analysis.append(status);
  }
  const action = element("button",
    state.readError ? "Retry loading analysis" : state.error ? "Retry analysis" : "Analyse Article",
    "primary");
  action.type = "button";
  action.disabled = Boolean(state.pending);
  action.addEventListener("click", state.readError ? actions.reload : actions.analyse);
  analysis.append(action);
}
