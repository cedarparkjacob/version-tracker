# Page Version Tracker

Reusable GitHub Action for independent patch-style versions of routes inside a repository.

## What it does

- Tracks routes independently, including nested routes such as `/poke/trial` and `/poke/art`.
- Uses a registry in each consuming repository to map routes to source files.
- Supports shared dependencies: list a shared file in every page that uses it.
- Generates a JSON manifest during the build. It does **not** commit version files, create tags, use a database, or send notifications.
- Does not deploy anything. It only writes the manifest to the output path you choose.

## Version behavior

Each page's version is `v01`, `v02`, `v03`, etc. The number is the count of Git commits in the checked-out history that changed at least one file matching that page's configured paths. A commit touching several files for one page increments that page once. One commit can increment multiple pages if it changes files shared by those pages.

This is a history-derived counter, not a stored counter. It needs no version-bump commit or central database. If you squash several changes into one commit, that counts as one increment.

## 1. Add a registry to the consuming repository

Create `.version-tracker.json` in that repository. Example:

```json
{
  "schema": 1,
  "pages": [
    {
      "id": "poke-home",
      "route": "/poke",
      "paths": ["poke/index.html", "poke/assets/**", "shared/navigation.js"]
    },
    {
      "id": "poke-trial",
      "route": "/poke/trial",
      "paths": ["poke/trial/**", "shared/navigation.js"]
    },
    {
      "id": "poke-art",
      "route": "/poke/art",
      "paths": ["poke/art/**", "shared/navigation.js"]
    }
  ]
}
```

- `id` is a stable, unique key used by the page to look up its version.
- `route` is the public route, beginning with `/`.
- `paths` are repository-relative glob patterns for files that affect that page.
- A shared component must be listed in every page that depends on it.
- Optional `since` is a commit SHA in the repository; if supplied, only commits after it are counted. Without it, the full reachable history is counted.

The registry is deliberately explicit. A URL alone cannot reliably tell the tracker which source files affect a page, especially in single-page apps and nested routes.

## 2. Add the action to the existing deployment workflow

After checking out the consuming repository, add:

```yaml
- uses: actions/checkout@v4
  with:
    fetch-depth: 0

- name: Generate page versions
  uses: cedarparkjacob/version-tracker/.github/actions/track-pages@main
  with:
    config: .version-tracker.json
    output: public/version-tracker/versions.json
```

If the workflow already has an `actions/checkout` step, update it to `fetch-depth: 0` rather than adding a second checkout. Use an output path included in the site's published directory (for example, `public`, `dist`, or the Pages root, depending on that repository).

The action needs Python 3, available on GitHub-hosted Ubuntu runners. It reads Git history and writes one generated JSON file. It does not need a token or write permissions.

## 3. Display a version on a page

For the example output path above:

```js
async function showPageVersion(pageId, elementId = "page-version") {
  try {
    const response = await fetch("/version-tracker/versions.json", { cache: "no-store" });
    if (!response.ok) return;
    const manifest = await response.json();
    const page = manifest.pages?.find(item => item.id === pageId);
    const element = document.getElementById(elementId);
    if (page && element) element.textContent = page.version;
  } catch {
    // Version display is optional; it must not break the page.
  }
}
```

Then call `showPageVersion("poke-trial")` on that route. Use the same stable ID as the registry.

## Example

If a commit changes only files matched by `poke/trial/**`, only `/poke/trial` increments. If a commit changes `shared/navigation.js`, every page that lists that file increments.

## Limitations

- Each repository needs a page registry. The tracker cannot infer all page dependencies from URLs.
- The action counts commits, not individual file edits. Several files changed in one commit still increment a page once.
- Git history must be available in the workflow checkout (`fetch-depth: 0`).
- A new route starts at the number of matching commits in the repository history. To establish a clean starting point for an existing route, set `since` to a known baseline commit.
- Deleting or renaming a page requires updating the registry as part of that change.
- Existing projects should be integrated one at a time after reviewing their folder structure and deployment workflow.

## Files

- `.github/actions/track-pages/action.yml`: reusable composite action.
- `.github/actions/track-pages/track_pages.py`: version calculation.
- `.version-tracker.example.json`: sample route registry.
- `examples/calling-workflow.yml`: workflow example.
