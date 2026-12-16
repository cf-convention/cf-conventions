#!/usr/bin/env python3

"""Prepare CF release metadata for Zenodo/InvenioRDM."""

import argparse
import json
import re
from copy import deepcopy
from datetime import datetime
from pathlib import Path
from difflib import unified_diff
import hashlib
import os
from urllib.request import Request, build_opener, HTTPRedirectHandler
from urllib.error import HTTPError, URLError
from urllib.parse import quote

WORK_DIR = Path(".zenodo-work")
REMOTE = WORK_DIR / "zenodo-record-draft-remote.json"
REMOTE_FILES = WORK_DIR / "zenodo-files-remote.json"

RECORD = Path('zenodo-record.json')
VERSION = Path('version.adoc')
DEPOSIT = WORK_DIR / 'zenodo-record-draft-deposit.json'


def read_json(path):
  return json.loads(path.read_text(encoding='utf-8'))


def write_json(path, data):
  content = json.dumps(data, indent=2, ensure_ascii=False) + '\n'

  if path.exists() and path.read_text(encoding='utf-8') == content:
    print(f'{path}: unchanged.')
    return

  path.parent.mkdir(parents=True, exist_ok=True)
  path.write_text(content, encoding='utf-8')
  print(f'{path}: updated.')


def write_record(path, record):
  """Persist the desired file manifest, not the remote file inventory."""
  record = dict(record)
  record['files'] = {'enabled': record['files']['enabled']}
  if 'file_manifest' in record:
    record = {'file_manifest': record.pop('file_manifest'), **record}
  write_json(path, record)


def read_version(path):
  attributes = {}

  for line in path.read_text(encoding='utf-8').splitlines():
    match = re.match(
      r'^:(version|release-date-iso|doi|publisher):\s*(.+)$',
      line
    )

    if match:
      key, value = match.groups()
      if key in attributes:
        raise ValueError(f'Duplicate release attribute: {key}')
      attributes[key] = value.strip()

  for key in ('version', 'release-date-iso', 'doi', 'publisher'):
    if not attributes.get(key):
      raise ValueError(f'Missing release attribute: {key}')

  release_date = attributes['release-date-iso']
  parsed_date = datetime.strptime(release_date, '%Y-%m-%d').date()
  if parsed_date.isoformat() != release_date:
    raise ValueError(f'Invalid ISO release date: {release_date}')

  return attributes


def update_related_identifiers(metadata, version):
  """Update known CF release URLs, preserving other relations."""

  patterns = [
    (
      r'(https://github\.com/cf-convention/cf-conventions/tree/v)'
      r'\d+\.\d+(?:\.\d+)?$',
      rf'\g<1>{version}.0'
    ),
    (
      r'(https://cfconventions\.org/Data/cf-conventions/'
      r'cf-conventions-)\d+\.\d+(/cf-conventions\.(?:html|pdf))$',
      rf'\g<1>{version}\g<2>'
    ),
    (
      r'(https://cfconventions\.org/Data/cf-documents/'
      r'requirements-recommendations/conformance-)'
      r'\d+\.\d+(\.(?:html|pdf))$',
      rf'\g<1>{version}\g<2>'
    )
  ]

  for relation in metadata.get('related_identifiers', []):
    original = relation['identifier']
    updated = original

    for pattern, replacement in patterns:
      updated = re.sub(pattern, replacement, updated)

    if updated != original:
      print(f'Updating related identifier: {updated}')
      relation['identifier'] = updated


def prepare_record(record, attributes):
  """Reconcile release metadata with version.adoc."""

  reserved_doi = record['pids']['doi']['identifier']

  if reserved_doi != attributes['doi']:
    raise ValueError(
      f'DOI mismatch: {reserved_doi} != {attributes["doi"]}'
    )

  metadata = record['metadata']
  previous_version = metadata.get('version')

  metadata.update({
    'version': attributes['version'],
    'publication_date': attributes['release-date-iso'],
    'publisher': attributes['publisher']
  })

  update_related_identifiers(metadata, attributes['version'])
  update_file_manifest(record, attributes['version'], previous_version)

  return record


