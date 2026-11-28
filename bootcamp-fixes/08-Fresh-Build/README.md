# Fresh Build

## What this check is

Fresh Build (stage 6) is **advisory** and slow. It uses Docker with no AI. The platform rebuilds the task with no cache and freshly pulled base images (`--no-cache --pull`), then runs one Oracle with every `RUN` step redone. It proves the task still builds today and catches a dependency that no longer installs. Trials in this run are left out of the checksum comparison by design.

## Why it fails

| What the log shows | Likely cause |
|---|---|
| A base image changed or a tag moved | `FROM` is not pinned by digest |
| A package or version cannot be installed | A dependency was removed, or its own dependency is not pinned (transitive pins) |
| A `pip install` pulls a newer, breaking version | Only the top-level package is pinned with `==`; its dependencies float |
| `curl \| sh` bootstrap (rustup, uv, nvm, pnpm, elan) fails or changes | The bootstrap is not pinned to a version |
| A model or dataset download changes | `revision=` is missing on `from_pretrained`, `hf_hub_download`, `snapshot_download` or `load_dataset` |
| GitHub 403 or 429 | Unauthenticated GitHub API calls at build time (60 per hour), or release or raw downloads not pinned |
| Build works but the Oracle fails | The cache hid a missing step: something was installed in an earlier layer that no longer exists |
| `no matching manifest` | The pinned digest is a single-platform manifest, not the multi-arch index |

## How to fix it

1. Build every Dockerfile yourself with no cache: `docker build --no-cache --pull` for `environment/` and for `tests/`.
2. Pin every `FROM` by the **multi-arch index digest** (`docker buildx imagetools inspect image:tag`), in every Dockerfile including `tests/Dockerfile` and helper Dockerfiles. Install the `dockerfile-pin` CLI and run `check-image-digests` so this is really checked.
3. Pin every pip and uv package with `==version`, **and** its dependencies (a lock file or full freeze). Use one lock format per ecosystem.
4. Pin npm and npx installs, `curl | sh` bootstraps, and model or dataset revisions.
5. Do not pin apt versions. Run `apt-get update` first in the same `RUN` step and clean up with `rm -rf /var/lib/apt/lists/*`.
6. Bake packages and data into the image. `solve.sh` must not download, `pip install` or `apt-get install` at run time.
7. Vendor files or pin them with a checksum instead of calling GitHub at build time.

## How it passes

- Both Dockerfiles rebuild with no cache and freshly pulled images.
- One Oracle run still scores 1 on the rebuilt image.

## After the fix, re-check

- Build and Oracle (folders 01 and 02), on both architectures.
- Static Checks `transitive_pins` and `toolchain_pinning` (folder 09).
- `check-image-digests` (folder 05) with `dockerfile-pin` installed.

## When it is not the author's fault

Registry outages, rate limits and DNS errors can break a fresh build. Re-run before changing the task. Because this stage is slow, a platform timeout can also be infrastructure.
