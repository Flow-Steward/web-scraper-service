# Contract changes after the first publication

Changes within v1 include new optional fields, optional headers, warning codes
and clarified text. Nullable fields introduced below require consumers to handle unknown values. Newest first. "Extension" says what
the extension (`flowsteward.web-scraper`, which keeps a copy of this
directory) must do.

## 2026-12-04 (service 0.2.2)

- Stored job credentials from earlier service versions must be supplied again.
  `/health` counts affected runs in `secrets_key.undecryptable_jobs`. Use the
  existing Resume inputs to replace credentials for affected runs.
- Firefox waits for refreshed table rows when the pager advances before the
  data arrives. `table_coverage` and optional table failure reporting retain
  their response shapes.
- Browser setup diagnostics may include a bounded denial reason, request scheme,
  policy mode and ownership. These details omit resource URLs and credentials.
- The robots.txt policy below takes effect in 0.2.2. Extension maintainers should
  synchronize `schemas/job_config.schema.json`, including the default for
  `protection.robots_override_allowed`.

## 2026-12-03 (robots.txt operator policy)

- `respect_robots` remains the HTTP setting and defaults to `true`. An explicit
  `respect_robots: false` in run inputs, site settings, or profile defaults is
  allowed when `WSS_ALLOW_ROBOTS_OVERRIDE` is unset or `1`. With an explicit
  `0`, `/v1/config/validate` restores `true` and reports
  `robots_override_not_allowed`. Setup fetches and job execution, including
  resumed jobs, enforce the current operator policy. `/health` reports it in
  `protection.robots_override_allowed`.
- Extension run forms should use a positive opt-in and translate it to the
  existing `respect_robots` HTTP setting. A missing or unchecked opt-in must
  honour robots.txt, including on hosts that submit untouched booleans as false.

## 2026-11-25 (scoped sources and browser tables)

- Job settings add optional `sitemap_source_include` / `sitemap_source_exclude`
  patterns and an explicit `max_sitemap_entries` raw-location budget. The default
  remains 100,000; the service enforces its separate ceiling. Declared roots stay
  readable, while child indexes and leaf sources follow the configured policy.
  Coverage identifies configured source scope and exclusions. Complete committed
  feeding supersedes an earlier limited inspection; inspection diagnostics remain.
- Mappings may opt into `browser_table` HTML sources for settled, in-page numeric
  pagination. Acquisition preserves ordered rows and open bounds under page, row,
  byte, time and action limits. Original product HTML and ordinary variant sources
  retain their behavior; conflicting table/variant overrides are rejected.
- Samples accept explicit `table_sources`; when provided, that exact set replaces
  active table sources. Public samples carry bounded previews, full counts,
  truncation/omission metadata and retention status. Full evidence remains behind
  private references for offline mapping tests and stored-page re-extraction.
  Records and mapping tests expose `table_coverage`. Ordinary optional table
  failures preserve products with null fields and a partial-data warning;
  required fields and genuine security denials retain their stricter behavior.
- Native resource redirects receive private-destination checks, including worker
  requests. Chromium rejects ambiguous raw redirect spellings. Table actions use
  a persistent read-only native binding; Firefox's opt-in dedicated acquisition
  additionally blocks workers from initial document load. Worker-dependent pages
  can remain unsupported; fixture success is not a live completeness guarantee.

Extension: synchronize the additive contracts, retain table warnings and tested
sample identities, and keep mapping tests offline. Any candidate reacquisition
must be explicit and bounded; normal launch forms need no additional controls.

## 2026-11-24 (single-page setup)

- In explicit `sitemap` mode, automatic samples stay within the map candidates.
  Listing controls, linked pages and sibling guessing are not explored; empty
  maps produce no samples. Explicit sample URLs and `single_page` keep precedence.
  `auto` and combined discovery retain link fallback. Extension: no request change.
- `POST /v1/samples` honours `single_page` when no explicit sample `urls` are
  supplied: only `site_url` is considered, `requested_count` is 1, and
  `explanation.discovery.source` is `single_page`. Sitemaps, listing controls
  and sibling-target guessing are skipped; target filters still apply.
  Explicit sample URLs keep precedence. Extension: no request change required.

## 2026-11-21 (discovery and connection reliability)

- Run summaries and completeness reports add `sitemap_discovery` (`complete`,
  `capped`, `cap_reason`, `entries_seen`, `source_files`, and sanitized
  `failed_sources` / `pending_sources` / `refused_sources`). Failed or invalid
  sources and discovery caps produce `outcome=partial`, including zero-record runs.
  `recollect` retries unfinished source cursors together with selected failed
  document URLs in a new linked run. `recollect_of.source_count` is additive;
  `url_count` may be zero for a source-only retry.
- Auto discovery retains its bounded initial source inspection as `sitemap_probe`.
  An inaccessible source or cap remains partial when auto falls back to crawl,
  including default-map outages (ordinary 404/410 remains absent). Probe offsets
  never stand in for committed feeder cursors. A source-only failure can be
  recollected after a healthy crawl.
- Explicit upstream proxy authentication rejection pauses a run in
  `waiting_for_credentials` with one sanitized `proxy_auth_failed` problem.
  Resume applies the approved replacement profile while preserving pending work,
  completed records and existing budgets. An origin login or ordinary timeout
  is not evidence of proxy authentication failure.
- Ordinary HTTP and native browser document redirects now receive destination
  checks before following each hop. Browser networking, cookies and identity
  remain native; this also covers redirects from committed cross-site frames.

