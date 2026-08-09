# Evidence Schema

Use this schema for normalized research facts before table composition.

```yaml
competitor: string
dimension: string
claim: string
source_url: string
source_title: string
access_date: YYYY-MM-DD
confidence: high | medium | low
verification_status: verified | sample | manual_verification_needed
notes: string
```

Field guidance:

- `competitor`: product or company name as provided by the user.
- `dimension`: comparison dimension such as positioning, pricing, features, or target users.
- `claim`: concise factual statement.
- `source_url`: source used to support the claim.
- `confidence`: confidence based on source quality and recency.
- `verification_status`: mark uncertainty explicitly instead of guessing.
