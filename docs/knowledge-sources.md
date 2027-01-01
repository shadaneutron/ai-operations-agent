# Knowledge Sources — Vodafone Egypt Public Pages

> **Unofficial portfolio demo.** Wasl Ops is a personal portfolio project. It is
> not affiliated with, endorsed by, or connected to Vodafone Egypt, and it is
> not a Vodafone product or support channel. The knowledge base contains
> excerpts of public policy/support pages from `web.vodafone.com.eg`, kept
> with their source URLs so every answer can cite the original page. Terms
> change; always check the live page for the current version. No Vodafone
> logos or branding assets are used.

## Sources

Snapshot generated 2027-01-01T23:45:06.450029Z (UTC) by
`backend/app/ingest_vodafone.py`; the extracted text lives in
`backend/data/vodafone_sources.json` so seeding works offline.

| Title | Source URL | Language | Fetched (UTC) | SHA-256 (prefix) | Characters |
| --- | --- | --- | --- | --- | ---: |
| E-Shop Terms & Conditions \| فودافون مصر | https://web.vodafone.com.eg/ar/e-shop-terms-conditions | en | 2027-01-01 | `f98bbe91dd03` | 17,455 |
| الشروط والأحكام | https://web.vodafone.com.eg/ar/website-terms-conditions | ar | 2027-01-01 | `86f7f79991fd` | 23,534 |
| كلمنا \| ڤودافون مصر | https://web.vodafone.com.eg/ar/call-us | ar | 2027-01-01 | `9a1e04b86702` | 1,265 |
| Call us \| Vodafone Egypt | https://web.vodafone.com.eg/en/call-us | en | 2027-01-01 | `126c2e4641b8` | 1,452 |
| فودافون كاش | https://web.vodafone.com.eg/ar/vodafone-cash | ar | 2027-01-01 | `364c5d2d3753` | 2,460 |
| رسوم تحويل الاموال | https://web.vodafone.com.eg/ar/money-transfer-fees | ar | 2027-01-01 | `7ebabb91e305` | 384 |
| Home DSL Catalog | https://web.vodafone.com.eg/ar/HomeDSLcatalog | ar | 2027-01-01 | `07e2f2221eb7` | 6,756 |
| مركز خدمة ڤودافون | https://web.vodafone.com.eg/ar/vodafone-service-center | ar | 2027-01-01 | `0bd68cd786ad` | 2,260 |
| فودافون فليكس \| وحدات فليكسات للمكالمات والإنترنت | https://web.vodafone.com.eg//ar/widget/vodafone-flex | ar | 2027-01-01 | `d789930f4d72` | 4,603 |
| إدارة التجوال | https://web.vodafone.com.eg/ar/roamingmanagement | ar | 2027-01-01 | `59e586721eb6` | 2,364 |
| Amazon T&C | https://web.vodafone.com.eg/en/amazon-t-c | en | 2027-01-01 | `1f49ae5f27bc` | 2,546 |
| Google | https://web.vodafone.com.eg/en/google | en | 2027-01-01 | `d3706bb4fdb7` | 12,034 |

Notes on individual sources:

- **E-Shop Terms & Conditions** — the Arabic URL serves the terms body in
  English, including the returns policy (exchange/refund within 5 business
  days of the return request, claims within 14 days of delivery). It is
  recorded as `en` because that is the language of the extracted text.
- **Vodafone Flex** — Vodafone publishes this page under a `/widget/` path
  (with a double slash, as indexed); that exact URL is what was fetched.
- **Home DSL** — includes bundle prices and the terms section (router
  instalments, 14% tax, speed reduced to 256 Kbps after 100% of the bundle
  capacity is used). Vodafone's separate ADSL benefits page references a
  fair-usage policy but does not publish its text.
- **Website Terms & Conditions** — the Arabic page also carries appended
  competition terms further down; they are part of the published page and are
  kept as-is.

## How to refresh

From `backend/`:

```bash
python -m app.ingest_vodafone           # fetch live pages, rewrite the snapshot
python -m app.ingest_vodafone --check   # validate the snapshot offline
```

`--check` verifies document keys, unique slugs, source host, character
counts, and that each `content_hash` matches the stored text. If a page fails
during a refresh, the previous copy of that document is kept and the failure
is recorded in the snapshot's `failures` list; the command exits non-zero.

## Robots and terms

- Only public pages are fetched — no login, no account data, no personal data.
- `https://web.vodafone.com.eg/robots.txt` (redirecting to `/ar/robots.txt`)
  was checked on 2027-01-01: it allows all crawlers
  (`User-agent: *` / `Allow: /`) and explicitly allows several AI crawlers.
  The ingestion script re-fetches and re-checks robots.txt on every run and
  skips any path it disallows.
- Requests are sequential with a delay, carry a User-Agent identifying this
  unofficial portfolio demo, and follow redirects only within
  `web.vodafone.com.eg`. A page that blocks or errors is recorded and left
  alone — no bot-wall bypassing.
- Excerpts are reproduced for demonstration and citation only, with source
  URLs preserved per document (`source_url`, `final_url`, `fetched_at`,
  `content_hash`). This is not a redistribution of Vodafone content as a
  service, and the demo must not be presented as an official channel.
