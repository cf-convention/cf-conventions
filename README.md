[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.14274886.svg)](https://doi.org/10.5281/zenodo.14274886)

This repository contains the official source of the CF metadata conventions.

For the official web site please visit: https://cfconventions.org and the [corresponding GitHub organisation](https://github.com/cf-convention).

# Contributing to the CF Conventions

The CF conventions are produced by and for a broad community.
Thank you for taking the time to consider making a contribution to this effort.
As a prerequisite to getting involved, please review the community's code of [conduct](https://github.com/cf-convention/cf-conventions?tab=coc-ov-file#contributor-code-of-conduct).

The CF Conventions are changed by changing the source files in this repository.
The rules for doing this are set forth in this repository's [`CONTRIBUTING.md`](https://github.com/cf-convention/cf-conventions?tab=contributing-ov-file#contributing-to-the-netcdf-cf-conventions) file.

# Building the documentation

To build the CF Conventions and Conformance documents locally:

1. Install [GNU Make](https://www.gnu.org/software/make/), Ruby, Python 3, Graphviz, Bash and GNU Coreutils.
2. Install [Asciidoctor](https://asciidoctor.org/) and Asciidoctor PDF (e.g. `gem install asciidoctor asciidoctor-pdf`).
3. Clone the repository and run:

~~~bash
make
~~~

The HTML and PDF documents are written to `build/` by default:

- `cf-conventions.html`
- `cf-conventions.pdf`
- `conformance.html`
- `conformance.pdf`

Both HTML documents are self-contained, including images and light and dark theme switching, and can be rendered offline using locally available fonts.

Use `make html` or `make pdf` to build only one format, and `make clean` to remove generated build files.

Run `make help` to discover the available operations. The Makefile documents its configuration and additional options.

## Optional: reproducible build environment

For convenience, a minimal `environment.yml` is provided to create a reproducible build environment using conda or mamba:

~~~bash
conda env create -f environment.yml
conda activate cf-conventions-docs
gem install asciidoctor-pdf
~~~

Use `make check-tools` to diagnose the build environment. GNU Make 4.3 or later is recommended.

## Preparing a release

By default, the documents are built in DRAFT mode. For the official release procedure, see [RELEASE.md](RELEASE.md).

## Latest Spec Build

Whenever a [pull request](https://github.com/cf-convention/cf-conventions/pulls) is merged, a [GitHub Actions workflow](https://github.com/cf-convention/cf-conventions/actions/workflows/build_and_deploy_docs.yml) generates the latest specification draft and publishes it to the [gh-pages branch](https://github.com/cf-convention/cf-conventions/tree/gh-pages).

The gh-pages branch is deployed to github pages at the following documents:
- https://cfconventions.org/cf-conventions/cf-conventions.html
- https://cfconventions.org/cf-conventions/cf-conventions.pdf
- https://cfconventions.org/cf-conventions/conformance.html
- https://cfconventions.org/cf-conventions/conformance.pdf

These documents are linked in the cf-conventions web site. [source here](https://github.com/cf-convention/cf-convention.github.io) which is published to: https://cfconventions.org/. The latest spec documents are linked from those web pages here: https://cfconventions.org/latest.html.
