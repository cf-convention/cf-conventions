#!/usr/bin/env bash

set -euo pipefail

# With no arguments or a directory, check the four standard documents.
# Otherwise validate the explicitly listed HTML and PDF artifacts.
if [[ $# -eq 0 ]]; then
    set -- build/
fi
if [[ $# -eq 1 && ( -d "$1" || "$1" == */ ) ]]; then
    build_dir="${1%/}"
    set -- "$build_dir/cf-conventions.html" "$build_dir/cf-conventions.pdf" \
           "$build_dir/conformance.html" "$build_dir/conformance.pdf"
fi

failed=0
for file in "$@"; do
    if [[ ! -f "$file" || ! -s "$file" ]]; then
        echo "ERROR: Missing or empty artifact: $file" >&2
        failed=1
        continue
    fi

    case "$file" in
        *.pdf)
            if [[ "$(head -c 5 -- "$file")" != '%PDF-' ]]; then
                echo "ERROR: Invalid PDF header: $file" >&2
                failed=1
                continue
            fi
            ;;
        *.html)
            if ! grep -Eiq '^[[:space:]]*<!DOCTYPE[[:space:]]+html[[:space:]]*>' -- "$file"; then
                echo "ERROR: Missing HTML doctype: $file" >&2
                failed=1
                continue
            fi
            ;;
        *)
            echo "ERROR: Unsupported artifact format: $file" >&2
            failed=1
            continue
            ;;
    esac

    size=$(wc -c < "$file")
    echo "OK: $file ($((size)) bytes)"
done

if [[ $failed -ne 0 ]]; then
    exit 1
fi
echo "All $# requested documentation artifacts validated."
