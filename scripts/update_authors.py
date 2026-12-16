#!/usr/bin/env python3

"""
This script parses and validates the authors.adoc file to extract author
metadata, update the "creators" section in zenodo-record.json, update the "authors"
section in CITATION.cff and generate the about-authors.adoc file.

Purpose:
  1. Extracts and validates author names, affiliations and ORCID identifiers
     from authors.adoc.
  2. Updates the "creators" section in zenodo-record.json.
  3. Updates the "authors" section in CITATION.cff.
  4. Generates about-authors.adoc to list original and additional authors.

Authors.adoc Format:
  Each author is identified by a unique numerical identifier (N).

    :author_N: Given{nbsp}Family
    :author_N_given_names: Given
    :author_N_family_names: Family
    :author_N_affiliation: Organisation
    :author_N_orcid: 0000-0000-0000-0000
    :author_N_type: additional

  Available attributes:

    author_N               Display name (required).
    author_N_given_names   Given name(s) (optional).
    author_N_family_names  Family name(s) (optional).
    author_N_affiliation   Affiliation (required).
    author_N_orcid         ORCID identifier (optional).
    author_N_type          original | additional (default: additional).

  The display name is independent of the structured names used to generate
  bibliographic metadata.

Example:
  Author with inferred names:

    :author_1: John{nbsp}A.{nbsp}Doe
    :author_1_affiliation: Example University
    :author_1_type: original

  Author with explicit structured names:

    :author_2: Jane{nbsp}García{nbsp}Smith
    :author_2_given_names: Jane
    :author_2_family_names: García Smith
    :author_2_affiliation: Research Institute

Validation:
  - The first author identifier must be 1. Each subsequent author
    identifier must be exactly one greater than the preceding one.
  - New authors must be appended at the end of authors.adoc.
  - Each author block must start with the author_N attribute.
  - All subsequent attributes within an author block must have the
    same numerical identifier N as its author_N attribute.
  - Each attribute must be defined at most once within an author block.
  - Unknown attributes are not allowed.
  - Required attributes must be present and non-empty.
  - If structured names are specified, both given_names and family_names
    must be provided and non-empty.
  - Validation errors stop metadata generation.

Notes:
  - Use {nbsp} to separate display name components and prevent line breaks
    within the author's name in the document.
  - Structured names take precedence over names inferred from the
    display name when generating bibliographic metadata.
  - If structured names are not provided, given and family names are
    inferred from the display name on a best-effort basis.
  - A warning is issued when this inference may be ambiguous.
    In such cases, explicit structured names are recommended.
  - The type attribute is used internally to identify the authors of
    the original version of the CF Conventions. It defaults to
    "additional" and should not be specified when adding new authors.
  - ORCID is optional. When provided, it is included in both zenodo-record.json
    and CITATION.cff.
  - The affiliation is used in all three generated representations.

Generated files:
  - about-authors.adoc is generated from scratch.
  - zenodo-record.json is updated in place, preserving all metadata except
    the "creators" section.
  - CITATION.cff is updated in place, preserving all metadata except
    the "authors" section.

  The existing zenodo-record.json and CITATION.cff files must contain valid
  JSON and YAML, respectively, before they can be updated.

  Running the script without output options validates authors.adoc
  without generating or modifying any files.
"""

import argparse
import json
import re
import sys

import yaml


AUTHOR_ATTRIBUTE = re.compile(
  r'^:author_([0-9]+)(?:_([a-zA-Z0-9_-]+))?:[ \t]*(.*)$'
)
OPTIONAL_SUFFIXES = {
  'given_names', 'family_names', 'orcid', 'type'
}
AUTHOR_SUFFIXES = OPTIONAL_SUFFIXES | {'affiliation'}


