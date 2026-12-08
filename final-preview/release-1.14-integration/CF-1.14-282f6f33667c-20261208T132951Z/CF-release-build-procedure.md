# CF-1.14 release candidate build and distribution

Working procedure based on `cofinoa/cf-conventions:release-1.14-integration`. Build sequentially, without parallel Make jobs. Preserve the previous candidate; use a new timestamped directory for each build. FINAL is the rendering mode, not editorial approval.

## 1. Select the source revision

Run in the integration worktree, using the validated build environment (`cf-conventions-docs-test`).

```bash
git switch release-1.14-integration
git pull --ff-only origin release-1.14-integration
git status --short
git log -1 --oneline
```

Stop if the tree is not clean. The source revision previously validated was `282f6f33667cdc75f206bfca85ae20a968697cb7`. Review the selected revision before building. Start at section 1 for every new candidate; this procedure preserves all earlier builds.

## 2. Configure a new build

```bash
SOURCE_DIR=$(pwd -P)
CF_VERSION=1.14
export BUILD_REVISION="$(git rev-parse HEAD)"
CF_REVISION=$(git rev-parse --short=12 HEAD)
export BUILD_TIMESTAMP="$(date -u +%FT%TZ)"
BUILD_ID=$(date -u -d "$BUILD_TIMESTAMP" +%Y%m%dT%H%M%SZ)
CF_RELEASE="CF-${CF_VERSION}-${CF_REVISION}-${BUILD_ID}"

export BUILD_DIR="build/${CF_RELEASE}"
export BUILD_WORK_DIR=".build-work/${CF_RELEASE}"
export MAIN_DOC_BUILD_DIR="$BUILD_DIR"
export CONF_DOC_BUILD_DIR="$BUILD_DIR"
export BUILD_CONFIG_DIR="$BUILD_WORK_DIR/config"
export HTML_DOCINFO_DIR="$BUILD_WORK_DIR/docinfo"
export TESTS_DIR="$BUILD_WORK_DIR/tests"
export LYCHEE_REPORT_FILE="$TESTS_DIR/lychee.md"

export DOC_STATUS=FINAL
export BUILD_CONTEXT=LOCAL
export BUILD_REF="$(git branch --show-current)"
export BUILD_REPOSITORY=https://github.com/cofinoa/cf-conventions.git
export TZ=UTC
unset MAKEFLAGS MFLAGS GNUMAKEFLAGS

export ZENODO_ARTIFACT_DIR="$BUILD_DIR"
export ZENODO_WORK_DIR="$BUILD_WORK_DIR/zenodo"
export ZENODO_URL=https://zenodo.org
export ZENODO_DEPOSIT_ID=24725268

# Create a token with deposit:write permissions at:
# https://zenodo.org/account/settings/applications/
# export ZENODO_ACCESS_TOKEN="<YOUR_ZENODO_ACCESS_TOKEN>"
```

The token is required only for the remote Zenodo steps. Never include a real token in Git, logs, the package or the published website. Do not enable shell tracing or dump the complete environment.

Confirm that `BUILD_DIR` and `BUILD_WORK_DIR` are new; do not clean or overwrite an earlier candidate.

```bash
printf 'Candidate: %s\nBuild directory: %s\nWorking directory: %s\n' \
    "$CF_RELEASE" "$BUILD_DIR" "$BUILD_WORK_DIR"
test ! -e "$BUILD_DIR" && test ! -e "$BUILD_WORK_DIR"
```

Stop if either directory already exists. Select a new timestamp by repeating section 2 before proceeding.

## 3. Capture UTC logs and build provenance

```bash
LOG_DIR="$BUILD_WORK_DIR/logs"
mkdir -p "$LOG_DIR" "$BUILD_WORK_DIR/provenance"

run_logged() (
    set -o pipefail
    local log="$1" rc
    shift
    if "$@" 2>&1 | TZ=UTC awk '{ print strftime("%Y-%m-%dT%H:%M:%SZ"), $0; fflush() }' | tee "$log"; then
        rc=0
    else
        rc=$?
    fi
    printf '%s\n' "$rc" > "${log%.log}.exit-code"
    return "$rc"
)

{
    printf 'CF version: %s\n' "$CF_VERSION"
    printf 'Document status: %s\n' "$DOC_STATUS"
    printf 'Editorial status: pending release editor approval\n'
    printf 'Repository: %s\n' "$BUILD_REPOSITORY"
    printf 'Branch: %s\n' "$BUILD_REF"
    printf 'Revision: %s\n' "$BUILD_REVISION"
    printf 'Build timestamp: %s\n' "$BUILD_TIMESTAMP"
    printf 'Build command: make all (serial)\n\n'
    make --version
    asciidoctor --version
    ruby -S asciidoctor-pdf --version
    ruby --version
    python3 --version
    dot -V 2>&1
    lychee --version
} > "$BUILD_WORK_DIR/provenance/BUILD-INFO.txt"

run_logged "$LOG_DIR/build.log" env -u ZENODO_ACCESS_TOKEN make all &&
run_logged "$LOG_DIR/check-artifacts.log" env -u ZENODO_ACCESS_TOKEN make check-artifacts
```