def update_file_manifest(record, version, previous_version):
  """Resolve CF release filenames, retaining explicitly configured artifacts."""
  if 'file_manifest' not in record:
    record['file_manifest'] = [
      {'local': 'cf-conventions.pdf', 'key': 'cf-conventions.pdf'},
      {'local': 'conformance.pdf', 'key': f'conformance-{version}.pdf'}
    ]
  for entry in record['file_manifest']:
    old_key = entry['key']
    if entry['local'] == 'conformance.pdf':
      entry['key'] = f'conformance-{version}.pdf'
    if previous_version != version or old_key != entry['key']:
      entry.pop('size', None)
      entry.pop('checksum', None)
  release_files(record)



def vocabulary_id(value):
  """Reduce an expanded controlled vocabulary entry to its ID."""
  return {'id': value['id']}


def prepare_creator(creator):
  """Remove expanded vocabulary fields from creator metadata."""

  creator = deepcopy(creator)

  if 'role' in creator:
    creator['role'] = vocabulary_id(creator['role'])

  if 'affiliations' in creator:
    creator['affiliations'] = [
      {'id': affiliation['id']}
      if affiliation.get('id')
      else {'name': affiliation['name']}
      for affiliation in creator['affiliations']
    ]

  return creator


def prepare_deposit(record):
  """Generate the InvenioRDM draft update payload."""

  metadata = deepcopy(record['metadata'])

  metadata['resource_type'] = vocabulary_id(
    metadata['resource_type']
  )

  if 'rights' in metadata:
    metadata['rights'] = [
      vocabulary_id(right) if right.get('id') else right
      for right in metadata['rights']
    ]

  for field in ('creators', 'contributors'):
    if field in metadata:
      metadata[field] = [
        prepare_creator(creator)
        for creator in metadata[field]
      ]

  for relation in metadata.get('related_identifiers', []):
    for field in ('relation_type', 'resource_type'):
      if field in relation:
        relation[field] = vocabulary_id(relation[field])

  access = {
    'record': record['access']['record'],
    'files': record['access']['files']
  }

  embargo = record['access'].get('embargo')

  if embargo and embargo.get('active'):
    access['embargo'] = {
      key: embargo[key]
      for key in ('active', 'until', 'reason')
      if embargo.get(key) is not None
    }

  deposit = {
    'metadata': metadata,
    'access': access,
    'files': {
      'enabled': record['files']['enabled']
    }
  }

  if 'custom_fields' in record:
    deposit['custom_fields'] = deepcopy(record['custom_fields'])

  return deposit


def normalize_record(remote):
  """Extract the persistent representation of an InvenioRDM record."""

  return {
    'id': remote['id'],
    'revision_id': remote['revision_id'],
    'pids': remote['pids'],
    'parent': {
      'id': remote['parent']['id'],
      'pids': remote['parent']['pids'],
      'communities': {
        'ids': remote['parent']['communities'].get('ids'),
        'default': remote['parent']['communities'].get('default')
      }
    },
    'versions': remote['versions'],
    'metadata': remote['metadata'],
    'custom_fields': remote.get('custom_fields'),
    'access': {
      'record': remote['access']['record'],
      'files': remote['access']['files'],
      'embargo': remote['access'].get('embargo')
    },
    'files': {'enabled': remote['files']['enabled']}
  }


def validate_remote_record(local, remote):
  """Ensure that both records refer to the same Zenodo draft."""

  if local['id'] != remote['id']:
    raise ValueError('Record ID mismatch.')

  if local['pids']['doi']['identifier'] != remote['pids']['doi']['identifier']:
    raise ValueError('DOI mismatch.')

  if local['parent']['id'] != remote['parent']['id']:
    raise ValueError('Parent record ID mismatch.')

  if not remote.get('is_draft') or remote.get('is_published'):
    raise ValueError('The remote record is not an unpublished draft.')

  if not remote['metadata'].get('creators'):
    raise ValueError('The remote record has no creators.')