def read_author_attributes(authors_adoc_path):
  """Read ordered author blocks, rejecting duplicate or misplaced attributes."""
  author_attributes = {}
  attribute_lines = {}
  current_author_id = 0
  in_comment = False

  with open(authors_adoc_path, 'r', encoding='utf-8') as file:
    for line_number, line in enumerate(file, start=1):
      line = line.rstrip('\r\n')
      if line.strip() == '////':
        in_comment = not in_comment
        continue
      if in_comment or line.lstrip().startswith('//'):
        continue

      match = AUTHOR_ATTRIBUTE.match(line)
      if not match:
        continue

      raw_id, suffix, value = match.groups()
      author_id = int(raw_id)
      attribute_name = f'author_{raw_id}'
      if suffix is not None:
        attribute_name += f'_{suffix}'

      if raw_id != str(author_id) or author_id < 1:
        raise ValueError(
          f"Line {line_number}: invalid author identifier in {attribute_name}."
        )
      if suffix is not None and suffix not in AUTHOR_SUFFIXES:
        raise ValueError(
          f"Line {line_number}: unknown author attribute {attribute_name}."
        )
      if attribute_name in attribute_lines:
        raise ValueError(
          f"Line {line_number}: duplicate attribute {attribute_name} "
          f"(previously defined at line {attribute_lines[attribute_name]})."
        )

      if suffix is None:
        expected_id = current_author_id + 1
        if author_id != expected_id:
          raise ValueError(
            f"Line {line_number}: expected author_{expected_id}, "
            f"found author_{author_id}. "
            "The first author identifier must be 1. Each subsequent "
            "author identifier must be exactly one greater than "
            "the preceding one."
          )
        current_author_id = author_id
        author_attributes[author_id] = {}
      elif author_id != current_author_id:
        raise ValueError(
          f"Line {line_number}: unexpected attribute {attribute_name}. "
          f"The current author block is author_{current_author_id}. "
          "All attributes within an author block must have the same "
          "numerical identifier as its author_N attribute."
        )

      attribute_lines[attribute_name] = line_number
      author_attributes[author_id][suffix or 'display_name'] = value.strip()

  if in_comment:
    raise ValueError('Unclosed AsciiDoc comment block.')
  if not author_attributes:
    raise ValueError('No author definitions found.')

  return author_attributes


def plain_name(value):
  """Convert AsciiDoc non-breaking spaces to ordinary spaces."""
  return value.replace('{nbsp}', ' ').strip()


def resolve_author_names(author_id, attributes):
  """Prefer structured names, falling back to best-effort inference."""
  full_name = plain_name(attributes['display_name'])
  has_given = 'given_names' in attributes
  has_family = 'family_names' in attributes

  if has_given != has_family:
    raise ValueError(
      f"author_{author_id}: both given_names and family_names must be provided."
    )

  if has_given:
    given_names = plain_name(attributes['given_names'])
    family_names = plain_name(attributes['family_names'])
    if not given_names or not family_names:
      raise ValueError(f"author_{author_id}: empty structured name attribute.")
    return full_name, given_names, family_names

  # Retain the existing convention of separating name components with {nbsp}.
  name_parts = [part.strip() for part in attributes['display_name'].split('{nbsp}')]
  if len(name_parts) == 1:
    name_parts = full_name.split()
  if not name_parts or any(not part for part in name_parts):
    raise ValueError(f"author_{author_id}: invalid display name.")

  given_names = ' '.join(name_parts[:-1])
  family_names = name_parts[-1]
  ambiguous = len(name_parts) != 2
  if len(name_parts) == 3 and re.fullmatch(r'[^\W\d_]\.', name_parts[1]):
    ambiguous = False

  if ambiguous:
    print(
      f"WARNING: author_{author_id}: ambiguous name '{full_name}'. "
      f"Inferred given_names='{given_names}', family_names='{family_names}'. "
      "Consider providing both structured name attributes.",
      file=sys.stderr
    )

  return full_name, given_names, family_names


