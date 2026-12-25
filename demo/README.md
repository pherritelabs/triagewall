# Interactive browser demo

Open `index.html` from disk or serve this directory with a static host.
The file works at a subpath. Fragment links such as
`#/triage/5000?model=llm` survive reloads without server routing.

The demo shows a synthetic 24-hour snapshot. Try the SSH investigation on
Overview, search for `203.0.113.42` or `bastion`, and follow related records.
Clear search and choose **Filters → Policy** to inspect the monitoring rules.
Behavioral signals show independent deviations. Integrity describes the
production classifier's controls.

## Boundaries

- All alerts, timestamps, operational metrics, reviews, confidence values and
  model explanations are simulated. Reloading reanchors the day to the current time.
- The demo never loads an environment file, operator database, sensor log or model.
  There is no configuration screen or feedback submission.
- The browser blocks network connections through the file's content security
  policy. GitHub and documentation links leave the demo when selected.
- Search runs against the complete in-memory snapshot. Production storage,
  authentication, inference, polling and retention are outside this preview.

## Rebuild and verify

From the repository root with Python 3.10+ and Node.js 20+:

```sh
python3 scripts/build_demo.py
python3 scripts/build_demo.py --check
node --test tests/test_static_demo.js
```

The builder packages the console's HTML, CSS, logo and JavaScript with
`data.js`, `routes.js` and `demo.css`. Edit the sources, regenerate the file
and commit it alongside changes. CI checks that the artifact matches its sources.
No package installation or running service is required.

## Static hosting

Publish **only the generated index.html** as a static HTML document. Keep it
separate from the operator dashboard and any production API. Serve as
`text/html; charset=utf-8` with no analytics injection or script rewriting.
The inline script is authorized by its exact SHA-256 digest. If your host
adds a stricter policy, verify that the script is allowed before announcing the URL.

For a local HTTP preview run `python3 -m http.server 8765 --bind 127.0.0.1 --directory demo`
and open [the preview](http://127.0.0.1:8765/). Check that navigation and
reloading a detail work and that the Network panel shows no API calls.