Stop if either command fails. Log timestamps record when each line is received, not necessarily when a buffered subprocess emitted it. The recorded exit code is the pipeline exit status with `pipefail`, so logging errors also fail the operation.

```bash
git status --short
run_logged "$LOG_DIR/test-links.log" env -u ZENODO_ACCESS_TOKEN \
    make LYCHEE_DISPLAY_OPTS='--mode plain --no-progress' test-links
cat "$LOG_DIR/test-links.exit-code"
cat "$LYCHEE_REPORT_FILE"
```

For public release logs, omit verbose mode. If an existing run used verbose mode, preserve the original log locally and prepare a reduced public copy as described below.

The exit code is the Make command's status, not necessarily the underlying Lychee status. Do not rerun the build solely to change the log verbosity. The full Markdown report is the source of the summary and link failures. Review the report and the four documents visually. The candidate built at 2026-12-08T13:29:51Z (`CF-1.14-282f6f33667c-20261208T132951Z`) had 1480 extracted links, 4 reported redirects and 6 errors (four HTTP 403 responses on bibliographic DOI links and two HTTP 404 responses for the reserved CF-1.14 DOI). Both the build and artifact checks succeeded. Do not assume the new report is identical or claim a clean link-check pass if it is not. Stop if unexpected tracked sources change.

## 4. Package the candidate

Use the candidate just generated and validated in sections 1 to 3. Keep the same shell and environment settings throughout the remaining steps. Do not rebuild after generating the checksums.

Keep the original `BUILD_DIR` limited to the four documents. Use a staging directory with the four documents in `build/`, logs and reports in `tests/`, and provenance files directly beside `index.html`. Publish the candidate directory directly; do not generate or publish a compressed archive or an archive checksum.

```bash
PACKAGE_ROOT="$BUILD_WORK_DIR/package"
PACKAGE_DIR="$PACKAGE_ROOT/$CF_RELEASE"
if [ -e "$PACKAGE_DIR" ]; then
    mv -- "$PACKAGE_DIR" "$PACKAGE_DIR.previous-$(date -u +%Y%m%dT%H%M%SZ)"
fi
mkdir -p "$PACKAGE_DIR"/{build,tests}

cp -- "$BUILD_DIR"/{cf-conventions,conformance}.{html,pdf} "$PACKAGE_DIR/build/"
cp -- "$BUILD_WORK_DIR/provenance/BUILD-INFO.txt" "$PACKAGE_DIR/"
# Set this to the downloaded copy of this procedure.
PROCEDURE_FILE="$HOME/Downloads/CF-release-build-procedure.md"
cp -- "$PROCEDURE_FILE" "$PACKAGE_DIR/CF-release-build-procedure.md"

# Preserve the original logs and report in the private working directory.
cp -- "$LOG_DIR"/{build,check-artifacts,test-links}.exit-code "$PACKAGE_DIR/tests/"
for name in build check-artifacts; do
    sed "s|$SOURCE_DIR/||g" "$LOG_DIR/$name.log" > "$PACKAGE_DIR/tests/$name.log"
done

# Reduce the public log without changing the original test results.
# Retain failures, diagnostics and original timestamps; omit routine results.
awk '
    $2 ~ /^\[(EXCLUDED|OK|SUCCESS|REDIRECTED|[23][0-9][0-9])\]$/ { next }
    { sub(/ \| Followed [0-9]+ redirects?\..*$/, ""); print }
' "$LOG_DIR/test-links.log" > "$PACKAGE_DIR/tests/test-links.log"
{
    printf '\nSummary and errors from the original Lychee report:\n'
    awk '/^## Redirects per input/ { exit } { print }' "$LYCHEE_REPORT_FILE"
} >> "$PACKAGE_DIR/tests/test-links.log"

# Preserve the complete report, including redirects, except transient
# authorization codes in redirect URLs. Keep the unmodified report locally.
sed -E 's/([?&]code=)[^&[:space:]]+/\1[REDACTED]/g' "$LYCHEE_REPORT_FILE" \
    > "$PACKAGE_DIR/tests/lychee.md"

# Keep the raw receipts in the private working directory. They may contain
# local absolute paths. Publish them only if explicitly reviewed.
(
    cd "$PACKAGE_DIR" || exit 1
    sha256sum build/{cf-conventions,conformance}.{html,pdf} > SHA256SUMS
    md5sum build/{cf-conventions,conformance}.{html,pdf} > MD5SUMS
    sha256sum -c SHA256SUMS
)
CHECKSUM_FILE=$(realpath "$PACKAGE_DIR/SHA256SUMS")
(
    cd "$BUILD_DIR" || exit 1
    sed 's|  build/|  |' "$CHECKSUM_FILE" | sha256sum -c -
)
```