def diff_records(local, remote):
  """Compare two persistent record representations."""

  # Local-only configuration is not part of the remote record.
  local = {key: value for key, value in local.items() if key != 'file_manifest'}
  # Older local records may still contain the observed file inventory.
  local['files'] = {'enabled': local['files']['enabled']}
  local_lines = (
    json.dumps(local, indent=2, ensure_ascii=False, sort_keys=True) + '\n'
  ).splitlines(keepends=True)

  remote_lines = (
    json.dumps(remote, indent=2, ensure_ascii=False, sort_keys=True) + '\n'
  ).splitlines(keepends=True)

  changes = ''.join(unified_diff(
    local_lines,
    remote_lines,
    fromfile='local',
    tofile='remote'
  ))

  if changes:
    print(changes, end='')
  else:
    print('Local and remote records are identical.')


def creator_identity(creator):
  person = creator['person_or_org']
  name = ' '.join((person.get('given_name', '') + ' ' +
                   person.get('family_name', '')).split()).casefold()
  ids = {i['identifier'] for i in person.get('identifiers', [])
         if i.get('scheme') == 'orcid'}
  if len(ids) > 1:
    raise ValueError('Conflicting ORCID identifiers: ' + name)
  return name, next(iter(ids), None)


def enrich_creators(local, remote):
  """Keep local names/order; merge matched remote author enrichment."""
  result = deepcopy(local)
  matched = set()
  for author in remote:
    name, orcid = creator_identity(author)
    candidates = [i for i, c in enumerate(result)
                  if (orcid and creator_identity(c)[1] == orcid)
                  or creator_identity(c)[0] == name]
    if len(candidates) != 1 or candidates[0] in matched:
      raise ValueError('Unmatched or ambiguous remote creator: ' + name)
    i = candidates[0]
    matched.add(i)
    creator = result[i]
    local_orcid = creator_identity(creator)[1]
    if orcid and local_orcid and orcid != local_orcid:
      raise ValueError('Conflicting ORCID for creator: ' + name)
    person = creator['person_or_org']
    identifiers = list(person.get('identifiers', []))
    for identifier in author['person_or_org'].get('identifiers', []):
      if identifier not in identifiers:
        identifiers.append(deepcopy(identifier))
    if identifiers:
      person['identifiers'] = identifiers
    # Prefer remote enrichment, without losing locally known ROR affiliations.
    affiliations = author.get('affiliations', [])
    old = creator.get('affiliations', [])
    if affiliations:
      remote_ids = {a['id'] for a in affiliations if a.get('id')}
      if not any(a.get('id') for a in old) or remote_ids:
        creator['affiliations'] = deepcopy(affiliations)
        creator['affiliations'].extend(deepcopy(a) for a in old
            if a.get('id') and a['id'] not in remote_ids)
  return result


def update_observed_record(local, remote):
  """Refresh remote-owned fields, preserving the local desired state."""
  validate_remote_record(local, remote)
  observed = normalize_record(remote)
  merged = deepcopy(local)
  for key in ('id', 'revision_id', 'pids', 'parent', 'versions'):
    merged[key] = deepcopy(observed[key])
  merged['files'] = {'enabled': local['files']['enabled']}
  return merged


def import_record(local, remote):
  """Import remote-owned fields and enrich local editorial metadata."""
  merged = update_observed_record(local, remote)
  observed = normalize_record(remote)
  merged['metadata']['creators'] = enrich_creators(
    local['metadata']['creators'], observed['metadata']['creators'])
  # Retain expanded vocabulary labels when the underlying editable value agrees.
  desired = prepare_deposit(merged)['metadata']
  actual = prepare_deposit(observed)['metadata']
  for key in desired:
    if key != 'creators' and key in actual and desired[key] == actual[key]:
      merged['metadata'][key] = deepcopy(observed['metadata'][key])
  return merged


def file_checksum(path):
  """Calculate an MD5 checksum using the InvenioRDM format."""

  digest = hashlib.md5()

  with path.open('rb') as file:
    for chunk in iter(lambda: file.read(1024 * 1024), b''):
      digest.update(chunk)

  return f'md5:{digest.hexdigest()}'