def parse_authors_adoc(authors_adoc_path):
  """Validate authors and construct the three author representations."""
  print(f"Parsing authors from: {authors_adoc_path}")
  author_attributes = read_author_attributes(authors_adoc_path)
  authors = {'original': [], 'additional': []}
  creators = []
  citation_authors = []

  for author_id, attributes in author_attributes.items():
    for required in ('display_name', 'affiliation'):
      if not attributes.get(required):
        raise ValueError(f"author_{author_id}: missing or empty {required}.")

    if not plain_name(attributes['display_name']):
      raise ValueError(f"author_{author_id}: empty display name.")

    author_type = attributes.get('type', 'additional')
    if author_type not in ('original', 'additional'):
      raise ValueError(f"author_{author_id}: invalid author type '{author_type}'.")

    full_name, given_names, family_names = resolve_author_names(author_id, attributes)
    affiliation = attributes['affiliation']
    orcid = attributes.get('orcid')

    # Document author listing: retain the explicitly supplied display name.
    authors[author_type].append(f"{full_name}, {affiliation}")

    # InvenioRDM creator metadata.
    person_or_org = {
      'type': 'personal',
      'name': f"{family_names}, {given_names}" if given_names else family_names,
      'given_name': given_names,
      'family_name': family_names
    }

    if orcid:
      person_or_org['identifiers'] = [
        {'scheme': 'orcid', 'identifier': orcid}
      ]

    creator = {
      'person_or_org': person_or_org,
      'affiliations': [{'name': affiliation}]
    }

    creators.append(creator)

    # Citation File Format author metadata.
    citation_author = {
      'affiliation': affiliation,
      'family-names': family_names
    }
    if given_names:
      citation_author['given-names'] = given_names
    if orcid:
      citation_author['orcid'] = orcid
    citation_authors.append(citation_author)

  print(f"Validated {len(creators)} authors.")
  return authors, creators, citation_authors


def generate_about_authors(adoc_output_path, authors):
  """Generate about-authors.adoc from the validated author data."""
  content = '.Original Authors\n'
  for author in authors['original']:
    content += f"* {author}\n"

  content += '\n.Additional Authors\n'
  for author in authors['additional']:
    content += f"* {author}\n"

  with open(adoc_output_path, 'w', encoding='utf-8') as file:
    file.write(content)
  print(f"{adoc_output_path} file written successfully with "
        f"{len(authors['original'])} original authors and "
        f"{len(authors['additional'])} additional authors.")

def creator_orcid(creator):
  """Return the ORCID identifier of a creator, if available."""
  identifiers = creator['person_or_org'].get('identifiers', [])
  values = {
    item['identifier']
    for item in identifiers
    if item.get('scheme') == 'orcid'
  }

  if len(values) > 1:
    raise ValueError(f"Conflicting ORCID identifiers: {values}")

  return next(iter(values), None)


def creator_full_name(creator):
  """Return a normalized full name for identity matching."""
  person = creator['person_or_org']
  name = f"{person.get('given_name', '')} {person.get('family_name', '')}"
  return ' '.join(name.split()).casefold()


def reconcile_zenodo_creators(existing_creators, local_creators):
  """Reconcile author identities while preserving Zenodo enrichment."""
  reconciled = []
  matched = set()

  for local in local_creators:
    local_orcid = creator_orcid(local)
    local_name = creator_full_name(local)

    candidates = [
      index
      for index, existing in enumerate(existing_creators)
      if (
        local_orcid and local_orcid == creator_orcid(existing)
      ) or (
        local_name == creator_full_name(existing)
      )
    ]

    if len(candidates) > 1:
      raise ValueError(f"Ambiguous creator match: {local_name}")

    if not candidates:
      reconciled.append(local)
      print(f"Adding creator: {local['person_or_org']['name']}")
      continue

    index = candidates[0]

    if index in matched:
      raise ValueError(f"Duplicate creator match: {local_name}")

    matched.add(index)

    existing = existing_creators[index]
    existing_orcid = creator_orcid(existing)

    if local_orcid and existing_orcid and local_orcid != existing_orcid:
      raise ValueError(f"Conflicting ORCID for creator: {local_name}")

    # Preserve existing creator metadata and enrichment.
    creator = dict(existing)
    person = dict(existing['person_or_org'])

    # Author names are authoritative in authors.adoc.
    person.update({
      key: local['person_or_org'][key]
      for key in ('type', 'name', 'given_name', 'family_name')
    })

    # Preserve identifiers and add the local ORCID if missing.
    identifiers = list(person.get('identifiers', []))

    if local_orcid and not existing_orcid:
      identifiers.append({
        'scheme': 'orcid',
        'identifier': local_orcid
      })

    if identifiers:
      person['identifiers'] = identifiers

    creator['person_or_org'] = person

    # Existing Zenodo affiliations are authoritative.
    # Use authors.adoc only as a fallback.
    if not creator.get('affiliations'):
      creator['affiliations'] = local['affiliations']

    reconciled.append(creator)

  unmatched = [
    creator['person_or_org']['name']
    for index, creator in enumerate(existing_creators)
    if index not in matched
  ]

  if unmatched:
    raise ValueError(f"Unmatched existing creators: {unmatched}")

  return reconciled

