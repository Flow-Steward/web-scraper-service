# Table challenge clearance repair

Goal: complete worker-dependent protection before acquiring paginated tables,
without weakening the worker-free native table transport or changing ordinary jobs.
The user requested autonomous diagnosis, repair and bounded live acceptance (#33).

Design: first reproduce the challenge in a synthetic native browser test. If the
immutable Firefox worker restriction prevents clearance, use one bounded ordinary
BrowserSession with the same proxy, identity variant and RouteBudget. Transfer only
cookies applicable to the original URL, after the auxiliary browser is destroyed.
Refetch the original product through its existing strict native document policy.
Apply this to setup samples and normal table runs. No site-specific URL rules,
new solver allowance, weakened CSP, state-store transfer or unbounded retries.

Alternatives: removing the worker restriction loses the table ownership guarantee;
increasing wait/click limits cannot make a blocked worker execute. Cookie handoff
preserves both protection compatibility and the existing isolation boundary.

- [x] Add a synthetic worker-dependent challenge and observe failure in table mode.
- [x] Implement bounded cookie-only recovery in setup and runtime challenge routes.
- [x] Verify clearance, paginated/open-ended rows, denied destinations, cancellation,
  cleanup and continued worker/POST/private-request restrictions on fixtures.
- [ ] Review the final patch, commit and publish a PR with focused validation.
- [ ] Deploy the exact verified patch to demo without changing held runs or secrets.
- [ ] Capture three bounded supplier examples, replay the candidate mapping, activate
  only after complete coverage, and verify the active mapping on fresh samples.
- [ ] Comment and close #33 only after live acceptance succeeds. Keep private URLs
  and product identifiers outside the public issue. No full crawl or old-run resume.

Verification ledger:
- RED: worker challenge fails in the immutable table browser while ordinary mode
  clears it. The recovery fixture captures eight pages and 120 raw rows.
- Review: four Important findings covered by regression tests: cancellation click
  reservation, proxy-auth pause propagation, parent stopped-host policy, and a
  persistent native privacy verdict across teardown. One fix pass addresses all.
- GREEN: 46 focused recovery/native bridge tests pass, including denied worker
  destinations, cancellation, cookie scoping and runtime challenge routing.
- Native regression batch: 115 passed, 6 skipped; one three-second Camoufox
  deadline failed under concurrent test load and passed when isolated. Two
  service-level click tests initially lacked fixture DNS entries; both pass after
  adding the test script's host aliases to the owned container. Table-source
  contract tests also pass (32).
- Ruling: keep the existing linked worktree and use one disposable test container
  with no demo data mounts. Publish a scoped repair PR; only bounded samples may
  contact the supplier. Public reports omit private supplier/product URLs.

Live follow-up:
- All three bounded product requests now pass protection (HTTP 200). Open-ended
  applicability is complete. Two paginated examples correctly remain incomplete:
  an unrelated consent overlay intercepts the coordinate pager click.
- RED: a synthetic full-screen consent overlay reproduces the same first-page
  action_error. Ruling: extend the repair to this acceptance blocker using only
  the configured read-only pager; do not select consent or unrelated controls.
- Review follow-up: preserve native trusted clicks for unobscured pagers, reject
  controls hidden during policy/pace callbacks, and latch bootstrap bridge
  overload or interrupted privacy RPCs before dispatch. Regression tests first
  fail for each case. DOM activation is restricted to an actually intercepted
  pager; an uncertain native click is never retried.

- GREEN after follow-up: 25 tests pass, including the overlay's eight-page /
  120-row capture, untouched consent controls, trusted native pointer events,
  controls hidden after callbacks, overloaded bridge transport, cancelled
  recovery, scoped cookies and credential pause propagation.

- Ruling after instrumented live evidence: the remaining supplier failure is a
  native pager-click TimeoutError at the fixed three-second action deadline.
  The overlay workaround did not solve it and is removed. Preserve native clicks
  for every table, bound their timeout by ten seconds and the remaining capture
  deadline, and leave genuinely blocked modal controls as incomplete evidence.
- RED: a slow native pointer handler reproduces the same first-page action_error,
  pager_click stage and TimeoutError. No DOM activation or consent choice is needed.

Final settling diagnosis:
- The real Full HD preset fixture advances an edge pager despite the launch-window
  geometry. That hypothesis is ruled out; production identity code is unchanged.
- Bounded debug input proves trusted events reach Next. Native DOM state reaches
  page two with rows and no loader, while network quiescence waits on 17 requests.
  Eight retained URL digests all match lazy img[data-src] references privately.
- RED: filtered lazy images hold Firefox's pending set after a Playwright abort,
  even though a real delayed GET supplies the new rows. Cancel filtered resources
  at the native before-request barrier and remove only that denied request from
  the pending set. Keep privacy/method/destination checks and real GET completion.