Review all public evidence before packaging. The reduced link log is a derived copy, with the summary and errors appended from the original report, not the raw output; the Markdown report preserves the complete result except for the redaction described above. Verify that no embedded data URI payloads, private URLs or credentials remain in the public evidence. The raw logs can contain local paths; replace those paths with a neutral placeholder in the public copies if necessary, keeping the originals in the working directory. Never include authenticated Zenodo snapshots, tokens, full environment dumps or private logs of remote operations. Stop if any checksum fails.

## Create the candidate index

Create only `index.html`, with no Markdown index or Pandoc dependency. Link directly to the four documents and their checksums, build provenance and test results.

```bash
cat > "$PACKAGE_DIR/index.html" <<EOF
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CF-$CF_VERSION final preview</title>
</head>
<body>
<h1>CF-$CF_VERSION final preview</h1>
<p>FINAL document build, pending release editor approval. Not an official release.</p>
<ul>
<li>Source: <a href="https://github.com/cofinoa/cf-conventions/commit/$BUILD_REVISION">$BUILD_REVISION</a></li>
<li>Branch: <a href="https://github.com/cofinoa/cf-conventions/tree/$BUILD_REF">$BUILD_REF</a></li>
<li>Build timestamp (UTC): $BUILD_TIMESTAMP</li>
</ul>
<h2>Documents</h2>
<ul>
<li>CF Conventions: <a href="build/cf-conventions.html">HTML</a> | <a href="build/cf-conventions.pdf">PDF</a></li>
<li>CF Conformance: <a href="build/conformance.html">HTML</a> | <a href="build/conformance.pdf">PDF</a></li>
</ul>
<h2>Document checksums</h2>
<ul>
<li><a href="SHA256SUMS">Document SHA256 checksums</a> | <a href="MD5SUMS">MD5 checksums</a></li>
</ul>
<h2>Build provenance</h2>
<ul>
<li><a href="BUILD-INFO.txt">Build information</a></li>
<li><a href="CF-release-build-procedure.md">Build and distribution procedure</a></li>
</ul>
<h2>Tests and logs</h2>
<ul>
<li><a href="tests/build.log">Build log</a> (<a href="tests/build.exit-code">exit code</a>)</li>
<li><a href="tests/check-artifacts.log">Artifact checks</a> (<a href="tests/check-artifacts.exit-code">exit code</a>)</li>
<li><a href="tests/test-links.log">Link checks</a> (<a href="tests/test-links.exit-code">exit code</a>)</li>
<li><a href="tests/lychee.md">Lychee report</a></li>
</ul>
<p>Public log copies omit routine link results and local absolute build paths. The link-check log includes the summary and errors from the original report. The separate report retains any reported redirects, with transient authorization codes redacted. Raw logs remain in the local working directory.</p>
</body>
</html>
EOF
```

Review the index and ensure that the staging directory contains no obsolete files from previous layouts. Publish the directory directly after successful review.

## 5. Publish the candidate to the official documentation Pages branch

Use `final-preview/release-1.14-integration/<candidate-id>/`. The existing workflow already reserves `final-preview/<ref>/` for FINAL previews. Use a unique nested build ID so a later preview cannot overwrite the candidate. Do not write to `/release/v1.14.0/` or to the root documents until editorial approval. The existing official branch contains `release/v1.12.0/` and `release/v1.13.0/`.

From the source worktree:

