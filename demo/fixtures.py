from datetime import datetime, timedelta, timezone


def records():
    now = datetime.now(timezone.utc)
    examples = [
        (
            "rail",
            "Rail operator adds evening services on two routes",
            "Northline Rail will add four evening departures next month, following a trial that drew more riders than expected.",
            1,
            "Northline Rail plans four additional evening departures on two routes after a trial drew more riders than expected.",
            ("positive", "Later departures may give evening travellers more flexibility."),
            ("neutral", "The excerpt reports the change and trial results without endorsing it."),
            ("positive", "Higher trial ridership suggests demand, though the excerpt does not quantify costs.", "Northline Rail"),
        ),
        (
            "consultation",
            "City opens consultation on a new rail crossing",
            "Residents have six weeks to comment on two proposed locations. The council has not selected a site.",
            3,
            "The council is seeking feedback on two possible sites for a rail crossing before choosing a location.",
            ("neutral", "The consultation invites input, but the effect on residents depends on the site."),
            ("neutral", "The excerpt states the consultation period and status without evaluative language."),
            (None, "The excerpt does not identify a business or give evidence of an organisational impact.", None),
        ),
        (
            "archive",
            "Rail station renovation reopens east entrance",
            "The east entrance reopened on Monday after accessibility improvements, including a new ramp.",
            44,
            "The station reopened its east entrance after accessibility work that included a new ramp.",
            ("positive", "The new ramp may make the entrance easier to use."),
            ("neutral", "The excerpt describes the reopening and the work in factual terms."),
            (None, "No business impact is described in the excerpt.", None),
        ),
    ]
    result = {}
    for article_id, title, excerpt, age, summary, public, tone, business in examples:
        result[article_id] = {
            "article": {
                "id": article_id,
                "title": title,
                "excerpt": excerpt,
                "source": "Demo Dispatch",
                "published_at": now - timedelta(days=age),
                "url": f"https://example.com/news/{article_id}",
            },
            "summary": summary,
            "perspectives": {
                "public_perception": {"label": public[0], "rationale": public[1]},
                "article_tone": {"label": tone[0], "rationale": tone[1]},
                "business_impact": {
                    "label": business[0],
                    "rationale": business[1],
                    "target": business[2],
                },
            },
        }
    return result
