#!/usr/bin/env python3
"""Track the effective conversion command and the last successful artifact."""

import argparse
import hashlib
import json
import os
import tempfile
from pathlib import Path


def read_json(path):
    try:
        return json.loads(path.read_text(encoding='utf-8'))
    except (FileNotFoundError, ValueError):
        return None


def write_json(path, data):
    """Replace the configuration atomically, including after interrupted builds."""
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, temporary = tempfile.mkstemp(dir=str(path.parent))
    try:
        with os.fdopen(fd, 'w', encoding='utf-8') as stream:
            json.dump(data, stream, indent=2, ensure_ascii=False)
            stream.write('\n')
        os.replace(temporary, str(path))
    finally:
        if os.path.exists(temporary):
            os.unlink(temporary)


def artifact_digest(path):
    try:
        with path.open('rb') as stream:
            digest = hashlib.sha256()
            for block in iter(lambda: stream.read(1024 * 1024), b''):
                digest.update(block)
            return digest.hexdigest()
    except FileNotFoundError:
        return None


def receipt_path(config):
    return config.with_suffix('.built.json')


def check(args):
    command = args.command
    if command[:1] == ['--']:
        command = command[1:]
    if not command:
        raise ValueError('Missing conversion command.')

    # Ignore only the generated automatic timestamp, not explicit overrides
    # in the additional conversion options later in the command.
    if args.auto_timestamp is not None:
        for i in range(1, len(command)):
            if command[i - 1] == '-a' and command[i] == 'build-timestamp=' + args.auto_timestamp:
                command[i] = 'build-timestamp=AUTO'
                break

    config = {'artifact': str(args.artifact.resolve()), 'command': command}
    digest = artifact_digest(args.artifact)
    expected_receipt = {'configuration': config, 'sha256': digest}

    # A normal Make prerequisite changes only when a rebuild is required.
    # The receipt also detects artifacts replaced using another work directory.
    if (digest is not None and read_json(args.config) == config
            and read_json(receipt_path(args.config)) == expected_receipt):
        return
    write_json(args.config, config)
    print('Build configuration or artifact changed: {}'.format(args.artifact))


def record(args):
    """Record the configuration only after successful artifact validation."""
    config = read_json(args.config)
    digest = artifact_digest(args.artifact)
    if (not isinstance(config, dict) or config.get('artifact') != str(args.artifact.resolve())
            or digest is None):
        raise ValueError('Missing or inconsistent configuration or artifact.')
    write_json(receipt_path(args.config), {'configuration': config, 'sha256': digest})


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest='action')
    check_parser = sub.add_parser('check')
    check_parser.add_argument('--auto-timestamp')
    check_parser.add_argument('config', type=Path)
    check_parser.add_argument('artifact', type=Path)
    check_parser.add_argument('command', nargs=argparse.REMAINDER)
    record_parser = sub.add_parser('record')
    record_parser.add_argument('config', type=Path)
    record_parser.add_argument('artifact', type=Path)
    args = parser.parse_args()
    if args.action is None:
        parser.error('Specify check or record.')
    try:
        if args.action == 'check':
            check(args)
        else:
            record(args)
    except (OSError, ValueError) as error:
        parser.exit(1, 'ERROR: {}\n'.format(error))


if __name__ == '__main__':
    main()