Extension: the synchronized run-summary schema accepts the additional coverage
fields. Show partial discovery and the actionable connection problem; never
present an inaccessible inventory as a proven complete empty catalogue.

## 2026-11-21 (bounded setup sitemap preview)

`analysis.sitemap` adds optional `inspection: complete | limited | skipped`.
`found`, `url_count` and `matching_url_count` now also allow `null`: explicit
`crawl`/`url_list` skips enumeration, and an interrupted preview may not establish
whether any sitemap URLs exist. Unknown values must not be displayed as zero/false.
`url_count_capped` also covers the setup file/time budgets and incomplete source reads
(missing, malformed or refused sources); numeric counts with it
are lower bounds. The preview caps are 1,000 URLs, 20 files and 10 seconds.

Extension: synchronize `schemas/analysis.schema.json`; accept nullable found/counts,
show skipped/unknown metadata, and qualify limited counts. Existing complete previews
retain boolean/integer values. Setup work has the documented service overall timeout
and caller lifetime; timeout is `503 service_unavailable` with reason
`setup_deadline_exceeded`.

## 2026-11-14 (unusable answers, page timeout, slow-down, politeness presets, busy sites)

| # | What | Why | Extension |
|---|---|---|---|
| 72 | Unusable 200 answers (README 4.16): empty, truncated, error/maintenance pages, far too small, a target page without its template's marks are retried like a 5xx and end `fetch_failed` "unusable answer: …"; `counters.soft_errors`, `soft_errors_by_reason`; timeline `soft_error`; before a share-triggered repair the triggering pages are fetched once more (`repair_check`, `counters.repairs_avoided`) | Servers under load answer 200 with junk; it counted towards repairs and lost a listing's links | Run page: show `soft_errors` (by reason on hover) and `repairs_avoided`; nothing else required |
| 73 | `page_timeout_seconds` (10–300; job config and site settings) for the HTTP request and the browser navigation of runs, analysis and samples; the automatic slow-down per host (README 4.15): timeline `slowed_down`/`relaxed`, summary `politeness.slowed_hosts` | Slow sites timed out under load; nothing eased off when a site struggled | Site settings: a "Page timeout (s)" number field → `page_timeout_seconds` (empty = from the preset); run page: show the slow-down entries |
| 74 | `politeness`: `gentle` / `normal` (default) / `fast` presets for the delays, concurrency, requests per minute and page timeout; **the defaults change**: 2–5 s, 2 at a time, 30/min, 60 s (before 1–3 s, 4, 60/min); explicit fields win; summary `politeness` {`preset`, `text`} (README 4.15, 12) | Presets | Site settings / run form: a "Politeness" select (Gentle, Normal, Fast) → `politeness`; show `politeness.text` on the run page. Runs that need the old speed set `fast` or explicit values |
| 75 | `when_site_busy`: `skip` (default) / `queue`. With `skip`, `POST /v1/runs` while a run of the same site is queued/running/stopping answers `409 site_busy` (`error.details` {`run_id`, `state`, `started_at`, `created_at`, `site`}, plain `message`) and stores nothing (README 4.13, 11; `error.schema.json`) | A daily schedule piled up runs behind a run longer than a day | `Scrape a site`: treat `409 site_busy` as a skipped start, not a failure — show the `message` ("… this start was skipped.") and end the step as skipped; offer `when_site_busy` (Skip / Queue) in Site settings |

## 2026-11-14 (prices split into tags, decimal marks, sales, machine-readable prices)

| # | What | Why | Extension |
|---|---|---|---|
| 69 | `price` fields read by a `css` text source: a price split into tags is one amount (`24<sup>99</sup>`, `price-whole`/`price-fraction` → 24.99 instead of 2499; `24<small>,99</small>`, `€<span>1.234</span><span>,56</span>`); an ambiguous `1.234`/`1,234` follows the page's decimal mark (`html[lang]`, `og:locale`, currency; else thousands as before); mapping test `fields[].reading_rules` (`mapping_test.schema.json#/$defs/field_result`) names the rule (README 6.1, 6.5) | A plain text read gives 2499; `1.234` means 1234 in `de`/`lt`/`ru` and 1.234 in `en` | Nothing required; the mapping step may show `reading_rules` next to the field |
| 70 | Sales (README 6.5): the price field holds the current price (the struck-through `del`/`s`/`strike`/line-through/`old-price`/`price-old`/`was`/`compare-at` amount and screen-reader copies are left out); records get `regular_price` and `on_sale: true` (`record.schema.json`; CSV columns, 7.5) from the variant's regular price, schema.org `priceSpecification` StrikethroughPrice/ListPrice, or the struck-through amount; samples carry `price_details` (`samples.schema.json`) | WooCommerce renders a sale as `<del>35,00 €</del> <ins>24,00 €</ins>`, so "the first amount" was the old price | Run page / result preview: show both prices (`regular_price` struck through, the price as current, an "on sale" mark). Skill rule: "current price from `ins`, `.special-price`, `.price-new`/`.now`, or JSON-LD `offers.price`; the old price comes from `del`/`.old-price`/`.was`/`compare-at`/JSON-LD `priceSpecification` StrikethroughPrice — the service adds it as `regular_price`, do not map it as `price`" |
| 71 | Mapping test failures `price_mismatch` (the mapped price differs from the machine-readable one by more than 0.011 or 0.1 %; both values and the source in `message`) and `price_is_old_price` (on a sale page the mapped price is the struck-through one) in `templates[].failures[]` and `warnings[]` (`error.schema.json`, README 6.3, 11) | Visible text can be split, stale or the old price; the page usually states the price for programs too | `Build mapping (AI)`: repair on these like on the other failures. Skill rule (decision note): "price: machine-readable source first — `[itemprop=price]` `content`, JSON-LD `offers.price` (or `lowPrice`), `meta property=product:price:amount`, a `data-price` attribute — and the visible price text only as a fallback source" |