def update_zenodo_json(zenodo_json_path, creators):
  """Reconcile creators in an existing InvenioRDM record."""
  with open(zenodo_json_path, 'r', encoding='utf-8') as file:
    zenodo_data = json.load(file)

  existing_creators = zenodo_data['metadata']['creators']

  reconciled = reconcile_zenodo_creators(
    existing_creators,
    creators
  )

  if existing_creators == reconciled:
    print(f"{zenodo_json_path}: creators unchanged.")
    return

  zenodo_data['metadata']['creators'] = reconciled

  with open(zenodo_json_path, 'w', encoding='utf-8') as file:
    json.dump(zenodo_data, file, indent=2, ensure_ascii=False)
    file.write('\n')

  print(f"{zenodo_json_path} updated with {len(reconciled)} authors.")

def update_citation_cff(citation_cff_path, citation_authors):
  """Update only the authors section of an existing CITATION.cff file."""
  with open(citation_cff_path, 'r', encoding='utf-8') as file:
    citation_data = yaml.safe_load(file)

  citation_data['authors'] = citation_authors

  with open(citation_cff_path, 'w', encoding='utf-8') as file:
    yaml.dump(citation_data, file, default_flow_style=False, sort_keys=False, indent=2, allow_unicode=True)
  print(f"{citation_cff_path} file updated successfully with {len(citation_authors)} authors.")


def main():
  parser = argparse.ArgumentParser(
    description=__doc__,
    formatter_class=argparse.RawDescriptionHelpFormatter
  )
  parser.add_argument('--authors-adoc', default='authors.adoc', metavar='AUTHORS_ADOC_FILE', help='Path to the authors.adoc file (default: authors.adoc)')
  parser.add_argument('--update-zenodo', nargs='?', const='zenodo-record.json', metavar='ZENODO_FILE', help='Path to the zenodo-record.json file (default: zenodo-record.json)')
  parser.add_argument('--write-about-authors', nargs='?', const='about-authors.adoc', metavar='ABOUT_AUTHORS_FILE', help='Path to the about-authors.adoc file (default: about-authors.adoc)')
  parser.add_argument('--update-citation', nargs='?', const='CITATION.cff', metavar='CITATION_FILE', help='Path to the CITATION.cff file (default: CITATION.cff)')
  args = parser.parse_args()

  try:
    authors, creators, citation_authors = parse_authors_adoc(args.authors_adoc)
    if args.write_about_authors:
      generate_about_authors(args.write_about_authors, authors)
    if args.update_zenodo:
      update_zenodo_json(args.update_zenodo, creators)
    if args.update_citation:
      update_citation_cff(args.update_citation, citation_authors)
  except (ValueError, OSError, KeyError, TypeError, yaml.YAMLError) as error:
    print(f"ERROR: {error}", file=sys.stderr)
    return 1

  return 0


if __name__ == '__main__':
  sys.exit(main())
