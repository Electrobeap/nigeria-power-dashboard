# AdSense readiness audit: editorial intelligence phase 1

Audit date: 10 December 2026. Baseline: main
`fc207994f155f6d296bd9a87ecb947ebe1685d1a`.

## Scope and decision

This is a repository and isolated-test audit, not AdSense certification or a legal
opinion. No publisher account, Search Console property, consent dashboard, live
environment variables or deployed data was changed. No advertising is activated.
**Owner review is required before publication; ad activation is a separate decision.**

The owner supplied and approved the manuscript and calculator specification on
10 December 2026. The implementation uses that copy, including the proposed
facility pilot, Jirow Technologies Limited attribution and the existing Contact
page for enquiries. The default scenario is exactly 25 kW, 4 hours/day and 26
days/month; the earlier provisional 20 kW / 5-hour scenario was replaced before
commit. No facility findings, participation records or pilot results are invented.
The owner authorized a controlled release on 11 December 2026. The article's
publication and modification dates are 2026-12-11 for that release candidate;
if release is delayed to a different date, update them before publication.
Original ten-article dates are untouched.

## Verified in source and automated checks

| Area | Evidence and finding | Remaining action |
| --- | --- | --- |
| Article indexing | Existing `/articles/<slug>` route is public. Server-rendered body, FAQs, comparison table and example results are readable without JavaScript. One canonical, Article JSON-LD, breadcrumbs, OG and Twitter metadata reuse existing helpers. No scholarly citation metadata is assigned. | After approved deployment, inspect the exact live URL in Search Console and Rich Results Test. Eligible markup does not guarantee indexing or rich results. |
| Sitemap | `services/site_urls.py` derives entries from the article catalogue; the new URL appears exactly once in generated XML. Existing article URLs are unchanged. | Submit/refresh the production sitemap in Search Console and Bing Webmaster Tools; verify canonical host and access from crawlers. |
| Robots | `routes/web.py:robots` permits public content/static files and includes the sitemap. Tests check Googlebot, Bingbot and Mediapartners-Google access to the new article. Private/system disallows remain untouched. | Confirm the deployed response, HTTP headers, CDN/WAF and robots rules seen by external crawlers. Robots permission is not proof of indexing. |
| Original content | The new article provides an explicit worked example, editable calculator, methodology, exclusions, FAQs, contextual links and a pinpoint Ministry reference. Original SVG/WebP/PNG art is local, with descriptive alt text and no external image licensing dependency. | Editorial review of all claims, prose, source fidelity, author attribution and actual publication date. Do not claim a plagiarism audit or AdSense quality approval. |
| Existing educational content | `docs/article-seo-audit.md` records the ten established guides, dates and known source limitations. New tests retain them, permitting the additional article. | Replace broad agency-homepage references with claim-specific documents when reviewing older articles. Generic repeated planning notes merit editorial improvement in a separate change. |
| Mobile/accessibility | The existing responsive article/card layout is retained. The calculator has labels, bounded number inputs, keyboard focus, an announced error/results region, reset control and static no-JS example. Hero dimensions are 16:9; social image is 1200x630. Browser tests cover 320/390/768/1440 widths, theme support and overflow. | Real-device and assistive-technology checks; live third-party behavior and field Core Web Vitals remain external checks. |
| Privacy disclosures | `CONTENT_PAGES["privacy-policy"]` discloses GA4/Clarity, hosting logs, essential account cookies and account records. Existing account-private templates remain separate. | It is not a complete advertising privacy disclosure. Before ads, review Google advertising cookies, vendors, personalisation choices/opt-outs, operator identity, retention/contact rights and any applicable consent obligations. Do not state that a cookie banner alone establishes compliance. |
| Consent controls | Public templates include existing GA4/Clarity partials. No CMP or explicit consent-mode gating was found in the inspected templates/scripts. This phase does not silently change those integrations. | Owner must audit current analytics consent behavior and applicable audience/jurisdiction requirements, then implement/review an appropriate consent solution before ad activation. Google requires a certified CMP integrated with TCF for the applicable EEA/UK/Swiss advertising use cases. |
| Calculator privacy | The calculator uses no API, form submission, URL state, storage or analytics events. Inputs have no submitted names. Copy estimate writes to the clipboard only on explicit action, with a local selectable-text fallback. Calculator/results/fallback are Clarity-masked; existing analytics tags are preserved. | Confirm masking in the real Clarity project and inspect actual analytics network traffic. Controlled tests do not establish third-party compliance. |
| About/contact | Public About, Contact, Privacy and Terms pages exist. About/Contact use `CONTACT_EMAIL`, `RESEARCH_EMAIL`, `ADS_EMAIL`. On 11 December 2026 the live Contact page displayed hello@nigeriapowerdata.com, the domain returned Zoho MX records, and the owner explicitly confirmed this mailbox is active and monitored. | No test email was sent; delivery was not independently tested. Maintain the monitored address and accurate operator details. |
| Ad layout | `partials/ad_placeholder.html` reserves space. The homepage has a bottom placement; articles have title, mid-content and before-related placements. The calculator is not split by an ad. `AD_RENDER_MODE` defaults to placeholder; even the existing adsense mode only supplies an empty mount. | Keep live code absent. Review labels, density, accidental-click risk and responsive sizes with actual creatives before serving ads. Do not add ads between dashboard KPIs/charts. |
| ads.txt | The 11 December verification follow-up adds the owner's exact authorised-seller entry in `static/ads.txt`, served publicly at `/ads.txt` by the existing web blueprint. No existing seller file/route was found; the live URL returned 404 before this change. The complete file is served unchanged so additional reviewed entries are preserved. | Owner approval, merge and Render deployment are still required. Then verify the live root URL returns HTTP 200 and text/plain, and request an AdSense recheck. No claim of Google verification or approval is made. |
| Publisher verification | The owner supplied the genuine AdSense ads.txt snippet for `pub-1320524776998230`. No publisher meta tag, advertising JavaScript or Auto Ads code is added. Existing GA4/Clarity remain untouched. | After deployment, use the ads.txt verification option in AdSense Sites and check the account's reported status. Publisher verification, site review and ad activation are separate decisions; do not enable serving as part of this change. |
| Performance | Article-specific JS/CSS are loaded only for this calculator. There is no new framework or runtime dependency. Local WebP sizes and dimensions, image loading, overflow and layout-shift behavior are regression-tested. Existing static caching/gzip remain unchanged. | Obtain production Lighthouse/PageSpeed and field CrUX/Search Console evidence after approval. No score above 90 or zero field CLS is claimed from this audit. |