## 2026-11-14 (prices, variants and the product-first sample)

| # | What | Why | Extension |
|---|---|---|---|
| 62 | `distilled_html` (README 2, `samples.schema.json`): the product summary first, then the main content, then the rest of the page, each after `<!-- wss:section <name> at <path> -->`; `data-*` values over 400 characters shortened to 160 with `… [N characters cut; parsed in variant_sources[i]]`; `value` and `for` attributes kept | On a typical shop product page the header and mega menu filled the 64 KB budget; the price block and the variation form came after it and the mapping agent never saw them | The mapping agent's skill must say: the sample is not in page order; read the `wss:section` comments, write selectors against `<path>` (the page), and take variant data from `variant_sources[i]`, never from the shortened attribute text |
| 63 | Samples: `price_on_page` (`shown`/`range`/`on_request`/`missing`, `samples.schema.json#/$defs/price_on_page`), read from the product's own content (README 6.5) | The agent and the operator must see whether a page shows a price before judging a `null` | The mapping agent's skill: a sample with `price_on_page` `shown` or `range` needs a price source that fills it; `on_request`/`missing` pages are not mapping failures |
| 64 | `price` transform and type: a range ("24,00 € – 54,00 €", "Price range: 24 € through 54 €") gives its lowest value; only the first amount is read ("24,00 € 35,00 €" → 24, before: 24003500) (README 6.1) | The range block was read as one number or not at all | Nothing |
| 65 | Records (`record.schema.json`): `price_status` (`shown`/`range`/`on_request`/`missing`) on every record of a template with a `price` field, `price_max` with `range`, `currency_from_default: true`; a default currency is replaced by the page's own currency when the page names one, and dropped on a record without a price (README 6.5, 7.1); CSV columns `price_status`, `price_max`, `currency_from_default` (7.5) | A `null` price was ambiguous (price on request vs not read), and "EUR" came from `default_currency` on pages without a price | Run page / result preview: show `price_status` next to the price ("on request", "range up to `price_max`", "not found"); show that a currency came from the default. Downstream steps that compare prices must skip `on_request`/`missing` records instead of treating them as 0 |
| 66 | `POST /v1/mappings/test`: `templates[].failures[]` (`field_error`, also copied to `warnings[]`) with codes `price_not_extracted` and `variants_not_used` (`error.schema.json`); any entry fails the template; samples' results carry `price_on_page`, `price_status` (+ `price_max`, `currency_from_default`), variant items their own `price_status` (README 6.3, 11) | The test passed although the page showed a price and the mapping read none, and although the page carried variant data the mapping ignored | `Build mapping (AI)`: feed `templates[].failures[].message` back to the agent as the repair reason (like a failed required field) and do not activate the mapping while a failure is present. Show the messages to the operator. Unknown codes by the existing rule |
| 68 | During a crawl (README 4.5, 4.6): a page with variant data while the active mapping has no `variants`, or a shown price while the mapping's price is empty (not a price on request), is `incomplete` and stored instead of written with a `null` price; unextracted entries carry `mapping_gaps` (`run_summary.schema.json#/$defs/unextracted_page`) and `last_error` in plain words; 3 such pages (1 at the end of a finished crawl) open a repair (`reason: incomplete`) whose `failures.gaps` counts them by code (`mapping_request.schema.json`) and whose samples list them first; after the activation they are re-extracted. Once no repair can fix them (limits spent, template given up, crawl cut or stopped) they are extracted as they are (timeline `mapping_gaps_accepted`) | A mapping built from simple products extracted later variable products silently as one record with price `null` | `Build mapping (AI)` for a repair: give the agent `failures.gaps` with what to change (`variants_not_used` → add `variants` from the samples' `variant_sources`; `price_not_extracted` → read the product's price block) and run the mapping test before activating. Run page: show `mapping_gaps`/`last_error` for unextracted entries |
| 67 | No service change; rule for the mapping agent's skill (the service does not order a mapping's sources) | `description` took the JSON-LD `WebPage` description (the SEO text) before the product's own description | The mapping agent's skill must say: "For a product's `description`, list the product's own description first (`#tab-description`, `.woocommerce-Tabs-panel--description`, `.product-description`, `[itemprop=description]` inside the product, JSON-LD `Product.description`); use JSON-LD `WebPage`/`WebSite` `description`, `meta name=description` and `og:description` only as the last source, never the first." |

## 2026-11-14 (throughput, path filters)

| # | What | Why | Extension |
|---|---|---|---|
| 60 | Behaviour (README 4.11): every URL with a filter written in its path (`color-…`, `size-…`, `brand-…`, `material-…`, `price-…` segments, `f/<ids>`) counts under one site-wide trap-budget pattern; links that look like target pages are queued first wherever they are in the backlog; "looks like a target" follows the URL shapes of pages that turned out to be targets once there are some | Path filters took most of the requests and kept the run from ending; with a broad `url_patterns` every link looked like a target | Nothing |
| 61 | No contract change: the engine is about three times faster per page (cached canonical URLs, one pass for the link flags, the follower reads the dataset by file name, a smaller in-memory request cache). The politeness defaults are unchanged: `max_requests_per_minute` 60 still caps a run at one page per second unless the site settings raise it | 1 page/s was the `max_requests_per_minute` default, not the engine | The run form's help for `max_requests_per_minute` may say "60 = one page per second; raise it for your own or large sites" |