def release_files(record):
  """Validate the authoritative local-to-remote file manifest."""

  manifest = record.get('file_manifest')
  if not isinstance(manifest, list) or not manifest:
    raise ValueError('A non-empty file_manifest is required in the record.')

  files = {}
  for entry in manifest:
    if not isinstance(entry, dict) or not {'local', 'key'}.issubset(entry) or set(entry) - {'local', 'key', 'size', 'checksum'}:
      raise ValueError('Each file_manifest entry requires local and key.')
    local, key = entry['local'], entry['key']
    if not isinstance(local, str) or not local or '\\' in local:
      raise ValueError(f'Invalid local artifact path: {local!r}')
    path = Path(local)
    if path.is_absolute() or '..' in path.parts or path == Path('.'):
      raise ValueError(f'Invalid local artifact path: {local!r}')
    if (not isinstance(key, str) or not key or key in ('.', '..')
        or '/' in key or '\\' in key or any(ord(c) < 32 for c in key)):
      raise ValueError(f'Invalid remote file key: {key!r}')
    if key in files:
      raise ValueError(f'Duplicate manifest key: {key}')
    files[key] = local

  return files


def prepare_files(artifact_dir, record):
  """Generate an inventory from the record's explicit file manifest."""

  entries = []
  root = artifact_dir.resolve()
  for key, filename in release_files(record).items():
    path = (root / filename).resolve()
    if root not in path.parents or not path.is_file():
      raise ValueError(f'Missing or out-of-tree release artifact: {path}')
    size = path.stat().st_size
    if size == 0:
      raise ValueError(f'Empty release artifact: {path}')
    entries.append({
      'local': filename,
      'key': key,
      'size': size,
      'checksum': file_checksum(path)
    })

  return {'entries': entries}


def manifest_inventory(record):
  release_files(record)
  for entry in record['file_manifest']:
    if (type(entry.get('size')) is not int or entry['size'] <= 0
        or not re.fullmatch(r'md5:[0-9a-f]{32}', entry.get('checksum', ''))):
      raise ValueError('Missing or invalid size/checksum for ' + entry['key'])
  return {'entries': record['file_manifest']}


def validate_artifacts(record, artifact_dir):
  inventory = manifest_inventory(record)
  if prepare_files(artifact_dir, record) != inventory:
    raise ValueError('Local artifacts differ from the manifest. Run files to update it explicitly.')
  return inventory


def index_files(inventory):
  """Index file entries by their deposit key."""

  entries = {}

  for entry in inventory['entries']:
    key = entry['key']

    if key in entries:
      raise ValueError(f'Duplicate file key: {key}')

    entries[key] = entry

  return entries


def compare_files(local, remote):
  """Compare local artifacts with the remote file inventory."""

  local_entries = index_files(local)
  remote_entries = index_files(remote)

  results = []

  for key in sorted(local_entries.keys() | remote_entries.keys()):
    local_file = local_entries.get(key)
    remote_file = remote_entries.get(key)

    if remote_file is None:
      status = 'NEW'

    elif local_file is None:
      status = 'REMOTE_ONLY'

    elif remote_file.get('status') != 'completed':
      status = 'INCOMPLETE'

    elif (
      local_file['size'] == remote_file.get('size')
      and local_file['checksum'] == remote_file.get('checksum')
    ):
      status = 'UNCHANGED'

    else:
      status = 'MODIFIED'

    results.append({
      'key': key,
      'status': status,
      'local': local_file,
      'remote': remote_file
    })

  return results


class NoRedirect(HTTPRedirectHandler):
  """Prevent unexpected redirects of authenticated requests."""

  def redirect_request(self, req, fp, code, msg, headers, newurl):
    return None