## Ads.txt verification follow-up: 11 December 2026

This focused follow-up is based on released main commit
`5e5ccea8a02ce36533cddd36ec61546e37d40d2f`. The owner supplied the following
entry directly from the AdSense dashboard:

```text
google.com, pub-1320524776998230, DIRECT, f08c47fec0942fa0
```

The entry is stored in `grid_monitor/static/ads.txt`, with a trailing newline
and no byte-order mark. The literal `/ads.txt` route serves the complete file
using Flask's existing `send_from_directory` helper, with no authentication,
redirect, template, external request or subscription check. GET returns HTTP 200
and `text/plain; charset=utf-8`; HEAD is supported. The root route uses the
existing short public response cache. The existing robots policy already allows
Google's crawlers to fetch this path; no crawl-policy changes were necessary.
Additional legitimate seller entries can be appended to the file after review;
the route does not filter or rewrite them. No earlier entries were removed.

Seven focused regression cases passed locally, covering anonymous GET/HEAD,
premium gating on/off, exact file contents, preservation of additional entries,
IndexNow route coexistence, crawler access and absence of ad-script injection
on public pages. Python compilation and dependency consistency checks passed.
The new tests pass Ruff checks. The existing `web.py` unused `trend` variable
(F841) also exists on main and is not changed by this follow-up. Full regression
and GitHub Actions outcomes are recorded in the pull request.

This implementation does not activate advertisements, Auto Ads or billing.
It needs no environment variables, database migration or Render configuration
change. The publisher ID is intentionally public, not an API credential.
No production deployment or AdSense account action is performed by this PR.

After owner approval and the normal merge/deployment workflow:

1. Confirm `https://nigeriapowerdata.com/ads.txt` returns HTTP 200, text/plain
   and the exact owner-authorised entry without an authentication challenge.