```bash
PAGES_REPO=https://github.com/cf-convention/cf-conventions.git
PAGES_PATH="final-preview/$BUILD_REF/$CF_RELEASE"
PAGES_WORKTREE=$(mktemp -d)

git fetch "$PAGES_REPO" refs/heads/gh-pages
git worktree add --detach "$PAGES_WORKTREE" FETCH_HEAD
PAGES_TARGET="$PAGES_WORKTREE/$PAGES_PATH"
```

Check that the target directory does not exist before proceeding. Require a successful fetch and checkout.

```bash
mkdir -p "$PAGES_TARGET"
cp -a "$PACKAGE_DIR/." "$PAGES_TARGET/"
(
    cd "$PAGES_TARGET" || exit 1
    sha256sum -c SHA256SUMS
)

# Rebuild the root catalogue using tree, with the public site URL as base.
(
    cd "$PAGES_WORKTREE" || exit 1
    tree -T 'cf-convention/cf-conventions' --dirsfirst --prune --noreport \
        -I 'index.html|README.md' -H 'https://cfconventions.org/cf-conventions' -o index.html
)

git -C "$PAGES_WORKTREE" add -- "$PAGES_PATH" index.html
git -C "$PAGES_WORKTREE" diff --cached --stat
git -C "$PAGES_WORKTREE" diff --cached --check
```

Check that the generated catalogue links resolve under the public site prefix. Review the staged paths and ensure only the candidate and root catalogue have changed. If `tree` is unavailable or fails, stop and resolve it before committing.

```bash
git -C "$PAGES_WORKTREE" commit -m "Publish CF-$CF_VERSION final preview ($CF_REVISION, $BUILD_ID)"
git -C "$PAGES_WORKTREE" push "$PAGES_REPO" HEAD:refs/heads/gh-pages
```

This is a normal fast-forward push using the user's own Git credentials. Do not force-push. If the branch changes concurrently, inspect and integrate the new remote changes before retrying. If the repository disallows direct pushes, use the repository's approved contribution process instead. Keep the worktree until publication is verified.

## 6. Verify the served files

```bash
PAGES_URL="https://cfconventions.org/cf-conventions/$PAGES_PATH"
printf '%s/index.html\n' "$PAGES_URL"
VERIFY_DIR="$BUILD_WORK_DIR/pages-verification"
mkdir -p "$VERIFY_DIR"
(
    set -e
    cd "$VERIFY_DIR"
    for name in cf-conventions.html cf-conventions.pdf conformance.html conformance.pdf; do
        mkdir -p build
        curl --fail --silent --show-error --location "${PAGES_URL}/build/$name" -o "build/$name"
    done
    sha256sum -c "$CHECKSUM_FILE"
)
```

A successful push is not proof that Pages has deployed. Check the public URL and compare the files once served. Send David, Jonathan and Sadie the specific candidate index URL (`$PAGES_URL/index.html`) after verifying it. A common index for all final previews may be added later; it is not required for this publication. If approved, promote these exact files to the final destinations; do not rebuild them.

## 7. Synchronise the existing Zenodo draft

Run in the source worktree with the same candidate settings, not the `gh-pages` worktree. Only proceed after inspecting the candidate and confirming the manifest is intended for this draft. The token must have `deposit:write` permissions.

```bash
cd "$SOURCE_DIR"
if [ -z "${ZENODO_ACCESS_TOKEN:-}" ]; then
    read -rsp 'Zenodo access token: ' ZENODO_ACCESS_TOKEN
    echo
    export ZENODO_ACCESS_TOKEN
fi
(
    cd "$BUILD_DIR" || exit 1
    sed 's|  build/|  |' "$CHECKSUM_FILE" | sha256sum -c -
)
run_logged "$LOG_DIR/zenodo-prepare.log" make zenodo-prepare
git diff -- zenodo-record.json
run_logged "$LOG_DIR/zenodo-dry-run.log" make ZENODO_DRY_RUN=1 zenodo-record
```

Confirm draft ID `24725268`, DOI `10.5281/zenodo.24725268`, and planned file replacements. If the plan is correct:

```bash
run_logged "$LOG_DIR/zenodo-sync.log" make ZENODO_DRY_RUN=0 zenodo-record
run_logged "$LOG_DIR/zenodo-verify.log" make ZENODO_DRY_RUN=1 zenodo-record
git diff -- zenodo-record.json
```

Expect both PDF files to be `UNCHANGED` on the second run. Zenodo verification uses the API's MD5 and sizes. Keep these authenticated-operation logs private and outside the public package. The draft stays unpublished. Do not commit the changed manifest as final until the release editor has approved the binaries.