class ZenodoClient:
  """Minimal REST client for Zenodo draft file operations."""

  def __init__(self):
    self.url = os.environ.get(
      'ZENODO_URL', 'https://zenodo.org'
    ).rstrip('/')

    if self.url not in (
      'https://zenodo.org',
      'https://sandbox.zenodo.org'
    ):
      raise ValueError(f'Unsupported Zenodo URL: {self.url}')

    self.token = os.environ.get('ZENODO_ACCESS_TOKEN', '').strip()
    self.record_id = os.environ.get('ZENODO_DEPOSIT_ID')

    if not self.token:
      raise ValueError(
        'ZENODO_ACCESS_TOKEN is not defined.\n'
        f'Create a personal access token at {self.url}/account/settings/applications/\n'
        'with the deposit:write scope and export ZENODO_ACCESS_TOKEN.\n'
        'Do not store the token in the repository.'
      )

    if not self.record_id or not self.record_id.isdigit():
      raise ValueError('Invalid ZENODO_DEPOSIT_ID.')

    self.draft_url = (
      f'{self.url}/api/records/{self.record_id}/draft'
    )

    self.opener = build_opener(NoRedirect())

  def request(self, method, url, data=None, content_type=None,
              accept='application/json'):

    headers = {
      'Authorization': f'Bearer {self.token}',
      'Accept': accept
    }

    if content_type:
      headers['Content-Type'] = content_type

    request = Request(
      url,
      data=data,
      headers=headers,
      method=method
    )

    try:
      with self.opener.open(request, timeout=300) as response:
        body = response.read()
        print(f'{method} {url}: HTTP {response.status}')
        return json.loads(body) if body else None

    except HTTPError as error:
      body = error.read().decode('utf-8', errors='replace')
      raise ValueError(
        f'{method} {url}: HTTP {error.code}\n{body}'
      ) from error

    except URLError as error:
      raise ValueError(
        f'{method} {url}: {error.reason}'
      ) from error

  def get_draft(self):
    return self.request(
      'GET',
      self.draft_url,
      accept='application/vnd.inveniordm.v1+json'
    )

  def update_draft(self, payload):
    return self.request(
      'PUT', self.draft_url,
      data=json.dumps(payload, ensure_ascii=False).encode('utf-8'),
      content_type='application/json',
      accept='application/vnd.inveniordm.v1+json'
    )

  def get_files(self):
    return self.request(
      'GET',
      f'{self.draft_url}/files'
    )

  def delete_file(self, key):
    return self.request(
      'DELETE',
      f'{self.draft_url}/files/{quote(key, safe="")}'
    )

  def initialize_file(self, key):
    return self.request(
      'POST',
      f'{self.draft_url}/files',
      data=json.dumps([{'key': key}]).encode('utf-8'),
      content_type='application/json'
    )

  def upload_content(self, key, content):
    return self.request(
      'PUT',
      f'{self.draft_url}/files/{quote(key, safe="")}/content',
      data=content,
      content_type='application/octet-stream'
    )

  def commit_file(self, key):
    return self.request(
      'POST',
      f'{self.draft_url}/files/{quote(key, safe="")}/commit'
    )


def print_file_plan(results, prune=False):
  for result in results:
    key, status = result['key'], result['status']
    action = ' -> DELETE' if status == 'REMOTE_ONLY' and prune else ''
    print(f'{status:12} {key}{action}')


def recheck_file(client, result):
  """Abort if a destructive operation's target changed after planning."""
  key = result['key']
  current = index_files(client.get_files()).get(key)
  previous = result['remote']
  fields = ('key', 'id', 'file_id', 'version_id', 'status', 'size', 'checksum')
  if current is None or any(current.get(f) != previous.get(f) for f in fields):
    raise ValueError(f'Remote file changed after planning: {key}')


def checked_client(record):
  client = ZenodoClient()
  if str(record['id']) != client.record_id:
    raise ValueError('ZENODO_DEPOSIT_ID does not match the local record.')
  remote = client.get_draft()
  validate_remote_record(record, remote)
  return client, remote


def check_file_plan(results, replace, prune):
  incomplete = [r['key'] for r in results if r['status'] == 'INCOMPLETE'
                or (r['status'] == 'REMOTE_ONLY'
                    and r['remote'].get('status') != 'completed')]
  modified = [r['key'] for r in results if r['status'] == 'MODIFIED']
  extras = [r for r in results if r['status'] == 'REMOTE_ONLY']
  blockers = []
  if incomplete:
    blockers.append('Incomplete files require manual resolution: ' + ', '.join(incomplete))
  if modified and not replace:
    blockers.append('Modified files require --replace: ' + ', '.join(modified))
  if extras and not prune:
    blockers.append('Remote-only files require --prune: ' + ', '.join(r['key'] for r in extras))
  if blockers:
    raise ValueError('\n'.join(blockers))
  return extras


