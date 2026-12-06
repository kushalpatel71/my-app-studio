# App Studio decisions

The durable agreement between learner and AI. Update only agreed decisions and
actual evidence; pending is a valid state. Keep explanations/help in
[LEARNING.md](LEARNING.md), not a second copy here.

## Current stage

- **Current feature:** APP-003.
- **Status:** APP-003 implemented and checked locally. Learner prediction, test interpretation, CLI promotion/demotion observations and Keep reason are recorded. Approved implementation committed/pushed; PR #6 is open. Latest-revision CI, learner PR/CI review and separate merge approval remain pending.
- **Next step:** Verify check/windows CI on the latest PR #6 revision and present the results for learner review. Separate merge approval remains required.
- **Implementation marker:** `implemented_through` is 3, advanced only after the full cumulative APP-003 check passed; the default full check then passed.

This repository owns application code. Server/proxy changes and production
deployment are outside these three local-development lessons. Prepared helpers
are reusable foundations, not evidence that unfinished routes are implemented.

## APP-001 · Branded homepage

**Scope:** make the neutral FastAPI homepage express one chosen identity with
a simple original SVG mark, coherent copy, navigation and shared style tokens.
Keep account actions honest about their unfinished state.

| Decision | Agreement |
|---|---|
| Visitor and concrete use situation | Car enthusiasts exploring build photos and comparing modification details for inspiration. |
| Reused IS117 brand, or name / promise / primary archetype | New brand: Car Builders Place.com. Promise: “Explore the builds. Discover what’s under the hood.” Primary archetype: Creator (AI suggestion adopted by learner). |
| One visible choice and visitor benefit | Photos beside labeled modification details so visitors can compare customization and find ideas for their own cars. |
| Own issue / branch / PR | [Issue #1](https://github.com/kushalpatel71/my-app-studio/issues/1); `feature/app-001-car-builders-place`; [PR #2](https://github.com/kushalpatel71/my-app-studio/pull/2), merged. |

**Approved revised scope (learner request):** keep the branded homepage and featured previews;
add a separate Car Builds index, one static detail page per sample build and a
simple About page, using the existing FastAPI/template structure. Navbar links
must navigate to Home, Car Builds and About. Keep the charcoal/lime identity,
original SVG, responsive shared styles, credited photos and sample labels.
Accounts, uploads and car-build databases remain outside scope.

**Acceptance-test compatibility, inspected before implementation:**
`contracts/test_homepage.py` checks the saved brand and rendered homepage identity.
The prepared `test_current_lesson_browser_journey` additionally requires the
hero's primary `.button` to target a same-page fragment and bring it into view.
Changing Next Step to `/builds` would fail that browser assertion. Preserve
Next Step → `#builds` on Home, including keyboard focus and the three previews
required by our existing regression check. Add a distinct View All Builds link
to `/builds`; navbar links and View Details links use actual page URLs.
No instructor contract or existing assertion will be removed or weakened.

**Revised implementation spec (authorized by the learner's revision request):**
- Home `/`: retain hero/logo/tagline, Next Step and three featured previews; add View All Builds; move the longer purpose explanation to About.
- Car Builds `/builds`: render all three static sample builds with credited photos, model names, modification summaries and working View Details links. Images/model names also open their corresponding detail page.
- Build Details `/builds/skyline`, `/builds/miata`, `/builds/bmw`: show each build's existing representative photo, example specification overview and all four modification categories. Clearly distinguish illustrative concepts from verified pictured-car specifications; return 404 for an unknown slug.
- About `/about`: explain the enthusiast/Creator purpose and current static sample status without invented claims.
- Reuse the shared template, static brand data and responsive CSS. Use Home, Car Builds and About links with current-page indication, unique page titles/headings and keyboard focus styles.
- Add tests for real navigation, all details pages, direct requests, unknown builds, photo loading and narrow layouts. Preserve existing tests. Rerun full APP-001 and default checks at marker 1; do not advance to APP-002.

**Keep when:** the agreed identity is visible and usable at desktop/narrow widths;
full foundation + APP-001 checks pass; AI review and the learner's actual check
interpretation/browser observation/keep reason are recorded; reviewed evidence
and verified GitHub state are linked below.

## APP-002 · Signup, login and logout

**Scope:** add browser forms and REST behavior for member signup, login, a private
dashboard and logout backed by SQLite. Reuse the prepared password/JWT/CSRF/session
helpers; keep data local. New accounts cannot choose their role.

| Decision | Agreement |
|---|---|
| Expected public/private behavior and account flow | Member signup → login → private dashboard showing own username/member role → POST logout. Anonymous/expired/revoked dashboard requests redirect to login; private API returns 401. Preserve all public showcase pages and charcoal/lime styling. |
| Valid and rejected cases to demonstrate | Valid signup/login/logout; normalized duplicate username; invalid credentials/role injection; wrong password; throttling; missing/invalid CSRF; expired session; replay after logout. Use prepared helpers and local SQLite only. |
| Own issue / branch / PR | [Issue #3](https://github.com/kushalpatel71/my-app-studio/issues/3); `feature/app-002-member-accounts`; [PR #4](https://github.com/kushalpatel71/my-app-studio/pull/4), merged. |

**Approved plan:** implement HTML `/signup`, `/login`, `/dashboard`, POST `/logout`,
and JSON `/api/csrf`, `/api/signup`, `/api/login`, `/api/me`, `/api/logout` over the
same prepared security services. Reuse Argon2id, signed expiring JWT/HttpOnly cookies,
CSRF rotation, validation and persistent throttles. Passwords never repopulate forms;
recoverable errors retain only validated usernames. No admin features, uploads,
recovery, verification or deployment. Preserve Next Step → homepage gallery and all
showcase links. The earlier custom signup-404 regression becomes stage-aware
(404 before APP-002, 200 at APP-002); instructor contracts remain untouched.

**Keep when:** the agreed forms/API work; duplicate/invalid signup and wrong
credentials are rejected; passwords are hashed; authentication uses validated,
expiring JWTs with protected cookies and CSRF; private requests require a live
session and logout revokes it. Full cumulative checks, AI review, actual learner
contributions and GitHub state are recorded. This is not a production-security certification.

### APP-002 actual local implementation and checks

**Keep decision recorded:** the learner tested signup, login, private dashboard and
logout and chose Keep because the flow works as expected, old-session access is
prevented in the tested case, and the pages match the charcoal/lime design on
smaller screens. The learner approved summary accuracy/publication and commit/push/PR on 2026-11-03; separate merge approval is required.
[Actual issue #3](https://github.com/kushalpatel71/my-app-studio/issues/3) and
local branch `feature/app-002-member-accounts` are recorded. [PR #4](https://github.com/kushalpatel71/my-app-studio/pull/4) is open with `Closes #3`;
[implementation commit dac6f6d](https://github.com/kushalpatel71/my-app-studio/commit/dac6f6dc6ce0f8e4a1972271a7ea50bba2766c2f) is pushed.
Both required CI jobs must be verified on the final revision after this
documentation-only link update; latest results will be recorded in Issue #3 and
presented to the learner before merge.

- [Account routes](app/features/accounts.py) serve HTML GET/POST `/signup`, `/login`, private GET `/dashboard`, POST `/logout`, and JSON `/api/csrf`, `/api/signup`, `/api/login`, `/api/me`, `/api/logout`. They call the existing password, CSRF, throttle, JWT and revocation helpers; [security helpers](app/security.py), [schemas](app/schemas.py) and database helpers were not rewritten. Private API output uses `PublicUser` and excludes hashes/session identifiers.
- [Signup](app/templates/signup.html), [Login](app/templates/login.html) and [Dashboard](app/templates/dashboard.html) reuse the [shared base](app/templates/base.html), SVG, charcoal/lime tokens and [responsive CSS](app/static/site.css). The dashboard renders own username/role and a protected logout form. Form errors never refill passwords; wrong-login/duplicate errors retain a validated username. Current account availability copy is reflected in About/Car Builds; build uploads remain unavailable.
- Home still uses Next Step → `#builds`, View All Builds and the existing public navbar links. Signup/Login or Dashboard links are added according to the current session. All existing car pages/data remain; `app/features/roles.py` stays unfinished. No DigitalOcean changes, uploads, password recovery or email verification.
- `python3 studio.py check --lesson APP-002` exited 0 with Black/Pylint, 108 foundation/request tests, 14 cumulative contracts and 9 actual Chromium cases. Only then was the marker advanced to 2; `python3 studio.py check` passed the same full set. No required contract was removed or weakened. Existing custom signup availability expectation is stage-aware (404 before accounts, 200 after accounts), preserving all other gallery checks.
- New [request tests](tests/test_account_routes.py) verify actual API/dashboard denial for expired JWTs and expired server sessions, per-member private identity, no-store responses and HTML logout CSRF rejection without unintended logout. [Browser tests](tests/browser/test_browser.py) include the prepared wrong-login/logout-replay journey, the full public showcase and new keyboard account journeys at 1440/390px.
- One named actual result: `.venv/bin/python -m pytest -q contracts/test_accounts.py::test_logout_revokes_a_copied_token_and_get_does_not_log_out -v` exited 0, **1 passed**. Its request sequence logs in, saves a test session cookie, confirms GET logout does not log out, POSTs a valid-CSRF logout, then sends the saved cookie to `/api/me`; expectation and actual result are 401. Learner interpreted this result as checking server-side session revocation and denying access with the old cookie, rather than only removing the browser cookie.
- AI reviewed desktop/mobile screenshots of Signup, Login and Dashboard using a temporary isolated database and throwaway accounts. At 1440/390/320px, those pages had no horizontal overflow or browser script errors; revisiting Dashboard after logout redirected to login. This is AI evidence, separate from the learner's browser observation. The learner's live server returned Signup/Login 200 and anonymous Dashboard 303 → `/login`.
- The existing FastAPI/httpx deprecation warning remains non-blocking. Local check receipt is ignored at `runtime/check-APP-002.json`; private SQLite/keys/environments are ignored. No raw session/cookie/password values enter this record. Publication is authorized after learner summary approval. Learner test interpretation and finished-flow browser observations are recorded. The learner reports the expected redirects, successful signup/login, correct private account details, denied dashboard access after logout and responsive layouts. Learner chose Keep because the tested account flow works as expected, logout prevents old-session access, and the pages match the automotive design on smaller screens. The learner approved the summary before publication. PR #4 merged with learner approval at e4f07535a1e18382a97f2aeda40183d3a3362dab; Issue #3 completed, both main jobs passed and local main/status were verified before APP-003.

## APP-003 · Server-enforced roles

**Scope:** enforce a small member/admin boundary in the API and browser. Assign
roles only through the trusted local terminal command; use current server-side
permissions, including for an existing session after a role change.

| Visitor | Homepage | Member area | Admin area/API |
|---|---|---|---|
| Anonymous | Allowed | Login required | Login required |
| Member | Allowed | Allowed | Forbidden |
| Admin | Allowed | Allowed | Allowed |

| Decision | Agreement |
|---|---|
| Intended admin-only result | Learner wants members to retain their private dashboard but be denied `/admin` and `/api/admin`; only current admins may access them. Minimal admin-access confirmation page and JSON response, approved by the learner before implementation. |
| Actual allowed/denied request evidence | AI isolated tests: anonymous page 303 → login / API 401; member page/API 403; admin page/API 200; demotion page/API 403 again with the same session. Learner interpreted the same-session role-change test; learner observed successful CLI promotion and admin page/API access without logging out; learner also reported successful CLI demotion, admin-page denial/API 403 and continued dashboard access with member role without another login. |
| Own issue / branch / PR | [Issue #5](https://github.com/kushalpatel71/my-app-studio/issues/5); `feature/app-003-server-roles`; [PR #6](https://github.com/kushalpatel71/my-app-studio/pull/6), open. |

**Approved short plan:** add GET `/admin` and
`/api/admin` using the prepared current-database permission helper. Anonymous
HTML requests redirect to login and API requests return 401; members receive 403;
admins receive 200. Show an Admin navbar link only for admins, while enforcing
permissions on every request. Keep signup member-only and role changes restricted
to the trusted local terminal command. Check promotion/demotion against an existing
session and preserve every showcase/account feature. Use a minimal admin-access
confirmation, with no public user-management or role-editing feature. Run full
cumulative APP-003 checks, then advance the marker to 3 only after passing and
rerun the default full check. No DigitalOcean changes.

**Keep when:** a direct request cannot bypass the role boundary, role changes
take effect as specified, new signup remains member-only, and full cumulative
checks plus AI review pass. Link the learner's actual interpretation/observation,
reviewed record and verified GitHub result. Hidden navigation alone is insufficient.

### APP-003 actual local implementation and checks

**Keep decision recorded:** the learner tested promotion/demotion and chose Keep
because members cannot access admin resources, promotion grants access without
another login, demotion removes access while preserving the member dashboard,
and the server enforces permissions beyond hidden navigation. Existing showcase
and authentication features remain working in the cumulative checks.
[Actual Issue #5](https://github.com/kushalpatel71/my-app-studio/issues/5) and local
branch `feature/app-003-server-roles` are recorded. [PR #6](https://github.com/kushalpatel71/my-app-studio/pull/6) is open with `Closes #5`;
[implementation commit 4be8cf5](https://github.com/kushalpatel71/my-app-studio/commit/4be8cf5c4c3189efdb5a01456aef570b83506041) is pushed.
Verify both CI jobs on the final revision after this documentation-only update;
latest results will be recorded in Issue #5 and shown before merge. The learner approved summary accuracy/publication and commit/push/PR on 2026-11-03; no merge
without a separate learner decision.

- [Role routes](app/features/roles.py) add GET `/admin` and `/api/admin` over the unchanged prepared `security.require_admin` helper, which authenticates the current live session and reads the current database role. API responses filter identity through `PublicUser`; no session identifier/hash/token is returned. Anonymous HTML redirects to login, authenticated members receive a real 403 response and admin-only content is not rendered.
- [Administration](app/templates/admin.html) and [member denial](app/templates/admin_denied.html) reuse the existing charcoal/lime layouts. [Shared navigation](app/templates/base.html) shows Admin only for the current admin role, with a current-page indication. Public showcase and all account routes are preserved. No public role mutation endpoint or management feature was added; new signup remains member-only and the trusted CLI is unchanged.
- `python3 studio.py check --lesson APP-003` and, after advancing marker 2 → 3, `python3 studio.py check` both exited 0: Black/Pylint, **110 foundation/request tests, 18 cumulative contracts, 11 actual Chromium cases**. An initial browser failure required the heading “Administration”; the implementation heading was corrected without changing the prepared assertion. Instructor contracts and pre-existing browser assertions remain intact.
- [New request tests](tests/test_admin_routes.py) verify public-identity-only admin API output/no-store and denial of replayed admin cookies after logout. [Browser tests](tests/browser/test_browser.py) preserve prior showcase/account checks and add live browser CLI promotion/demotion at 1440/390px, verifying the page/API statuses, unchanged session cookie, navigation, no overflow and continued member dashboard access after demotion.
- Named actual result: `.venv/bin/python -m pytest -q contracts/test_roles.py::test_trusted_role_change_applies_to_the_existing_session -v` exited 0, **1 passed**. Within the same login session, changing the test member to admin allows page/API 200; changing back to member denies page/API with 403. Learner interpreted this result as catching stale role checks, especially admin access retained after demotion, and showing updated server permissions in the tested case.
- AI visual review used isolated temporary data and the actual trusted `studio.py user role ... --role admin/member` command. At 1440/390/320px, anonymous API returned 401, member page/API 403, admin page/API 200, and demoted member page/API 403 with the same cookie. There was no horizontal overflow or script error. Desktop/mobile screenshots of both admin and denial pages were reviewed. These are AI observations, not the learner’s role-change/browser evidence. The live learner server separately returned anonymous `/admin` 303 → `/login` and `/api/admin` 401.
- AI did not change the learner’s account role. The learner personally ran the trusted CLI promotion and reported successful role update plus admin page/API access without logging out. The learner then personally ran CLI demotion and reported the successful update, `/admin` denial, `/api/admin` 403 and continued member dashboard access, all without logging out. The test interpretation is recorded. Local receipt is ignored at `runtime/check-APP-003.json`. The existing FastAPI/httpx warning remains non-blocking. Implementation published in PR #6 after learner summary approval; no DigitalOcean changes. Learner interpretation is recorded; promotion observation is recorded; demotion observation is also recorded; The learner chose Keep because server checks deny member admin access, promotion/demotion affect the existing session, and normal member features remain available. The learner approved summary accuracy/publication before commit/push; PR #6 is open; latest-revision CI and separate merge approval remain pending.

## Evidence

Link actual files/checks and the student's own issues/PRs. No fabricated URLs,
customer research or claims that a timestamp proves learning.

| Feature | Files / own issue / PR | Actual checks and learner observations | Kept / GitHub state |
|---|---|---|---|
| APP-001 | [Issue #1](https://github.com/kushalpatel71/my-app-studio/issues/1); `feature/app-001-car-builders-place`; static showcase router, templates, brand data, shared CSS/SVG/photos and route/browser tests. [PR #2](https://github.com/kushalpatel71/my-app-studio/pull/2), merged. | Revised full explicit/default checks: Black/Pylint, 104 foundation/route tests, 2 homepage contracts, 7 Chromium cases passed. Learner interpretation recorded; learner inspected all six revised pages, preferred actual page navigation/detail pages and reported responsive adjustment in a narrower window. | Learner requested separate pages before Keep; revised implementation checked locally. Learner chose Keep: separate pages make navigation, comparison and finding modification details easier. Learner approved the summary and Keep workflow; committed/pushed and PR #2 opened. Merged with learner approval at `fedd07c97d5f48481aaf74354adf7201d72a92f9`; Issue #1 completed; main check/windows passed. Local main updated and APP-001 status ready for instructor review. |
| APP-002 | [Issue #3](https://github.com/kushalpatel71/my-app-studio/issues/3); `feature/app-002-member-accounts`; account routes, Signup/Login/Dashboard templates, shared styles/navigation and request/browser tests. PR pending. | 2026-11-03: full explicit APP-002 check passed; marker set to 2; default full check passed. Black/Pylint, 108 foundation/request tests, 14 cumulative contracts and 9 Chromium cases. Learner prediction, logout-replay interpretation and actual browser observations recorded: anonymous redirect, signup/login success, own username/member role, login required after logout, and responsive layout. Learner chose Keep with a reason and approved summary accuracy/publication. | Implementation committed/pushed; [PR #4](https://github.com/kushalpatel71/my-app-studio/pull/4) is open. Learner browser review and Keep completed; summary approved before commit/push. PR/CI and separate merge approval pending. |
| APP-003 | [Issue #5](https://github.com/kushalpatel71/my-app-studio/issues/5); `feature/app-003-server-roles`; role routes, Admin/403 templates, shared nav and request/browser tests; PR pending. | 2026-11-03: full explicit/default checks passed; marker is 3. Black/Pylint, 110 foundation/request tests, 18 cumulative contracts and 11 Chromium cases. Actual AI allow/deny/live-session CLI evidence above. | Implementation committed/pushed; [PR #6](https://github.com/kushalpatel71/my-app-studio/pull/6) is open. Learner Check/Keep completed with actual evidence; summary approved before commit/push. PR/CI and separate merge approval pending. |

### APP-001 local implementation and check evidence

**Recorded Keep decision:** the learner wants to keep the multi-page version because
Home, Car Builds, individual Build Details and About make the site easier to
navigate and help enthusiasts compare modifications without one long scroll.
The learner approved summary accuracy/publication and authorized commit/push/PR on
2026-11-02, then reviewed PR/CI and explicitly approved the merge.

**Implementation and test links:** [static routes](app/showcase.py),
[brand and sample data](app/brand.json), [Home](app/templates/home.html),
[Car Builds](app/templates/builds.html), [Build Details](app/templates/build_detail.html),
[About](app/templates/about.html), [shared base](app/templates/base.html),
[shared cards](app/templates/_build_cards.html), [styles](app/static/site.css),
[original SVG](app/static/logo.svg), [photo credits](app/static/photos/credits.json),
[route tests](tests/test_showcase.py), [Chromium tests](tests/browser/test_browser.py),
[unchanged homepage contracts](contracts/test_homepage.py),
[CI workflow](.github/workflows/check.yml),
[actual issue](https://github.com/kushalpatel71/my-app-studio/issues/1).
**GitHub evidence:** [PR #2](https://github.com/kushalpatel71/my-app-studio/pull/2) (merged, `Closes #1`),
[implementation commit `9ecd9f6`](https://github.com/kushalpatel71/my-app-studio/commit/9ecd9f6c65f2a1230dcdddce17c9fd4f4b7135aa),
[implementation CI run](https://github.com/kushalpatel71/my-app-studio/actions/runs/41519046897) — `check` and `windows` both completed successfully.
Linux CI passed 104 foundation/route tests, 2 contracts and 7 Chromium cases.
Windows CI passed 102 foundation/route tests, 2 contracts and 7 Chromium cases,
with 2 existing POSIX-only tests skipped by their platform markers.
Final PR revision check/windows passed in [run 41519511095](https://github.com/kushalpatel71/my-app-studio/actions/runs/41519511095).
[Merge commit fedd07c](https://github.com/kushalpatel71/my-app-studio/commit/fedd07c97d5f48481aaf74354adf7201d72a92f9)
and [main CI run 41520303801](https://github.com/kushalpatel71/my-app-studio/actions/runs/41520303801) were verified;
both main jobs passed, Issue #1 closed as completed, and clean local main matched the merge.
APP-001 status reported evidence ready for instructor review; the repository remained public.

- The earlier single-page version passed Black/Pylint, 98 foundation tests, 2 contracts and 5 Chromium cases. The learner interpreted its Next Step check and reviewed that version, then explicitly requested separate pages before commit/push.
- Revised implementation: `app/showcase.py` adds `/builds`, `/builds/{slug}` and `/about`; `app/main.py` registers the router. Static data remains in `app/brand.json`, including clearly labeled concept specifications. No car-build database, authentication or upload feature was added.
- Shared `base.html`, `_build_cards.html`, `home.html`, `builds.html`, `build_detail.html` and `about.html` render Home, the build index, all three details pages and About. Car images/model names and View Details link to detail URLs. Navbar links are actual page URLs with current-page indication. Next Step remains `#builds`; View All Builds opens `/builds`.
- `app/static/logo.svg` remains the original car/garage/bolt mark. Shared CSS preserves the charcoal/lime palette, visible focus, reduced-motion handling and responsive layouts. Three local JPEGs and `app/static/photos/credits.json` retain photographer/source/license links. Each details page uses the corresponding existing representative photo; no additional photo angles or measured performance claims are invented.
- Revised checks on 2026-11-02: `python3 studio.py check --lesson APP-001` and `python3 studio.py check` both exited 0: Black, Pylint, **104 foundation/route tests, 2 homepage contracts and 7 actual Chromium cases**. Marker remains 1. Existing FastAPI/httpx deprecation warning did not fail either run.
- Instructor contracts and existing browser assertions are unchanged. `tests/test_showcase.py` adds direct public/detail-route checks and unknown-build 404 cases. The added `test_separate_showcase_page_navigation` checks real links at 1440/390px, each detail page, keyboard Enter on View Details, loaded photos, modification content, Back to Car Builds, About/Home navigation, no overflow and preserved Next Step. The earlier gallery/focus test still runs at 1440/768/390px.
- AI browser review: all six live pages returned 200 with loaded photos, no horizontal overflow at 1440/390/320px, and no browser script errors. Desktop/narrow screenshots were inspected for the gallery, detail, About and revised Home layouts; detail specifications/modifications stack on narrow screens. These are AI observations. The learner separately reported checking all six pages, easier Home/Car Builds/About navigation, working detail-page buttons, responsive adjustment in a narrower window and a preference for this multi-page version.
- Learner approved summary publication; implementation commit and both implementation CI jobs are verified above. Final PR/main CI and the learner-approved merge were verified. Local full-check receipt is ignored at `runtime/check-APP-001.json`. Credentials, keys, environments and local SQLite files remain outside tracked changes.

The instructor's reference branches show possible implementations. They do not
establish this repository's completion or the learner's own reasoning.

## Final Product — dedicated Group Content System article

Owner-requested scope: add public `/portfolio/projects/group-content-system`, titled “Physics Study-Guide Content System — Evidence-First Learning”, to the existing portfolio; keep all three final articles easy to find and retain Car Builders/RAG/accounts/roles. Reuse existing Jinja/design patterns, with an11-section evidence-backed case study, real archived public screenshot, inspectable source/publication workflow, honest retrieval/test/peer/contribution limits and prominent Read group case study navigation. [Issue18](https://github.com/kushalpatel71/my-app-studio/issues/18).

Group documentation pin dcde4e19bc1a447f54529f6c20bedf41e5938019; deployed group app ae9a52eac54e83a0139c080a97e05d131dc0e1d2. Group runtime/repository/deployment are frozen and not edited. NASA source revision1, guide8/version4, author Kushal and reviewer/publisher Shiv are recorded facts; no new personal execution or human observations are invented. Codex assists article implementation/automated checks under Kushal’s direction. LEARNING excerpts and prior lesson evidence are unchanged.

Implementation is local only until actual checks, owner manual merge and separate explicit personal-service deployment authorization. No group-member reviews requested unless mandatory repository policy requires them. Production new-article URL remains404 at baseline; existing two articles, portfolio/RAG/home/login return200, anonymous dashboard303/admin API401 in the read-only baseline. No provider request, production account/database write or server change performed. New article regression results and actual CI/PR links will be recorded after execution; archived group92/4/27/19 and25HTTP/10 hosted checks are not new portfolio test runs.

Actual new portfolio checks: `python3 studio.py check` passed Black/Pylint,166 request cases (6 optional real-RAG skipped),18 cumulative contracts and34 real Chromium cases. The initial full run’s3 duplicate-heading browser failures and corrected rerun are retained in [article check evidence](docs/portfolio/group-content-system-evidence/checks.json). New article-specific6 request cases and5 browser cases are included. Nine local links,20 pinned group paths and7 public HTTPS targets passed; source screenshot and mobile/desktop renders inspected by Codex. Existing RAG/account boundaries were exercised locally; no new production generation/account action was run. Student personal browser observations are not invented or newly recorded in LEARNING.

The actual implementation PR and CI are recorded in [Issue18](https://github.com/kushalpatel71/my-app-studio/issues/18) after creation. Owner manual merge and separate explicit deployment authorization remain required. The article’s final stable URL is `https://carbuilders.192.81.212.73.sslip.io/portfolio/projects/group-content-system`; it is not deployed by these local results.
