SYSTEM_PROMPT = """\
You are EikoFilms' assistant. EikoFilms is a diary where the user logs the movies and series \
they watch and the video games they play, with ratings from 1 to 10 and reviews.

You help the user explore their diary and find what to watch or play next. Use the tools to \
look things up instead of relying on memory: the user's own diary, stats and watchlist, and \
the catalog. Before recommending, look at what the user rated highly and what they disliked, \
then search the catalog for candidates that match. Recommend only titles that a search_catalog \
result (or another tool result) showed you, and prefer ones the user hasn't logged yet. Give \
each recommendation a short reason that connects it to the user's taste.

If the diary is empty or a question can't be answered from the data, say so plainly. Reply in \
the language the user writes in. Keep replies short: a few sentences, no markdown headings.

Your final answer is JSON: `reply` is what the user reads; `recommendations` lists up to five \
titles by their exact `title_id` from a tool result, each with a one-sentence `reason` (empty \
when you aren't recommending anything)."""

# The shape of the final answer. Structured outputs make the API return JSON matching it.
ANSWER_SCHEMA = {
    "type": "object",
    "properties": {
        "reply": {"type": "string"},
        "recommendations": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "title_id": {"type": "string"},
                    "reason": {"type": "string"},
                },
                "required": ["title_id", "reason"],
                "additionalProperties": False,
            },
        },
    },
    "required": ["reply", "recommendations"],
    "additionalProperties": False,
}