## 2026-11-14 (links, canonicals, same-site queue, watchdog)

| # | What | Why | Extension |
|---|---|---|---|
| 54 | Link rules before the queue (README 4.11): `scheme`, `messenger_social`, `sensitive_path` (whole segments), `action_params`, `file_extension`, `nofollow`, `facet_params`, `trap_budget`, `dynamic_params`, `canonical`. Job settings `link_rules_off` (array of `job_config.schema.json#/$defs/link_rule`, default `[]`) and `trap_pattern_budget` (integer, default 100, 0 = off); `counters.links_skipped` {rule: count}; `POST /v1/analyze` answers `link_rules` {`rules` [{`name`, `on`, `description`}], `sensitive_segments`, `prefix_words`, `action_params`, `file_extensions`, `schemes`, `messenger_social_hosts`, `facet_params`, `trap_pattern_budget`}; warnings `trap_suspected`, `dynamic_parameter_ignored` (`run_error_code`) | Crawls looped in wishlist/compare/filter/calendar links and loaded login, cart and file links | Site settings: "Links not to skip" (multi-select of the rule names → `link_rules_off`) and "Trap budget" (`trap_pattern_budget`); show `link_rules` from the analysis and `links_skipped` on the run page; warnings by the existing rule |
| 55 | Canonical URL (README 7.3): session and one-time parameters (`sid`, `phpsessid`, `jsessionid`, `form_key`, `uenc`, `___store`, `___from_store` …) and `;jsessionid=` path parameters are dropped | A fresh session id made every page new | Nothing (the extension does not compute canonical URLs); `record_id`s of such pages change once |
| 56 | Duplicates by canonical address (README 4.12): page class `duplicate` (`run_summary.schema.json` `page_class`), records keyed by the declared canonical (`source_url`, `record_id`; the loaded address in `requested_url`), the guard and warning `canonical_ignored`; `link_rules_off: ["canonical"]` turns it off | One product collected once per address | Nothing required; the run page may show `pages_by_class.duplicate` and the completeness sentence names them |
| 57 | One run per site at a time (README 4.13): a queued run waits while another run of its site is `running`/`stopping`; summary `queued_reason` {`code` `same_site_running`/`no_free_slot`, `run_id`, `message`} while queued (also in the `POST /v1/runs` answer) | A weekly run overlapping a long one loaded the site twice | `Scrape a site`'s final message: when the answer is `queued` with `queued_reason`, say its `message` |
| 58 | Stall watchdog (README 4.14): problem code `stalled`, stop reason `stalled`; `GET /health` `timeouts.stall_seconds` (`WSS_STALL_SECONDS`, default 900) | A hung run stayed `running` without a word | Handle problem `stalled` like other problems (message to the operator); show stop reason `stalled` with the explanation; unknown codes by the existing rule |
| 59 | `GET /v1/runs` items (`run_summary.schema.json#/$defs/run_list_item`): `completeness` (`$defs/list_completeness`: `target_pages_found`, `pages_collected`, `records`, `not_collected`, `not_collected_by_reason`, `progress` {`collected`, `expected`, `estimate`, `text`} while not finished) and `queued_reason` while queued; `stop_reason`, `pages_fetched`, `records_extracted` were already there | The Runs page read every run separately (1 + 20 calls, 11 s) | Runs page: one `GET /v1/runs` call; show "M of N" from `completeness.progress.text`, missed from `not_collected` (by reason on hover), the stop reason, and `queued_reason.message` |

## 2026-11-14 (CSV and re-collect)

| # | What | Why | Extension |
|---|---|---|---|
| 50 | CSV beside JSON Lines: every completed run also writes `<site>_<run_id>.csv`; `GET /v1/runs/{id}/result/download?format=csv` (UTF-8 with BOM, `;`, CRLF, one row per record, columns `record_id` … `extracted_at`, `variant.*` when present, `data.<field>`; lists joined ` \| `, objects as JSON text, a leading `'` on text that starts like a formula). Result descriptor (`result_descriptor.schema.json` `service_result`): optional `csv` {`file_name`, `size_bytes`, `sha256`, `download_path`} (`$defs/csv_file`) and, in `GET …/result`, `fetched_at`. `format` other than `jsonl`/`csv` → `422` (README 7.2, 7.5) | The owner opens results in Excel | `Get result` may store the CSV as a second artifact (`csv.download_path`, check `csv.sha256`); show it next to the JSON Lines file. A full CSV download also marks the result fetched (README 16.3) |
| 51 | New `POST /v1/runs/{run_id}/recollect` (`Idempotency-Key` required; body `run_summary.schema.json#/$defs/run_recollect_request` {`profile`, `platform`, `reasons?`}): a new run over the parent's unextracted URLs only (default reasons `fetch_failed`, `blocked`, `incomplete`, `no_template`, `template_failed`, `stopped`), parent's config in `url_list` mode with `key`s kept, its own result. Run summary: `recollect_of` {`run_id`, `reasons`, `url_count`, `by_reason`} on the new run, `recollected_by` [{`run_id`, `state`, `created_at`}] on the parent; the new run's `run_completed` event carries `parent_run_id` (`event.schema.json`). New error codes `run_not_finished` (409), `nothing_to_recollect` (409) (README 4.10, 11) | Collect only the pages a run missed | Run page action "Collect missed pages again" (reasons as checkboxes, default as the service's), sent with the connection's current profile and a new `Idempotency-Key`; link parent and child on the run pages; the `Scraper events` workflow handles the child's `run_completed` like any run (its result is the missed pages only) |
| 52 | Behaviour: a re-collect run has no `comparison`, and `comparison` never picks a re-collect run as the previous run (README 4.9, 4.10) | A re-collect run covers a few pages; comparing counts with it would report a false drop | Nothing |
| 53 | Clean-up and sweeper: a run's CSV goes with its JSON Lines file (README 16.2); the fetch record moved from table `result_fetches` to `file_fetches` (migrated at start-up) | Same retention for both formats | Nothing |

