# Compat impact of script-created `SubmitEvent`, `CommandEvent` and `ToggleEvent` with a source in shadow trees (whatwg/html#13351, whatwg/html#10995)

whatwg/html#10995 (Reference Target) and whatwg/html#13351 make UA-fired `command`, `beforetoggle`, `toggle` and `submit` events carry their `source` or `submitter` as the event's internal relatedTarget. DOM dispatch then retargets it per listener, truncates composed paths, and nulls it after dispatch when the event never left a shadow tree. For events that script creates with `new SubmitEvent`, `new CommandEvent` or `new ToggleEvent`, there are two candidate models:

- **(a) Two-branch getter**: the constructor stores the value separately, and the getter returns `retarget(value, currentTarget)` when there's no relatedTarget. `source` already works like this; `submitter` today returns the stored value with no retargeting.
- **(b) Consistent model**: the constructor stores the value as relatedTarget, as `MouseEvent` and `FocusEvent` do, and the getter returns relatedTarget.

They differ only when a shadow tree contains the value or the target:

1. **Skip**: the value is inside the target's own shadow tree. Under (b) the event isn't dispatched at all.
2. **Truncation**: `composed: true`, and the value and target are in the same host's shadow tree. Under (b) the path stops at that shadow root.
3. **Retargeting during dispatch**: listeners outside the value's shadow tree see its host. Same in (a) and (b); new for `submitter`.
4. **Value outside dispatch**: before dispatch, after dispatch, or on re-dispatch. Under (b) it's null after dispatch when the event never left a shadow tree.

## What this research did

1. Checked Chromium's history. Chrome 152<!--lit-->–154<!--lit--> stable shipped what amounts to model (b) for all three events, `submitter` included, both UA-fired and script-created. Chrome 155<!--lit--> reverted the getters, and 156<!--lit--> added a skip-rule exception.
2. Scanned HTTP Archive response bodies (script and HTML, 2026-12-01 crawl) for the three constructors. The scan covered the top-10k sample table (root and secondary pages; denominators 7,042<!--pages.10k.mobile--> mobile and 5,882<!--pages.10k.desktop--> desktop root pages) and the mobile rank = 100000<!--lit--> bucket (35,710<!--pages.r100k.mobile--> root pages).
3. Scanned 3,743<!--npm.packages.scanned--> npm packages (the listed component libraries and polyfills, plus the most popular packages for web-component, form, popover, dialog and polyfill keywords) and Sourcegraph's public code index.
4. Reviewed 19<!--review.all.patterns--> distinct code patterns: all 11<!--review.httparchive.patterns--> HTTP Archive patterns passing a `submitter` or `source`, and the npm and code search patterns that weren't tests, including 2<!--review.ua.patterns--> that read a UA-fired event's `submitter` after dispatch. For each: which tree the value and target are in, whether the event is composed, and when the value is read. Live copies of the HTTP Archive hits were reviewed as code. No pages were loaded in a browser, because no pattern hit a case that a browser run would need to confirm.

## Summary

**No real-world code found hits case 1<!--lit--> or 2<!--lit-->.** In the HTTP Archive scans, 11<!--review.httparchive.patterns--> distinct code patterns construct one of these events with a value. All are `SubmitEvent` except one `CommandEvent`, and none passes a `source` to `ToggleEvent`. In 0<!--review.httparchive.case.hits--> of them does any of cases 1<!--lit-->–4<!--lit--> apply:

- **Same tree.** Custom button components dispatch on their own `closest("form")` with the host as submitter: IKEA's Skapa (also on Qualtrics feedback pages), Bill.com's Tri, Essent's crnt. Others are `form.querySelector` submitters (ni.com, tennis-point.de), Conform's `requestSubmit` fallback with an appended button (pantone.com), or a Crédit Agricole `mds-button` that finds its `CommandEvent` target via `getRootNode().getElementById`.
- **Value detached or equal to the target.** The Flits Shopify store-credit app passes a never-inserted `<button>`. A Shopware checkout plugin passes the form itself. Neither is ever retargeted or nulled. A Shopify Hydrogen storefront builds a `SubmitEvent` with a light-DOM form as submitter and never dispatches it.
- **None composed.** No call passes `composed: true`, so case 2<!--lit--> can't occur.
- **Re-dispatch.** A Shopify theme's `add-multiplier` element re-dispatches one stored `SubmitEvent` on every click. It's all light DOM, so (b)'s post-dispatch value is unchanged.