def upload_files(record, artifact_dir, execute=False, replace=False, prune=False):
  """Synchronize a draft to the exact manifest; dry-run by default."""
  inventory = validate_artifacts(record, artifact_dir)
  client, remote_record = checked_client(record)
  if record['metadata']['version'] != remote_record['metadata'].get('version'):
    if execute:
      raise ValueError('Release version mismatch.')
    print('Remote version differs; update metadata before executing.')

  results = compare_files(inventory, client.get_files())
  print('\nUpload plan:')
  print_file_plan(results, prune=prune)
  extras = check_file_plan(results, replace, prune)
  if not execute:
    print('\nDry run: no remote changes made.')
    return

  for result in results:
    if result['status'] not in ('NEW', 'MODIFIED'):
      continue
    key = result['key']
    expected = result['local']
    root = artifact_dir.resolve()
    path = (root / expected['local']).resolve()
    if root not in path.parents:
      raise ValueError(f'Artifact moved outside artifact directory: {key}')
    content = path.read_bytes()
    checksum = f'md5:{hashlib.md5(content).hexdigest()}'
    if len(content) != expected['size'] or checksum != expected['checksum']:
      raise ValueError(f'Artifact changed after inventory: {key}')
    if result['status'] == 'MODIFIED':
      recheck_file(client, result)
      print(f'\nReplacing {key}')
      client.delete_file(key)
    else:
      print(f'\nUploading {key}')
    try:
      client.initialize_file(key)
      client.upload_content(key, content)
      client.commit_file(key)
    except (OSError, ValueError, KeyError, TypeError) as error:
      raise ValueError(f'Upload failed for {key}; inspect remote inventory '
                       f'before retrying. {error}') from error

  # Only remove extras once every expected file is verified.
  if extras:
    after_upload = compare_files(inventory, client.get_files())
    if any(r['status'] not in ('UNCHANGED', 'REMOTE_ONLY') for r in after_upload):
      raise ValueError('Expected files not verified; no extra files deleted.')
    planned = {r['key'] for r in extras}
    actual = {r['key'] for r in after_upload if r['status'] == 'REMOTE_ONLY'}
    if planned != actual:
      raise ValueError('Remote-only file set changed after planning; refusing to prune.')
    validate_remote_record(record, client.get_draft())
    for result in extras:
      recheck_file(client, result)
      print(f'\nRemoving remote-only file {result["key"]}')
      client.delete_file(result['key'])

  print('\nVerifying remote inventory:')
  results = compare_files(inventory, client.get_files())
  print_file_plan(results)
  if any(r['status'] != 'UNCHANGED' for r in results):
    raise ValueError('Remote inventory does not exactly match the manifest.')
  print('\nRemote inventory matches the manifest exactly.')


def metadata_upload(record, artifact_dir, payload, snapshot, execute=False,
                    replace=False, prune=False):
  """Preflight the entire file plan before changing draft metadata."""
  inventory = validate_artifacts(record, artifact_dir)
  if payload != prepare_deposit(record):
    raise ValueError('Stale deposit payload. Run deposit again.')
  client, remote = checked_client(record)
  if (normalize_record(remote) != normalize_record(snapshot) or
      remote['files'] != snapshot['files']):
    raise ValueError('Remote draft changed since fetch. Fetch and import again.')
  check_file_plan(compare_files(inventory, client.get_files()), replace, prune)
  if payload == prepare_deposit(normalize_record(remote)):
    print('Remote metadata unchanged.')
  elif not execute:
    print('Dry run: remote metadata would be updated.')
  else:
    updated = client.update_draft(payload)
    validate_remote_record(record, updated)
    if payload != prepare_deposit(normalize_record(updated)):
      raise ValueError('Remote metadata differs after update; inspect draft.')
    print('Remote metadata verified.')