## 2026-11-14 (storage and clean-up)

| # | What | Why | Extension |
|---|---|---|---|
| 46 | New `GET /v1/admin/storage` (`storage.schema.json`): `volume` {`total_bytes`, `free_bytes`, `used_bytes`}, `total_bytes`, `kinds` {`run_working_files`, `result_files`, `samples`, `protection_screenshots`, `database`, `identities`, `other`} with `bytes`, `items`, `oldest_at` and per-kind counts (`active_items`, `orphan_items`, `unfetched_items`, `unfetched_bytes`, `main_bytes`, `wal_bytes`, `shm_bytes`, `reclaimable_bytes`), `runs` {`by_state`, `total`, `active`, `oldest_finished_at`}, `retention` (+ `interval_seconds`), `last_cleanup` {`automatic`, `automatic_with_removals`, `manual`} (README 16.1; tag `admin`) | The service runs in Docker where the user cannot look; its files grow for months | Action `Service storage` (read) and the **Service** page: show volume free/total, bytes per kind, unfetched results, runs by state, retention and the last clean-ups. Re-sync the contract |
| 47 | New `POST /v1/admin/cleanup` (`cleanup.schema.json`, request `$defs/cleanup_request`): parts `run_working_files`/`result_files`/`run_records` {`older_than_days` ≥ 0, `include_unfetched` for the last two}, `samples`/`protection_screenshots` {`older_than_hours` ≥ 0}, `compact_database`; `dry_run` default `true`. Answer: `dry_run`, `time`, `removed` {part: {`items`, `bytes`}}, `kept` {`active_runs`, `unfetched_results`}, `compaction` (`checkpoint`, `vacuum` `done`/`would_run`/`skipped`, `vacuum_skipped_reason`, `database_bytes_before`/`_after`, `wal_bytes_before`, `reclaimable_bytes`, `bytes_freed`) or `null`, `bytes_freed` (README 16.2, 16.4) | Same: "clean now" from the platform; SQLite never shrank after deletes | Action `Clean up service storage`: run the dry run first and show `removed`/`kept`/`bytes_freed`, then apply with the same body and `dry_run: false`. Never send `include_unfetched: true` by default (only on an explicit operator choice). Show `vacuum_skipped_reason` when VACUUM was skipped. Template workflow "Service maintenance" for a weekly schedule |
| 48 | Behaviour: a result counts as fetched when the service sent its last byte in a download answer (or a `304` for its ETag) or the run's `run_completed` event is `handled`; the clean-up keeps unfetched results unless asked (README 7.2, 16.3). A result file removed by the clean-up makes `GET …/result` answer `410 result_expired`; `run_records` makes `GET /v1/runs/{id}` answer `404 run_not_found` | The clean-up must not delete a result before the platform has it | `get_result` already downloads the whole file, which marks it; nothing more. Handle `410`/`404` on old runs on the run pages (already the case) |
| 49 | Behaviour: the automatic sweeper also deletes a finished run's URL list and link backlog rows with its working files, skips runs whose runner is still closing, and records each pass (`last_cleanup.automatic`) | The URL list of a finished run is never read again; the extension needs "last clean-up" | Nothing; may show it |

## 2026-11-14 (crawl scope, images, spec tables, stop on trouble, completeness)

| # | What | Why | Extension |
|---|---|---|---|
| 41 | Crawl scope: job settings `crawl_include` (regex list, default `[]`) and `stay_in_section` (boolean, default `false`) in `job_config.schema.json` (root, not required; `job_settings`); `counters.urls_skipped.scope` (`run_summary.schema.json`); `pattern_invalid` for a `crawl_include` regex that does not compile (README 4.4, 12) | "start from this category and take everything in it" — a crawl started on a category left it through the menu | Run inputs "Where to walk" (`crawl_include`, one pattern per line) and the switch "Stay inside the start page's section" (`stay_in_section`); re-sync the contract; may show `urls_skipped.scope` |
| 42 | Transforms `regex_replace` (`pattern`, `replacement`, `count`), `srcset_largest`, `join` (`separator`) in `mapping.schema.json` (`transform_op`, `transform`); `multiple` fields drop duplicate values (order kept) (README 6.1) | All gallery images, full size instead of thumbnails | The mapping agent's instructions: full size first (zoom link/`data-large_image`/`data-zoom-image`/`data-src`/`srcset` + `srcset_largest`), `regex_replace` on a thumbnail only when nothing else exists, gallery as `multiple: true` (or `join`) |
| 43 | Field type `spec_table` (object name → value; `record.schema.json` `field_value` gains an object of strings) and source kind `spec_table` (`row_selector`, `key_selector`, `value_selector`); `jsonld`/`microdata` `additionalProperty` read as pairs for that type; job settings `ai_choose_fields` (boolean) and `fields_hint` (string ≤ 1000), passed in mapping requests' `instructions` (`job_config`, `mapping_request` schemas; README 6.1, 12) | Specification tables; "let the AI choose the fields" | Run inputs "Let the AI choose the fields" and its hint; the mapping agent reads `instructions.ai_choose_fields`/`fields_hint` and may add fields the samples carry (a spec table as one `spec_table` field); result consumers must accept an object value for such a field |
| 44 | Stop on trouble: `stop_reason` `site_unavailable`; problem codes `site_unavailable`, `sitemap_outdated` (`run_summary.schema.json` `stop_reason`, `problem_code`; events use them); run summary `explanation` `{sentence, advice?}` and `timeline[]` `{at, kind, message}` (README 4.2, 4.9) | Never keep loading a site that is down; say why a run stopped in plain words | Show `explanation.sentence` (and `advice`) on the run page and in the `Scraper events` final message; handle the two new problem codes like the others (unknown codes by the existing rule); show the timeline |
| 45 | Completeness and comparison: run summary `completeness` `{target_pages_found, pages_collected, records, not_collected, not_collected_by_reason, sentence, progress?}` and `comparison` `{run_id, finished_at, target_pages_found, pages_collected, records, not_collected, change, warning?}` (README 4.9) | Tell "the site has fewer products" from "the scraper missed them"; progress M of N | Show `completeness.sentence`, `progress.text` while running, and `comparison.warning` |