npm and code search found the same shapes. KoliBri passes the form as its own submitter; UI5, NVIDIA Elements' minimap and Chrome DevTools' `devtools-button` dispatch on a same-tree or outer-tree target. The `command` polyfills (`invokers-polyfill`, kelp) only install their own `CommandEvent` class where the native one lacks `source`, so the change never reaches them.

**Chrome already ran (b) in stable without known site breakage.** From Chrome 152<!--lit--> (stable 2026-08-25) to 154<!--lit-->, Chromium's constructors set relatedTarget from `source`/`submitter`, the getters returned relatedTarget, and there was no skip exception. That covers all four cases, plus nulling `submitter` after dispatch for UA-fired submits (#13351). Chrome 155<!--lit--> (stable 2026-10-06) went back to stored values for the getters, after crbug.com/556160944, a standalone repro of the Reference Target cross-root case. Chrome 156<!--lit--> (stable 2026-10-20) dispatches at the target when the source retargets to it, after crbug.com/559225364, a UA-fired `commandfor` case. Chrome stable still sets relatedTarget in the constructors today, so it ships case 2<!--lit--> truncation for script-created events. I couldn't read those bugs' comments, so I can't rule out site reports filed there. Both reports are repro-shaped, though, and neither involves script-created events.

**`submitter` versus today.** (a) and (b) share case 3<!--lit-->: for a script-created event whose submitter is inside a shadow tree, listeners outside it see the host. No found code passes a submitter from inside a shadow tree to a target outside it. Custom buttons pass their host, which is already what listeners would see. Where (b) goes further than (a) for `submitter` (cases 1<!--lit-->, 2<!--lit--> and nulling after dispatch), nothing found qualifies either.

**The UA-fired change in #13351 is where the reads after dispatch are.** `aspnet-client-validation` cancels the native submit, awaits validation plus a `setTimeout`, and then reads the original event's `submitter` for its name, value and `formaction`. A hydration-replay runtime (`@jasonshimmy/custom-elements-runtime`) clones captured events' `submitter` later too. Both<!--review.ua.patterns--> read null under #13351 only when the form is in a shadow tree, which is rare for these (ASP.NET forms are almost always light DOM). This is what Chromium's `SubmitEventSubmitterReadAfterShadowDispatch` counter measures.

## How much the data can tell

The scans can rule out common patterns, not rare ones. 0<!--review.httparchive.case.hits--> root pages in either slice loaded code that, judged by code review of live copies of the matched scripts, hits case 1<!--lit-->–4<!--lit--> through a script-created event. The upper ends of the exact (Clopper–Pearson) two-sided 95%<!--lit--> intervals are 0.0524<!--bound.10k.mobile.pct-->% of top-10k mobile root pages and 0.0103<!--bound.r100k.mobile.pct-->% of mobile root pages in the rank = 100000<!--lit--> bucket, counting only calls the regex found. That's coarse next to Blink's informal functional-breakage threshold of 0.001%<!--lit--> of page loads. Chrome's six weeks of (b) in stable add weight, but absence of reports is weak evidence.

What the method misses:

- Code that builds the init dictionary elsewhere (`new SubmitEvent(type, init)` with a variable `init`). The review only counted literal `submitter`/`source` keys, apart from re-dispatch of a whole event.
- Calls in pages not crawled: logged-in apps, deep links, secondary pages in the rank slice, and all desktop pages outside the top 10k.
- Code that runs only after interaction, unless its body is fetched at load.
- Whether a component is used inside another component's shadow tree. The review judged the tree from how the code finds the value and target. A same-tree pattern can become case 4<!--lit--> when the whole form sits in a shadow root, as with the Skapa buttons inside a shadow-DOM app.

A scan of every root page in the crawl would read the whole `response_body` column, many times the rank slice's bytes. Use counters would measure the remaining uncertainty more cheaply (see below).

Use counters that would close the gap. Chrome is the natural place, since its constructors already set relatedTarget:

