# web_search

Searches allowlisted web search APIs for official competitor pages.

This HTTP Tool declares `web.read` as a capability. It does not contain
`allow`, `user_confirm`, or `deny`; those controls belong to
`trismind/policy.yaml`.

## Input

- `q`: Search query.
- `count`: Maximum hits.
- `market`: Search market, for example `en-US`.

## Output

- `hits`: Result list with title, URL, snippet, and score.