## 2026-11-13 (variants and microdata)

| # | What | Why | Extension |
|---|---|---|---|
| 36 | Mapping `variants` block (`mapping.schema.json`: `variants`, `$defs/variant_source`, `$defs/variant_field`; README 6.1): sources `embedded_json` (selector, attribute, path, format), `shop_json` (`shopify` = `/products/<handle>.js`, `woocommerce` = Store API product + variations), `jsonld`/`microdata` (`offers` list, `hasVariant`), tried in order; `price_divisor`, `currency`; per-variant `fields` by `path` (normalised keys or `raw.<path>`) or `option`; defaults by field name | One record per variant (CD/vinyl, US/EU/no sticker, WooCommerce variable products, Shopify variants) | The mapping agent chooses a source from the samples' `variant_sources` (copy `source` as it is) and writes `variants.fields` (option fields by `option`); keep `fields[]` for the page's common values |
| 37 | Records: one per variant, `item_index` = position, optional `record.variant` `{index, count, source, options, id}` (`record.schema.json`); a page without variants stays one record | Same | Show `variant.options` in result previews if wanted; `record_id` stays the upsert key |
| 38 | Samples: `samples[].variant_sources` (source, count, option_names, example, raw_keys) and `samples[].microdata`; `explanation.variant_sources`, `samples_with_variant_sources`; the summary names the variant sources (`samples.schema.json`, README 2) | The agent needs to see which variant data the site has (the distilled HTML drops scripts and attributes) | Pass `variant_sources` (and `microdata`) to the mapping agent with the samples |
| 39 | Mapping test: `samples[].variants` (count, source, source_index, items) and per template `variant_count`, `samples_with_variants`, `variant_sources_used`, `variant_fields` (per-variant fill) (`mapping_test.schema.json`, README 6.3); pass rule unchanged | The agent must see per-variant fill rates | Show variant counts and per-variant fill in the test result; rebuild when a source gives 0 variants on samples that have them |
| 40 | Source kind `microdata` (schema.org `itemprop`), same `schema_type`/`path` rules as `jsonld`; `structured_data` mode allows it; microdata types count as structured data for target pages (README 6.1) | Structured data in microdata | The agent may use `microdata` sources (structured data first, HTML as the fallback; a second source for required fields) |

## 2026-11-13 (host OS round)