- Script-created `CommandEvent`/`ToggleEvent`/`SubmitEvent` dispatches where the value retargets to the target and the value isn't the target (case 1<!--lit-->, under (b) no dispatch).
- Composed script-created dispatches whose path is truncated by the value (case 2<!--lit-->). Chrome already truncates these, so the counter measures what's shipping.
- `submitter` reads on script-created events where retargeting changes the result, during or after dispatch (case 3<!--lit-->, and case 4<!--lit--> under (a)).
- Reads after dispatch where (b) would return null on a script-created event (case 4<!--lit--> under (b)). Chromium's existing `SubmitEventSubmitterReadAfterShadowDispatch` (6175<!--lit-->) covers this only for UA-fired events. Its chromestatus data starts on 2026-12-10 and is zero so far (as of 2026-12-17), and it won't reach stable until it ships there.

## Conclusions

- **Does (b) carry real compat risk compared with (a)?** None found. No code in the scans, npm or code search dispatches a script-created event at a host with a value from inside its shadow tree, or passes `composed: true` with a value. Chrome shipped (b) in stable for six weeks without a known site report. The risk that remains is unseen code, bounded above.
- **`submitter` under (a) and (b) compared with today.** Both change `submitter` only when the submitter is in a shadow tree the target or listener is outside of, and no found code does that. (b) adds nulling after dispatch when the form is in a shadow tree. No script-created hit reads `submitter` after dispatch: the one re-dispatch is in the light DOM, and the after-dispatch reads found are on UA-fired events (#13351's own change).
- **Measuring what's left.** The counters listed above, especially case 1<!--lit--> and the post-dispatch read for script-created events.

## Scope

- HTTP Archive 2026-12-01 crawl: `httparchive.sample_data.requests_10k` (both clients, root and secondary pages), and `httparchive.crawl.requests` for mobile root pages at rank = 100000<!--lit-->. Script and HTML bodies.
- Denominators: root pages per slice, from `crawl.pages` and `sample_data.pages_10k` ([queries/denominators.csv](queries/denominators.csv)).
- No browser runs, and no Firefox build: no hit reached a case that a build or emulation would need to confirm. Chrome 152<!--lit-->–154<!--lit--> already provide a native run of (b) on the live web.
- Budget: 2.3<!--budget.tib--> TiB approved; 1.95<!--bytes.total.tib--> TiB used.

## 1. HTTP Archive

| | top-10k desktop | top-10k mobile | rank = 100000<!--lit--> bucket, mobile |
|---|---|---|---|
| Root pages | 5,882<!--pages.10k.desktop--> | 7,042<!--pages.10k.mobile--> | 35,710<!--pages.r100k.mobile--> |
| Root pages with any of the three constructors | 55<!--scan.10k.rootpages.desktop--> | 54<!--scan.10k.rootpages.mobile--> | 1,247<!--scan.r100k.rootpages.mobile--> |
| Root pages with `SubmitEvent` + a value | 3<!--scan.10k.SubmitEvent.value.pages.desktop--> | 3<!--scan.10k.SubmitEvent.value.pages.mobile--> | 25<!--scan.r100k.SubmitEvent.value.pages.mobile--> |
| Root pages with `CommandEvent` + source | 0<!--scan.10k.CommandEvent.value.pages.desktop--> | 0<!--scan.10k.CommandEvent.value.pages.mobile--> | 0<!--scan.r100k.CommandEvent.value.pages.mobile--> |
| Root pages with `ToggleEvent` + source | 0<!--scan.10k.ToggleEvent.value.pages.desktop--> | 0<!--scan.10k.ToggleEvent.value.pages.mobile--> | 0<!--scan.r100k.ToggleEvent.value.pages.mobile--> |

The Crédit Agricole `CommandEvent` was on a secondary page, so it isn't in the root-page counts. Of the 31<!--scan.10k.ToggleEvent.bodies--> (top-10k, root and secondary pages) and 175<!--scan.r100k.ToggleEvent.bodies--> (rank bucket) distinct bodies constructing `ToggleEvent`, none passes `source`. The ones in the reviewed snippets re-fire `toggle`/`beforetoggle` with only `oldState`/`newState`, as popover polyfills and components do.

Queries: [queries/scan_10k.sql](queries/scan_10k.sql) → [queries/scan_10k.json](queries/scan_10k.json), [queries/scan_r100k.sql](queries/scan_r100k.sql) → [queries/scan_r100k.json](queries/scan_r100k.json). Each returns matching responses with up to 300<!--snippet.before--> characters before and 500<!--snippet.after--> after each call. [scripts/classify_scan.py](scripts/classify_scan.py) groups the calls by distinct body and flags those passing `submitter`/`source` (`*_calls.json`).

## 2. Code review

[review.csv](review.csv) has one row per pattern: where it was found, which tree the value and target are in, whether the event is composed, when the value is read, and the cases that apply. Live copies of the HTTP Archive hit scripts were fetched as text (not executed) and reviewed as code, cross-checked by a read-only reviewer.

npm: [scripts/npm_scan.py](scripts/npm_scan.py) downloads each package's latest tarball and greps for the constructors. Of 3,743<!--npm.packages.scanned--> packages, 27<!--npm.packages.ctor--> construct one of the events and 11<!--npm.packages.value--> pass a value (regex, before review; some are tests or comments).

Code search: Sourcegraph's public streaming API ([scripts/sg_parse.py](scripts/sg_parse.py), [scripts/extract_ctors.py](scripts/extract_ctors.py)) returned 384<!--sg.matches--> matches in 62<!--sg.repos--> repositories, hitting its shard limits. That left 23<!--sg.calls.value--> calls passing a value outside engine repos, mostly tests. GitHub code search wasn't available (no token in this environment).

## 3. Chromium history

Read at the stable tags in `chromium/chromium` (`third_party/blink/renderer/core/events/command_event.cc`, `toggle_event.cc`, `core/html/forms/submit_event.cc`, `core/dom/events/event_path.cc`):

- **150<!--lit-->**: no relatedTarget for these events.
- **151<!--lit-->**: constructors set relatedTarget behind `ShadowRootReferenceTarget` (experimental).
- **152<!--lit-->–154<!--lit-->**: `ShadowRootReferenceTarget` stable; getters return relatedTarget; dispatch calls `AdjustForRelatedTarget`, which removes the whole path when the source retargets to the target. That's model (b).
- **155<!--lit-->**: getters return the stored value again (`source` retargeted, `submitter` raw): https://chromium-review.googlesource.com/c/chromium/src/+/8353650.
- **156<!--lit--> onward**: `AdjustForReferenceTarget` uses the target as relatedTarget when the source retargets to it: https://chromium-review.googlesource.com/c/chromium/src/+/8392862. Constructors still set relatedTarget, so composed script-created events are truncated.
- **Main**: `SubmitEventSubmitterReadAfterShadowDispatch` counts reads, after dispatch, of a trusted submit event's `submitter` that #13351 would null: https://chromium-review.googlesource.com/c/chromium/src/+/8884036.

## Query bytes

All on the 2026-12-01 crawl, run on 2026-12-17:

| Query | Bytes processed (TiB) |
|---|---|
| scan_10k.sql | 0.125<!--bytes.scan_10k.tib--> |
| scan_r100k.sql | 1.83<!--bytes.scan_r100k.tib--> |
| denominators.sql | 0.0000028<!--bytes.denominators.tib--> |

## Reproduce

This run was done with version 0.47.0 of the [`httparchive` skill](https://github.com/zcorpan-ai/web-platform-skills/blob/main/docs/httparchive.md). The steps below are standalone and rerun the same analysis without the skill.

```sh
bq query --use_legacy_sql=false --format=json --max_rows=10000 "$(cat queries/scan_10k.sql)"     # save as queries/scan_10k.json
bq query --use_legacy_sql=false --format=json --max_rows=10000 "$(cat queries/scan_r100k.sql)"   # save as queries/scan_r100k.json
bq query --use_legacy_sql=false --format=csv "$(cat queries/denominators.sql)"                    # save as queries/denominators.csv
python3 scripts/classify_scan.py queries/scan_10k.json queries/scan_10k_calls.json
python3 scripts/classify_scan.py queries/scan_r100k.json queries/scan_r100k_calls.json
python3 scripts/npm_scan.py code/npm code/npm_hits.jsonl <package...>
python3 scripts/extract_ctors.py code/sg_ctor.jsonl code/files code/sg_calls.jsonl
python3 scripts/record_facts.py
```

`code/` (npm packages, code search results, live copies of hit scripts) isn't committed. Live scripts change, so a rerun's review may differ.

## License

MIT, see [LICENSE](LICENSE), for the scripts, analysis and text written for this research. Content from the crawl and the live web (`queries/`, `crawl/`, screenshots, page snippets) and third-party code (`vendor/`) belongs to its owners and isn't covered.
