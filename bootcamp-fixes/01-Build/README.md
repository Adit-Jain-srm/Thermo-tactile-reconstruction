# Build

## What this check is

Build is the first gating stage (stage 1, "Validate and Build"). The platform checks the task contract (required files, `task.toml` parses), then builds the task's Docker images: the environment image (`environment/Dockerfile`) and the verifier image (`tests/Dockerfile`). Every build and container run uses one architecture, set by the platform. If the build fails, no later gate (Oracle, Nop, Sufficiency) can run, so this must be fixed first.

## Why it fails

| What the log shows | Likely cause |
| :---- | :---- |
| `pip`, `npm` or `apt` cannot find a package or version | A pinned version no longer exists, or there is a typo |
| Network timeout, DNS error, rate limit, registry 5xx | Temporary network or registry problem (not the author's fault) |
| `exec format error`, `no matching manifest`, `illegal instruction`, or a platform mismatch | Wrong CPU architecture: an x86-only download with no `uname -m` or `TARGETARCH` branch, a single-platform digest instead of the multi-arch index digest, or `FROM --platform=...` |
| `COPY failed: file not found` | The file is missing, misnamed, or excluded by `.dockerignore` |
| Base image not found or pull denied | Wrong tag or digest, or a private image |
| `apt-get` says "unable to locate package" | `apt-get update` is missing in the same `RUN` step, or the index is stale |
| Out of memory, or no space left on device | Build too heavy for the machine |
| Package build errors (compiling C extensions, missing headers) | Missing system libraries |
| A dependency pulls a newer version that breaks | A transitive dependency is not pinned (cad-model, PR #2010) |
| `GLIBC_x not found` | Base image older than glibc 2.36 (use Debian 12 or Ubuntu 24.04) |
| GitHub 403 or 429 at build time | Unauthenticated GitHub API calls (limit is 60 per hour) |
| The task contract fails before any build | A required file is missing, or `task.toml` does not parse (for example `artifacts` placed inside a section) |

## How to fix it

1. Read the build log and find the **first** `ERROR` or the failing `RUN` step. The last line is often only a symptom.
2. Note which Dockerfile failed: `environment/` or `tests/`.
3. Fix the exact cause from the table above.
4. Run `docker build` on both Dockerfiles yourself before resubmitting. Test both architectures: `DOCKER_DEFAULT_PLATFORM=linux/arm64` and `linux/amd64`. The one that is not your machine's runs under emulation and is slower; allow for that.
5. Keep the guide's rules:
   - Pin every base image by the multi-arch **index** digest: `FROM image:tag@sha256:<index digest>` (get it with `docker buildx imagetools inspect image:tag`). This applies to `tests/Dockerfile` and helper Dockerfiles too.
   - No `FROM --platform=...`.
   - `apt-get update` first, do **not** pin apt versions, clean up with `rm -rf /var/lib/apt/lists/*`.
   - Pin pip and uv packages with `==version` and pin their dependencies too (lock file or full freeze). Pin npm, npx, `curl | sh` bootstraps and model or dataset revisions.
   - No compose `volumes:` blocks (named or host) at all.
   - Heredoc Dockerfiles start with `# syntax=docker/dockerfile:1`, canary on line 2.
   - The canary line in every text file.
   - Vendor files or pin them with a checksum instead of calling the GitHub API at build time.
6. Do not hide a failure with `|| true`. That only moves the problem to a later stage.

## How it passes

- Both images build with no error on the platform architecture, and you have also built on the other one.
- The build is repeatable: the same Dockerfile builds again later because images and packages are pinned.
- After the build passes, re-check the later stages. A changed package version can break the solution or the tests.

## After the fix, re-check

- Oracle still scores 1 and Nop still scores 0.
- Fresh Build (folder 08) still passes with no cache.
- The static checks still pass.

## When it is not the author's fault

A timeout, DNS error, rate limit or Docker orchestration message is an infrastructure problem. Re-run the evaluation instead of changing the task. If it keeps failing, report it to the platform team with the log.
