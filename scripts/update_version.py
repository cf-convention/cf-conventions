#!/usr/bin/env python3

"""Propagate canonical release metadata from version.adoc."""

import argparse
from pathlib import Path

import yaml

from zenodo import read_version, read_json, prepare_record, write_record


def prepare_citation(citation, attributes):
  """Synchronise release identifiers, preserving other citation metadata."""
  citation.update({
    'version': attributes['version'],
    'date-released': attributes['release-date-iso'],
    'doi': attributes['doi']
  })
  return citation


def write_citation(path, citation):
  """Write citation metadata only when its content changes."""
  content = yaml.safe_dump(
    citation,
    default_flow_style=False,
    sort_keys=False,
    indent=2,
    allow_unicode=True
  )

  if path.read_text(encoding='utf-8') == content:
    print(f'{path}: unchanged.')
    return

  path.write_text(content, encoding='utf-8')
  print(f'{path}: updated.')


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('--version-adoc', type=Path,
                      default=Path('version.adoc'))
  parser.add_argument('--update-citation', type=Path,
                      default=Path('CITATION.cff'))
  parser.add_argument('--update-zenodo', type=Path,
                      default=Path('zenodo-record.json'))
  args = parser.parse_args()

  try:
    attributes = read_version(args.version_adoc)

    citation = yaml.safe_load(
      args.update_citation.read_text(encoding='utf-8')
    )
    if not isinstance(citation, dict):
      raise ValueError('Invalid CITATION.cff metadata.')

    record = read_json(args.update_zenodo)

    # Prepare and validate both metadata representations before writing.
    citation = prepare_citation(citation, attributes)
    record = prepare_record(record, attributes)

    write_citation(args.update_citation, citation)
    write_record(args.update_zenodo, record)

  except (OSError, ValueError, KeyError, TypeError, yaml.YAMLError) as error:
    parser.exit(1, f'ERROR: {error}\n')


if __name__ == '__main__':
  main()