2. In AdSense Sites, select the site's ads.txt verification option and check for
   updates. Google's crawl/status update is an external check; local tests do
   not establish ownership verification or approval. See the
   [official ads.txt guide](https://support.google.com/adsense/answer/12171612?hl=en).
3. Complete Google's site review and the outstanding privacy/consent work before
   considering ad activation in a separately approved change. Keep Auto Ads off.

## Calculator contract

Owner-approved example assumptions: 25 kW average generator load, 4 hours/day,
26 days/month, NGN 645/kWh diesel and NGN 185/kWh grid.

| Result | Acceptance value |
| --- | --- |
| Monthly backup energy | 2,600 kWh |
| Diesel electricity cost | NGN 1,677,000 |
| Equivalent grid cost | NGN 481,000 |
| Additional monthly cost | NGN 1,196,000 |
| Annualised additional cost | NGN 14,352,000 |

Energy is load x hours x days. Monthly charges are rounded to kobo separately;
their signed difference is multiplied by twelve. The accepted input increments
are tenths of kW, quarter-hours, whole days and hundredths of a naira. Integer
arithmetic for the accepted steps avoids binary rounding errors at half-kobo
boundaries. Limits also keep all intermediate integers below JavaScript's safe
integer bound. Invalid, blank, negative or out-of-range inputs show an error, not
fabricated/clamped results. Zero energy and negative differences are intentional.
The two-bar comparison uses a shared zero-based scale, with empty bars when both
costs are zero or inputs are invalid. Copy estimate includes all assumptions,
results, the benchmark source and unchanged-month disclaimer. It is disabled for
invalid inputs, and stale clipboard status is discarded if the inputs change.

Rates are midpoints calculated from the Ministry's indicative 2026 ranges:
diesel 540-750 and Band A grid 160-210 NGN/kWh. They are not separately published
tariffs or current business quotations. Page 43 labels its energy balance as an
estimate, not an official ECN balance. The comparison mixes source categories
whose cost boundaries may differ. The article does not present them as
like-for-like investment appraisals or claim that a specific customer receives
the grid energy needed to realise the scenario.

The calculation excludes lost sales, stock losses, downtime, equipment damage,
financing and other capital/operating items unless consistently included in the
chosen unit rates. It does not consume NISO observations or paid-service data.

## Evidence and policy references

Reviewed public documents on 10 December 2026:

- [Federal Ministry of Finance, Nigeria Economic Update, 7 December 2026, PDF page 43](https://www.finance.gov.ng/Nigeria%20Economic%20Update_HMFCME_7%20Dec%202026.pdf#page=43).
  The PDF and its page-43 text were accessible. This is a dated source, not proof
  of current customer tariffs or independently verified energy-balance data.
- [Google AdSense required privacy content](https://support.google.com/adsense/answer/1348695?hl=en):
  advertising-cookie/vendor disclosure and user choices require owner review.
- [Google AdSense ads.txt guide](https://support.google.com/adsense/answer/12171612?hl=en):
  use the actual seller details supplied by the publisher account.
- [Google AdSense site management](https://support.google.com/adsense/answer/12131223?hl=en):
  ownership verification and Google's site review are distinct from code readiness.
- [Google publisher consent requirements](https://support.google.com/adsense/answer/13554116?hl=en):
  review the applicable geography and certified-CMP requirements before advertising.
- [Microsoft Clarity masking](https://learn.microsoft.com/en-us/clarity/setup-and-installation/clarity-masking):
  explicit element masking covers calculator content; project behavior still
  requires owner verification.

## Release checklist and validation

### Verification completed on 11 December 2026

The existing implementation at commit
`f21e1fd6b5c4b89311575e752b6676662c11d13e` was recovered unchanged; all 15
changed files were reviewed. The working tree and index were clean. The original
checkout's unrelated dashboard edits were not transferred or overwritten.

Verified GitHub Actions results for that implementation:

| Check | Result | Evidence |
| --- | --- | --- |
| Research publishing and public-content regressions | 284 passed, 1 skipped | [Research validation](https://github.com/Electrobeap/nigeria-power-dashboard/actions/runs/48525453318) |
| Complete suite, SQLite | 284 passed, 1 skipped | [SQLite job](https://github.com/Electrobeap/nigeria-power-dashboard/actions/runs/48525453133/job/149078876988) |
| Complete suite, PostgreSQL | 285 passed | [PostgreSQL job](https://github.com/Electrobeap/nigeria-power-dashboard/actions/runs/48525453133/job/149078877041) |

The SQLite/research skip is the PostgreSQL-only concurrency test; it passes in
the PostgreSQL job. The 16 existing warnings concern Flask-Migrate's deprecated
`get_engine` call, not this editorial change. Existing CI compilation, dependency
consistency, static-analysis and research-record checks passed. Browser tests
cover desktop/tablet/mobile, labels, reset/copy behavior, clipboard denial,
invalid and zero inputs, negative differences, image loading, stable result
dimensions, overflow and console errors. These are controlled tests, not evidence
of live third-party consent behavior, Google indexing or AdSense approval.

The five calculator outputs in the acceptance table above pass with the exact
approved 25 kW / 4-hour / 26-day defaults. The article remains public. Canonical,
Article JSON-LD, social images, internal links, sitemap and crawler permissions
pass regression checks. No implementation failure remains open from these runs.
The external owner checks in this audit remain outstanding.

### Reproducing checks

Run `python -m pytest -q tests/test_energy_cost_article.py tests/test_content_discovery.py tests/test_discovery_browser.py`,
then the complete existing test suite. Run Python compilation, JS syntax checks
and the existing GitHub Actions SQLite/PostgreSQL matrix. Final results and run
links are recorded in the draft PR so pending checks are not represented as passes.

Artwork source is `grid_monitor/static/images/articles/hidden-cost-of-unreliable-electricity-nigeria.svg`.
`node tools/build_energy_cost_artwork.cjs` rebuilds the committed 640/1280 WebP
and 1200x630 PNG derivatives using the optional authoring dependency `sharp`.
It is not required by Flask, Render or CI; no production package was added.

Before merge, complete the owner's controlled-release gates, including enquiry
channel verification and passing final checks. Before ads, complete privacy/consent and publisher verification
work, inspect actual ads.txt and crawl responses, and obtain Google's own review.
No new environment variables, database migrations, subscription changes,
production deployment or automatic merge are part of this phase.
