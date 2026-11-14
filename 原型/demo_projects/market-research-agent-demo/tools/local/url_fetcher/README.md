# url_fetcher

Fetches allowlisted official pages for evidence extraction.

This HTTP Tool declares `web.read` as a capability and narrows the implementation
boundary with `network.allowed_hosts`. Permission control still belongs to
`trismind/policy.yaml`.

## Input

- `url`: URL to fetch.
- `timeout_seconds`: Request timeout.

## Output

- `status`: HTTP status.
- `content_type`: Response content type.
- `text`: Extracted text.