| # | What | Why | Extension |
|---|---|---|---|
| 30 | **Default changed:** `browser_os` default `host` (was `windows`) in `job_config.schema.json`; Chromium's fingerprint claims the host OS too (README 2, 12) | On a managed challenge of a test site only the host-OS (Linux) identity passed; every Windows claim on the Linux host failed after the click, with exact or noisy canvas | Help text of the `browser_os` run input: "host (default) = the server's own OS; windows/macos only for tests"; default `host` |
| 31 | The route's wait step lasts up to 30 s by default (was 15 s; still ends as soon as the challenge clears) (README 4.7) | The challenge cleared itself after 29–30 s | Nothing; a step budget of at least 2 × (30 s wait + 15 s click) + launch per protected host is enough |
| 32 | `POST /v1/samples`: optional `explanation` (`samples.schema.json`: `summary`, `discovery`, `counts`, `groups`, `pages`, `seconds`, `hints`, `guess`); the "found N of M target pages" warning carries the summary; one INFO log line per analysis/samples call (README 2) | 224 s and 245 s, then only "No target page could be sampled" | Show `explanation.summary` (and the first `hints[].message`) in the `Fetch samples` step's error instead of the bare "No target page could be sampled"; may show `pages` in a details view |
| 33 | Sample candidates (behaviour): links and sitemap URLs grouped by URL shape, one per shape first (content and small groups first), a shape dropped after 2 pages without a sample, a productive shape sampled on, query variants never sampled; `auto` with a category start URL samples the category's links before the sitemap; a host that answered HTTP with a challenge is loaded only in the cleared browser tab; `explanation.discovery.start_page` and per-page `status`, `selector_found`, `links`, `shape`; outcome `start` (README 2) | A test category page has 2186 hrefs, 1028 menu categories first and 12 products late; samples walked the menu | Show the new fields if a details view exists; nothing required |
| 34 | Jobs (behaviour): crawled links queued targets first (url_include / mapping patterns / shapes already found to be targets), then content one per shape, then menu links, then variants (was: the first 2000 hrefs in document order); one browser context per crawl session (README 2) | A job from the same category fetched info pages and categories and no product; a cleared session was challenged again every few pages | Nothing |
| 35 | Run summary `errors[]`: new code `page_fetch_failed` (severity `warning`) for every page that ends `fetch_failed`, with the URL and the reason (`run_summary.schema.json` `run_error_code`); a page that has not finished loading (about:blank, Firefox's "Loading <url>" title, a navigation in progress) is waited for (at most 20 s) before the protection route judges it, and fails as "did not finish loading" instead of counting as a challenge; the click step looks for the widget once more after the page has loaded (README 4.7) | A still-loading page ended `blocked` (wait timed out, click `frame_not_found`) and a `fetch_failed` page had nothing in `errors[]` | Show `page_fetch_failed` entries like other errors (severity warning); unknown codes are handled by the existing rule |

## 2026-11-13 (Camoufox OS/canvas and visitor round)

| # | What | Why | Extension |
|---|---|---|---|
| 25 | Job settings `browser_os` (`windows` default, `macos`, `linux`, `host`) and `canvas_noise` (`auto` default, `off`, `on`) in `job_config.schema.json` (root, not required: absent = default; `job_settings` layer; `$defs/browser_os`, `$defs/canvas_noise`); README 2 and 12. Camoufox only, every context (analysis, samples, jobs, report); both are part of the identity key | Camoufox 0.5 answers every canvas/WebGL readback of a Windows identity on the Linux image with random data | Re-sync the contract (the `validate` answer's merged config now carries both keys); offer both as run inputs (enums as listed, defaults `windows` / `auto`) |
| 26 | `protection_trace[].environment`: `browser_os`, `canvas_noise`, `canvas_readback`, `webgl_readback` (`exact` / `noise` / `unavailable`, measured once per identity on a blank page before navigation) | Make the canvas state of every attempt visible | Nothing; may show them next to the trace |
| 27 | Analysis/samples load every URL at most once (HTTP and browser) and keep one tab: after a pass the tab goes on like a visitor (`delay_min_seconds`..`delay_max_seconds` between navigations, `Referer` = previous page of the host) (README 2) | The start page passed with a click, then the same URL was loaded again in the same call and challenged again | Nothing |
| 28 | A host challenged again after a pass in the same call gets the route once more; optional `protection_trace[].passed_earlier` `{url, step}`; the `protection_not_passed` message then says "the host had passed a challenge earlier in this call (<step>) and was challenged again" | Same run | Nothing; the message is shown as before |
| 29 | Message wording: counts are singular/plural correct — "(1 page skipped)", "(4 pages skipped)" (was "(N skipped)"), "filled on 0 of 1 matched sample", "found 0 of 1 target page" | Clearer messages | If the extension parses nothing (it should not), nothing |

## 2026-11-13 (stop-on-trouble and identity round)

| # | What | Why | Extension |
|---|---|---|---|
| 20 | New warning code `protection_not_passed` (`error.schema.json` enum, README 11) in `POST /v1/analyze` and `POST /v1/samples` `warnings[]`; samples: optional `stopped` object `{reason: "protection_not_passed", host, url, skipped_urls}` (`samples.schema.json`, example `post_samples.response.stopped.json`). Within one call the protection route runs at most once per host; after a failure samples fetch nothing more of that host and answer at once, analysis reads robots.txt/sitemaps of it over plain HTTP only (README 2) | Samples ran the full route on 9 more URLs of a host that had already failed (282 s), the platform step timed out and the operator saw a timeout instead of the reason | Show the `protection_not_passed` message to the operator; when `stopped` is present, stop the step with that message instead of waiting or retrying (unknown codes are handled by the existing rule) |
| 21 | Optional `protection_trace[].environment.preset_id` (`analysis.schema.json`), also in a job's `protection.traces[]`; one browser identity (preset, fonts, voices) per proxy account+tier and exit IP, persisted on the volume, shared by analysis, samples, jobs and the report script; the exit's locale is now the country's main official language every time (it was drawn at random by share of speakers: `ru-LV`, `en-DE`) (README 2) | One sticky exit IP showed an NVIDIA GPU in analysis and an AMD GPU in samples | Nothing; may show the id next to the trace |
| 22 | `POST /v1/mappings/test`: optional `templates[].empty_fields` and `warnings[]` with the new code `fields_never_filled` (`mapping_test.schema.json`, README 6.3, 11). The pass rule is unchanged | A mapping "passed" while price, currency and part number were empty on 4 of 4 samples (only `title` required) | Show the warning in the mapping test result and the AI step's summary; treat it as a reason to rebuild or to ask the operator |
| 23 | `target_pages_guessed`: the guessed group is the leaf-page group with the most product signals (price-like text, add-to-cart/quantity control, product microdata/OpenGraph tags, gallery), else the largest; the message names the signals (README 11) | On a shop the guess picked portfolio / about-us / blog pages | Nothing (message text only) |
| 24 | **Behaviour change:** with `target_page_selector` set, a crawled or sitemap page without it is `not_target` even when a template matches it by `match.url_patterns`; pages from `urls` are exempt; samples apply the same gate to discovered pages (README 4.5) | An active mapping whose URL patterns also match blog/about pages ignored the operator's selector | Nothing |

## 2026-11-13 (protection trace round)

| # | What | Why | Extension |
|---|---|---|---|
| 19 | Optional `protection_trace[].environment` (`exit`: the exit IP's place given to the browser; `browser_view`: timezone, languages, platform, WebGL, screen/window as the page sees them); README text on the environment following the exit IP | A managed challenge failed after an accepted click; the environment (UTC, default locale vs a Latvian exit IP) is the main suspect and must be visible | Nothing; may show it |
| 18 | Optional `protection_trace` in `POST /v1/analyze` and `POST /v1/samples` answers and `protection.traces` (first 5) in the run summary (`analysis.schema.json#/$defs/protection_trace`); with `debug: true` a screenshot per trace, `GET /v1/screenshots/{id}` (PNG, ≤ 4 MiB, samples retention); error code `screenshot_not_found` | Nothing in an answer showed whether the proxy was used, which steps ran or what the page looked like on a protected site | Nothing required; the run page and the analysis/samples step may show the trace and offer the screenshot (with the service token) |

## 2026-11-13 (protected-site round)

| # | What | Why | Extension |
|---|---|---|---|
| 16 | **Removed before the first release:** provider `storm_proxies` from `connection_profile.schema.json` `proxy_provider`. A profile that still carries it is refused at validation (`invalid_value`; the message names `generic` as the replacement) | Decision: the provider did not work | Remove it from the form (done in parallel); offer `generic` |
| 17 | `POST /v1/analyze` / `POST /v1/samples` run the job's protection route (wait → click → solver, per the config's flags and the service's permissions) in one browser session per request; `passed_at_step` can now be `click` or `solver` there (README 2) | A protected site never reached a job because analysis and samples stopped at the interstitial | Nothing; pass `challenge_click`/`use_solver` from `Site settings` to analysis and samples as to the run |

## 2026-11-13 (service review round)

| # | What | Why | Extension |
|---|---|---|---|
| 1 | Webhook header `X-Scraper-Body-Signature: sha256=<hex HMAC-SHA256(secret, raw body)>` on every delivery (README 8.5, 9; `openapi.yaml` webhook parameters; vector `examples/webhook_body_signature.vector.json`). `X-Scraper-Signature`, `X-Scraper-Timestamp`, `Idempotency-Key` unchanged | The platform's timestamped signed-webhook mode cannot be stored in the current platform release; its older body-only mode can verify this header | Configure the trigger for the body-only mode if the timestamped one cannot be saved (header `X-Scraper-Body-Signature`, prefix `sha256=`, hex); copy the vector file |
| 2 | `max_records` is exact (README 4.8, 4.5, decision 20): admission control, surplus records dropped deterministically (first N by `record_id`), new optional `counters.records_dropped_over_limit` | A trial "scrape 10 products" must return exactly 10 records | Nothing; may show `records_dropped_over_limit` (absent = 0) |
| 3 | `url_include` filters what is extracted, not what is crawled (README 4.4): crawled pages outside it are `not_target`; sitemap entries are still filtered before fetching; a crawled page matching it without a template is a target candidate | With an include pattern for product URLs the crawl never reached products linked only from listings (books.toscrape.com) | Nothing (same field); the `Site settings` help text may say "pages to extract" |
| 4 | Outcome-neutral unextracted entries (README 4.2, 4.5): sitemap URLs refused by robots.txt or the private rule no longer make the outcome `partial`; never-fetched URLs after `max_records`/`max_pages` are not listed; a stopped queued `url_list` job lists its URLs `stopped` | A limit or a site's robots.txt is not a failure of the run | Nothing |
| 5 | New optional `protection.tier_escalations`; hard blocks stay out of `challenges_met`/`passed_by_step`/`failed` (README 4.7) | The pass-rate report must count challenges only | Nothing; the run page may show `tier_escalations` (absent = 0) |
| 6 | Route order clarified: wait → next proxy tier → click → solver; hard block → next tier at once; session retirement and lifetime (README 4.7) | The free wait first; a clearance cookie is never replayed from another exit IP | Nothing |
| 7 | Block rule judged per host (README 4.6) | Tiers are kept per host (`www.` and port included) | Nothing |
| 8 | `mapping_request.instructions.max_refinements` (optional; schema + examples) | A repair during a crawl must use the run's value, not the default 2 | Read it in `Build mapping (AI)` for repairs; absent = 2 |
| 9 | Result file name: `:` of a site key with a port is written `-` (README 7.1) | The schema pattern has no `:` | Nothing |
| 10 | `listSites` lists `validation_failed` in `x-error-codes`; README 1 says a `limit` outside 1–200 is `422` | The service already answered so | Nothing |
| 11 | `platform.loop_position` without a numeric index: send `null`, keep the position in the `Idempotency-Key` (README 5) | The pattern accepts numeric positions only | Already does so; nothing |
| 12 | Unknown `event_type` (README 1): the schema lists this version's types; a client validating against an older copy routes an unknown type like `problem` | Text and schema seemed to contradict | Already does so; nothing |
| 13 | Private-address rule spelled out (README 1): every special range, unresolvable hosts refused, robots.txt/sitemaps/echo URL included, browser requests and final URLs checked; webhook URLs exempt (`WSS_WEBHOOK_ALLOW_PRIVATE`, default on) | The self-hosted platform is reachable only on a private Docker address | Nothing |
| 14 | Delivery after an outage keeps the schedule's spacing; parked `signing_secret_unavailable` events revive when the service starts with the right key (README 8.5) | Reliability | Nothing |
| 15 | New warning code `target_pages_guessed` in `POST /v1/samples` `warnings[]` (`error.schema.json` enum, README 11) | Samples for a site without structured data and without hints are guessed by URL shape | Show the warning's message to the operator; an unknown code is handled by the existing rule |