def verify_record(record, remote, files):
  validate_remote_record(record, remote)
  if prepare_deposit(record) != prepare_deposit(normalize_record(remote)):
    raise ValueError('Remote metadata does not match the local deposit payload.')
  results = compare_files(manifest_inventory(record), files)
  print_file_plan(results)
  if any(r['status'] != 'UNCHANGED' for r in results):
    raise ValueError('Remote files do not match the manifest.')
  if remote.get('errors'):
    raise ValueError('Remote draft reports validation errors.')
  print('Remote metadata and file manifest verified.')


def main():
  parser = argparse.ArgumentParser(description=__doc__)
  parser.add_argument('command', choices=(
    'prepare', 'deposit', 'fetch', 'diff', 'import', 'files',
    'files-diff', 'metadata-upload', 'files-upload', 'verify'))
  parser.add_argument('--remote', type=Path, default=REMOTE)
  parser.add_argument('--remote-files', type=Path, default=REMOTE_FILES)
  parser.add_argument('--record', type=Path, default=RECORD)
  parser.add_argument('--version-adoc', type=Path, default=VERSION)
  parser.add_argument('--output', type=Path, default=DEPOSIT)
  parser.add_argument('--artifact-dir', type=Path, default=Path('build'))
  mode = parser.add_mutually_exclusive_group()
  mode.add_argument('--dry-run', action='store_true')
  mode.add_argument('--execute', action='store_true')
  parser.add_argument('--replace', action='store_true')
  parser.add_argument('--prune', action='store_true')
  parser.add_argument('--update-record', action='store_true',
                      help='Refresh remote-owned fields after successful verification.')
  args = parser.parse_args()
  if args.update_record and args.command != 'verify':
    parser.error('--update-record is only valid for verify.')
  if (args.dry_run or args.execute or args.replace or args.prune) and args.command not in ('files-upload', 'metadata-upload'):
    parser.error('Write flags are only valid for upload operations.')

  try:
    record = read_json(args.record)
    if args.command == 'prepare':
      write_record(args.record, prepare_record(record, read_version(args.version_adoc)))
    elif args.command == 'deposit':
      write_json(args.output, prepare_deposit(record))
    elif args.command == 'fetch':
      client, remote = checked_client(record)
      files = client.get_files()
      write_json(args.remote, remote)
      write_json(args.remote_files, files)
    elif args.command in ('diff', 'import'):
      remote = read_json(args.remote)
      validate_remote_record(record, remote)
      if args.command == 'diff':
        diff_records(record, normalize_record(remote))
      else:
        write_record(args.record, import_record(record, remote))
    elif args.command == 'files':
      record['file_manifest'] = prepare_files(args.artifact_dir, record)['entries']
      write_record(args.record, record)
    elif args.command == 'files-diff':
      print_file_plan(compare_files(manifest_inventory(record), read_json(args.remote_files)))
    elif args.command == 'metadata-upload':
      metadata_upload(record, args.artifact_dir, read_json(args.output),
                      read_json(args.remote), args.execute, args.replace, args.prune)
    elif args.command == 'files-upload':
      upload_files(record, args.artifact_dir, args.execute, args.replace, args.prune)
    elif args.command == 'verify':
      remote = read_json(args.remote)
      files = read_json(args.remote_files)
      verify_record(record, remote, files)
      if args.update_record:
        # Ensure the record snapshot agrees with the verified file inventory.
        expected = index_files(manifest_inventory(record))
        observed = remote['files']['entries']
        if (set(observed) != set(expected) or
            remote['files']['count'] != len(expected) or
            remote['files']['total_bytes'] != sum(e['size'] for e in expected.values()) or
            any(observed[key].get(field) != entry[field]
                for key, entry in expected.items() for field in ('size', 'checksum'))):
          raise ValueError('Remote record and file inventory snapshots differ. Fetch again.')
        write_record(args.record, update_observed_record(record, remote))
  except (OSError, ValueError, KeyError, TypeError) as error:
    parser.exit(1, f'ERROR: {error}\n')


if __name__ == '__main__':
  main()
