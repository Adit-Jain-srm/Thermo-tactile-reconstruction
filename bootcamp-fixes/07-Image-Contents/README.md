# Image Contents

## What this check is

Image Contents (stage 5) is **advisory** and uses Docker with no AI. After every build it lists what the agent's container really has: files under the working directory and `/app`, `/workspace`, `/data`, `/home`, `/root`, `/srv`, `/opt`, `/mnt`, `/task`; pip, dpkg/apk and global npm packages; and `uname -m`, OS and glibc. The listing runs in the built image with the network off, holds up to 5000 files, and has caches pruned. It also records the full pip freeze in the evidence file.

Sufficiency (folder 06) uses this listing to tell files that never reach the container from files the agent can really see. `README.md` is treated as hidden author notes. A reviewer can re-run the listing with the "List the image again" button without a rebuild.

## Why it fails

| What the listing shows | Likely cause |
|---|---|
| A file the instruction names is not in the listing | A multi-stage Dockerfile copied it only to a build stage the agent never sees, or the `COPY` is missing |
| A rule or format lives only in a file that is not in the listing | The rule is in `README.md`, `solution/`, `tests/` or a build-stage-only file (Sufficiency tag `[invisible]`) |
| A package the task needs is missing | It was installed only in a build stage, or only in `tests/Dockerfile` |
| A package is in the verifier image but not the agent image (or the reverse) | Tool parity problem between `environment/Dockerfile` and `tests/Dockerfile` |
| Output is cut at 5000 files | The environment is very large. Keep the task reviewable (the static checks note a file count over about 80) |
| Unexpected files in the listing | Answers, backups, `.git` folders or copies of `solution/` or `tests/` ended up in the image (also see folder 11) |

## How to fix it

1. Build the environment image and list it yourself: `harbor tasks start-env -p tasks/<task-name> -e docker -a -i`, then look at `/app`, the working directory and the other paths above.
2. Confirm every file the agent needs is in the **final** stage of the image. For a multi-stage Dockerfile, copy files into the last stage.
3. Confirm every file or rule the instruction depends on is either written in `instruction.md` or copied into the final image.
4. Keep the verifier image in step with the agent image: files duplicated between `environment/` and `tests/` must be identical, and the verifier image must not lack tools the agent image installs.
5. Put task data in `environment/data/`. Do not commit files over 100 MB. Bundled third-party data or models need a `THIRD_PARTY_NOTICES` file or a licence section.
6. Do not install test-only tools (pytest, scoring libraries) in the environment image. Bake them into `tests/Dockerfile`.

## How it passes

- Everything the agent needs is in the final image.
- Nothing the tests need is hidden in a build stage.
- Nothing is in the image that should not be (answers, tests, solution).

## After the fix, re-check

- Sufficiency (folder 06): the judge now sees the right files.
- Answer Exposure (folder 11): no answer files in the image.
- Build and Fresh Build (folders 01 and 08).
- Oracle and Nop, if you changed the Dockerfile.

## When it is not the author's fault

If the listing is empty or fails because the container could not start, check the Build log first. A reviewer can re-run the listing without a rebuild.
