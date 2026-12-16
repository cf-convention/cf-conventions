# Release procedure for a new version of CF


## Update the revision history in file **history.adoc**

  - Check that the history is up to date. Every non-trivial issue or merged pull request without an issue should be referenced.
  - Replace the line _`=== Working version (most recent first)`_ with the line `=== Version <VN> (<DATE>)`, substituting `<VN>` with the release version and `<DATE>` with the current date (e.g. `Version 1.12 (04 December 2024)`).


## Update the release metadata in file **version.adoc**

- Update the `version` attribute to the new version.
- Set `release-date-iso` to the canonical release date.
- Update the `doi` attribute with the pre-reserved DOI for the new version.
- Make sure the local `zenodo-record.json` identifies the intended draft and DOI before preparing local release metadata.

## Create the new documents

Go to your fork of https://github.com/cf-convention/cf-conventions and create the new documents:
```
cd ~/cf-conventions
make clean
make DOC_STATUS=FINAL all
make check-artifacts
```

Review the generated documents before publication. Keep the reviewed PDF files unchanged for website publication and the Zenodo deposit.


## Copy the new documents to the website repository

Go to your fork of https://github.com/cf-convention/cf-convention.github.io, create a new branch from "main", copy the new documents into this branch and submit the changes as a pull request back to https://github.com/cf-convention/cf-convention.github.io. The following is an example of how this may be done, but other git formulations are possible:

```
# In the following, substitute <VN> for the release version

cd ~/cf-convention.github.io

git checkout main

# Make sure "main" is up to date
git pull upstream main

# Create new branch
git checkout -b new-documents-for-<VN>

# Copy the new files
mkdir -p Data/cf-conventions/cf-conventions-<VN>

cp ~/cf-conventions/build/cf-conventions.html ~/cf-convention.github.io/Data/cf-conventions/cf-conventions-<VN>/cf-conventions.html

cp ~/cf-conventions/build/cf-conventions.pdf ~/cf-convention.github.io/Data/cf-conventions/cf-conventions-<VN>/cf-conventions.pdf

cp ~/cf-conventions/build/conformance.html ~/cf-convention.github.io/Data/cf-documents/requirements-recommendations/conformance-<VN>.html

cp ~/cf-conventions/build/conformance.pdf ~/cf-convention.github.io/Data/cf-documents/requirements-recommendations/conformance-<VN>.pdf

# Commit the new files and push them to your fork's remote repository
git add ~/cf-convention.github.io/Data/cf-conventions/cf-conventions-<VN>/cf-conventions.html \
        ~/cf-convention.github.io/Data/cf-conventions/cf-conventions-<VN>/cf-conventions.pdf \
        ~/cf-convention.github.io/Data/cf-documents/requirements-recommendations/conformance-<VN>.html \
        ~/cf-convention.github.io/Data/cf-documents/requirements-recommendations/conformance-<VN>.pdf

git commit -a -m "New files for version <VN>"
git push origin HEAD

# Now create the pull request, and merge it into ~/cf-convention.github.io
```


## Update version number related content on the website

- In file **conventions.md**
  - Add a new HTML entry for the new versions of the conventions documents
  - Increment the draft version of the conventions documents.
  - Remove the "latest released version" text from the previous latest release.
  - Add a new HTML entry for the new versions of the conformance document
  - Increment the draft version of the conformance documents to next version after the release.

- In file **faq.md**
  - Update CF version numbers to the release version.

- In file **index.md**
  - Update CF version numbers to the release version.

- In file **software.md**
  - Update CF version numbers to the release version.


## Create a new GitHub release

- Go to https://github.com/cf-convention/cf-conventions/releases

- Follow the instructions at https://docs.github.com/en/repositories/releasing-projects-on-github/automatically-generated-release-notes, with the following details:

  - "Choose a tag" for the new version on the "main" branch: The tag should be called `v<VN>.0`, substituting `<VN>` with the release version (e.g. `v1.12.0`).
  - Set the release title to `CF-<VN>`, substituting `<VN>` with the release version (e.g. `CF-1.12`).
  - Click "Generate release notes". This will automatically generate a description of the release.
  - Edit the description to remove the list of contributors.
  - Select "Set as the latest release".
  - Select "Publish release".


## Update file **CITATION.cff**

- Update the _version:_ field with the new version.
- Update the _doi:_ field with the pre-reserved DOI.
- Review the author metadata generated from `authors.adoc`.


## Update the Zenodo deposit

From the CF Conventions repository, with the reviewed PDFs in `build/`:

~~~bash
make zenodo-prepare
~~~

Review the updated `zenodo-record.json`, including its release metadata and file manifest. The `file_manifest` is the authoritative file list; observed remote file inventories are kept only in the working snapshots.

Create a personal access token in [Zenodo Applications](https://zenodo.org/account/settings/applications/) with the `deposit:write` scope. Set the intended draft ID and export the token as `ZENODO_ACCESS_TOKEN`. Do not commit the token to the repository.

Preview the synchronisation before executing it:

~~~bash
make ZENODO_DRY_RUN=1 zenodo-record
~~~

If the plan is correct, run:

~~~bash
make zenodo-record
~~~

This synchronises the remote draft with the local record and reviewed files, replacing changed files and removing remote-only files. After successful verification, `zenodo-record.json` is updated with the observed remote fields, including `revision_id`. The local file manifest is preserved. Review the draft before publishing it manually.

# Post release

After the release has been completed, make the following changes to re-instate the draft status of the conventions for the next version after the release:

- In file **version.adoc**, change the value of the the _:version:_ field to be the next version after the release version (e.g. `1.13`)

- In file **history.adoc**, insert a new heading at the top of the section: `=== Working version (most recent first)`

- For any issue which has been incorporated in the new release:
  - If the issue has a `new contributor` label, add the new contributor(s) to the list at https://cfconventions.org/conventions_contributors.html.
  - Ensure that the issue is closed.
  - Add the `change agreed` label to the issue, if not already there.

- For any pull request which has been incorporated in the new release:
  - Ensure that it has the milestone for the new version (e.g. `1.13`)
