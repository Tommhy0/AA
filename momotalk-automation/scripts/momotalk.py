#!/usr/bin/env python3
"""Compile user/assistant-authored stories to U1805/momotalk native JSON."""
import argparse
import base64
import copy
from datetime import datetime, timezone
import html
import json
import mimetypes
from pathlib import Path
import re
import shutil
import sys
import urllib.parse
import urllib.request

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_CATALOG = ROOT / 'assets' / 'characters.json'
CONFIG_URL = 'https://BlueArcbox.github.io/resources/Momotalk/imageDomain.json'
SPECIAL = {'老师': 1, '先生': 1, 'sensei': 1, 'teacher': 1,
           '事件': 2, '羁绊剧情': 2, 'story': 2,
           '回复': 3, '选项': 3, 'choice': 3,
           '系统': 4, '系统消息': 4, 'system': 4}
NAMES = {1: 'sensei', 2: '羁绊剧情', 3: '回复', 4: 'systemInfo'}
KINDS = {'text', 'story', 'choice', 'system', 'image', 'sticker'}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write_json(path, data):
    path = Path(path).resolve()
    path.parent.mkdir(parents=True, exist_ok=True)
    # Serialize before creating any backup or replacing a file.
    payload = json.dumps(data, ensure_ascii=False, indent=2) + '\n'
    if path.exists():
        stamp = datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
        backup = path.with_name(path.name + '.' + stamp + '.bak')
        shutil.copy2(path, backup)
        print('Backup: ' + str(backup), file=sys.stderr)
    path.write_text(payload, encoding='utf-8')
    return str(path)


def norm(value):
    return str(value).strip().casefold().replace('（', '(').replace('）', ')')


def catalog_rows(path):
    data = read_json(path)
    rows = data.get('characters') if isinstance(data, dict) else data
    require(isinstance(rows, list), 'Catalog must contain a characters array')
    return rows


def find_character(query, rows):
    key = norm(query)
    require(bool(key), 'Character query cannot be empty')
    exact = [r for r in rows if key in {norm(r['Name']), str(r['Id'])}]
    matches = exact or [r for r in rows if key in {norm(n) for n in r.get('Nickname', []) if norm(n)}]
    require(matches, f'Unknown character {query!r}; refresh catalog or define custom: true')
    require(len(matches) == 1, 'Ambiguous character ' + repr(query) + ': ' +
            ', '.join(f"{r['Name']} (Id={r['Id']})" for r in matches) + '; specify Id')
    return matches[0]


def safe_url(url, allow_empty=False):
    require(isinstance(url, str), 'Media URL must be a string')
    if not url and allow_empty:
        return
    parsed = urllib.parse.urlparse(url)
    is_https = parsed.scheme in ('https', 'http') and bool(parsed.netloc)
    is_data = bool(re.fullmatch(r'data:image/(png|jpeg|gif|webp|bmp);base64,[A-Za-z0-9+/=\r\n]+', url))
    require(is_https or is_data, 'Use an HTTP(S) URL or raster image data URI')


def validate(data):
    require(isinstance(data, dict), 'Native file must be an object')
    require(type(data.get('talkId')) is int and data['talkId'] > 0,
            'talkId must be positive; upstream rejects 0')
    require(isinstance(data.get('talkHistory'), list), 'talkHistory must be an array')
    require(isinstance(data.get('selectList'), list), 'selectList must be an array')
    ids = set()
    for i, talk in enumerate(data['talkHistory']):
        require(isinstance(talk, dict), f'Message {i} must be an object')
        require(type(talk.get('Id')) is int and talk['Id'] >= 0, f'Message {i}: invalid Id')
        require(talk['Id'] not in ids, f'Message {i}: duplicate Id')
        ids.add(talk['Id'])
        require(type(talk.get('type')) is int and talk['type'] in range(5), f'Message {i}: invalid type')
        require(type(talk.get('flag')) is int and talk['flag'] in range(3), f'Message {i}: invalid flag')
        for field in ('Name', 'Avatar', 'content'):
            require(isinstance(talk.get(field), str), f'Message {i}: {field} must be a string')
        require(bool(talk['content']), f'Message {i}: empty content')
    require(not ids or data['talkId'] > max(ids), 'talkId must exceed all message IDs')
    for i, char in enumerate(data['selectList']):
        require(isinstance(char, dict) and type(char.get('Id')) is int and char['Id'] >= 0,
                f'Character {i}: invalid Id')
        require(isinstance(char.get('Name'), str) and bool(char['Name']), f'Character {i}: missing Name')
        require(isinstance(char.get('Avatar'), str), f'Character {i}: missing Avatar')
    return {'messages': len(data['talkHistory']), 'characters': len(data['selectList']), 'talkId': data['talkId']}


def parse_text(text):
    messages = []
    for number, raw in enumerate(text.splitlines(), 1):
        if not raw.strip():
            continue
        if raw.startswith('|'):
            require(messages, f'Line {number}: continuation has no preceding message')
            require(messages[-1].get('kind') != 'choice', f'Line {number}: use | between choice options')
            messages[-1]['text'] += '\n' + raw[1:]
            continue
        match = re.match(r'^([^：:]+)[：:](.*)$', raw)
        require(match, f'Line {number}: expected speaker: text (use | for continuation)')
        speaker, content = match.group(1).strip(), match.group(2)
        # Remove one optional delimiter space, preserve all other literal content.
        if content.startswith(' '):
            content = content[1:]
        require(content, f'Line {number}: empty message')
        role = SPECIAL.get(norm(speaker))
        if role == 3:
            messages.append({'kind': 'choice', 'options': [p.strip() for p in content.split('|')]})
        elif role in (2, 4):
            messages.append({'kind': 'story' if role == 2 else 'system', 'text': content})
        else:
            messages.append({'speaker': speaker, 'text': content})
    return {'messages': messages}


def make_role(key, spec, rows, used):
    require(isinstance(spec, dict), f'Character {key}: config must be an object')
    if spec.get('custom') is True:
        require('id' not in spec, 'Custom IDs are automatically allocated in 0..99')
        available = [i for i in range(100) if i not in used]
        require(available, 'No free custom character ID in 0..99')
        char = {'Id': available[0], 'Name': spec.get('name', key), 'Avatar': spec.get('avatar', '')}
    else:
        row = find_character(spec.get('id', spec.get('name', key)), rows)
        index = spec.get('avatar_index', 0)
        require(type(index) is int and 0 <= index < len(row['Avatars']), f'Character {key}: invalid avatar_index')
        char = {'Id': row['Id'], 'Name': row['Name'], 'Avatar': spec.get('avatar', row['Avatars'][index])}
    require(isinstance(char['Name'], str) and bool(char['Name']), 'Character name cannot be empty')
    safe_url(char['Avatar'], allow_empty=True)
    used.add(char['Id'])
    return char


def media(message, source_dir):
    if 'path' in message:
        path = Path(message['path'])
        if not path.is_absolute():
            path = source_dir / path
        content = path.read_bytes()
        mime = mimetypes.guess_type(str(path))[0]
        require(mime in {'image/png', 'image/jpeg', 'image/gif', 'image/webp', 'image/bmp'},
                'Supported local media: png/jpeg/gif/webp/bmp')
        require(len(content) <= 1024 * 1024, 'Local image must be <= 1 MiB')
        result = 'data:' + mime + ';base64,' + base64.b64encode(content).decode('ascii')
    else:
        result = message.get('url', '')
        # URL images must match the upstream checkImg suffix (SVG excluded here).
        require(result.startswith('data:image/') or bool(re.search(r'\.(png|jpg|jpeg|gif|webp|bmp)(?:[?#].*)?$', result)),
                'Image/sticker URL must end in a supported image extension or be a data URI')
    safe_url(result)
    return result


def compile_story(source, rows, source_dir, base=None):
    require(isinstance(source, dict) and 'talkHistory' not in source, 'Expected source JSON; native JSON uses validate')
    require(isinstance(source.get('messages'), list) and source['messages'], 'Source needs nonempty messages array')
    configs = source.get('characters', {})
    require(isinstance(configs, dict), 'characters must be an object keyed by speaker')
    result = copy.deepcopy(base) if base is not None else {'talkId': 1, 'talkHistory': [], 'selectList': []}
    if base is not None:
        validate(result)
    used = {r['Id'] for r in result['selectList']}
    # Reserve official IDs before allocating custom roles.
    roles = {}
    for key, spec in configs.items():
        if not isinstance(spec, dict) or spec.get('custom') is not True:
            roles[key] = make_role(key, spec, rows, used)
    for key, spec in configs.items():
        if isinstance(spec, dict) and spec.get('custom') is True:
            roles[key] = make_role(key, spec, rows, used)
    next_id = max([result['talkId'] if base is not None else 0] + [t['Id'] + 1 for t in result['talkHistory']])
    for i, message in enumerate(source['messages']):
        require(isinstance(message, dict), f'Message {i}: expected object')
        kind = message.get('kind', 'text')
        require(kind in KINDS, f'Message {i}: unknown kind {kind!r}')
        speaker = message.get('speaker', '老师')
        require(isinstance(speaker, str), f'Message {i}: speaker must be a string')
        role_type = {'story': 2, 'choice': 3, 'system': 4}.get(kind)
        if role_type is None:
            role_type = SPECIAL.get(norm(speaker), 0) if speaker not in roles else 0
        if role_type == 0:
            if speaker not in roles:
                roles[speaker] = make_role(speaker, {}, rows, used)
            char = roles[speaker]
            name, avatar = char['Name'], char['Avatar']
            if char not in result['selectList']:
                result['selectList'].append(copy.deepcopy(char))
        else:
            name, avatar = message.get('title', NAMES[role_type]), ''
        require(isinstance(name, str), f'Message {i}: title must be a string')
        if kind in ('image', 'sticker'):
            require(role_type in (0, 1), 'Only student/sensei can send media')
            content = media(message, source_dir)
        elif role_type == 3:
            options = message.get('options')
            require(isinstance(options, list) and options and all(isinstance(o, str) and o.strip() and '\n' not in o for o in options),
                    f'Message {i}: choice needs nonempty single-line options')
            content = '\n'.join(html.escape(o, quote=False) for o in options)
        else:
            text = message.get('text')
            require(isinstance(text, str) and text.strip(), f'Message {i}: needs nonempty text')
            # Upstream renders content with v-html, so keep user text literal.
            content = html.escape(text, quote=False)
            content = content.replace('\n', '<br>')
            # Prevent plain URL text from being misidentified as image messages.
            content = content.replace('https://', 'https&#58;//').replace('http://', 'http&#58;//')
            content = content.replace('data:image', 'data&#58;image')
        prev = result['talkHistory'][-1] if result['talkHistory'] else None
        same = prev is not None and (prev['type'], prev['Name'], prev['Avatar']) == (role_type, name, avatar)
        flag = 0 if same and role_type <= 1 else 2
        require(type(message.get('split', False)) is bool, f'Message {i}: split must be boolean')
        if same and role_type <= 1 and message.get('split'):
            flag = 1
        result['talkHistory'].append({'Id': next_id, 'Name': name, 'Avatar': avatar,
                                      'type': role_type, 'flag': flag, 'content': content})
        next_id += 1
    result['talkId'] = max(next_id, 1)
    validate(result)
    return result


def refresh(output, direct=False):
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({})) if direct else urllib.request.build_opener()
    def fetch(url):
        with opener.open(url, timeout=30) as response:
            return json.load(response)
    config = fetch(CONFIG_URL)
    def proxy(url):
        for old, new in config['domain'].items():
            if url.startswith(old):
                url = url.replace(old, new, 1)
        for target, spec in config.get('proxy', {}).items():
            if target in url:
                url = spec['domain'] + urllib.parse.quote(url, safe="~()*!.'-_") + spec['param']
        safe_url(url)
        return url
    students_url = proxy('/api/Momotalk/students.json')
    data = fetch(students_url)
    require(isinstance(data, list) and data, 'Resource server returned no students')
    rows = []
    for row in data:
        name = row['Name'].get('zh') or row['Name'].get('jp') or row['Name'].get('en')
        require(name and row.get('Avatar'), f"Missing name/avatar for {row['Id']}")
        raw_aliases = [*(row.get('Nickname') or []), *row['Name'].values()]
        aliases = {a.strip() for a in raw_aliases if isinstance(a, str) and a.strip()}
        rows.append({'Id': row['Id'], 'Name': name, 'Nickname': sorted(aliases),
                     'Avatars': [proxy(a) for a in row['Avatar']],
                     'School': row.get('School', ''), 'Club': row.get('Club', '')})
    snapshot = {'source': students_url, 'config_source': CONFIG_URL,
                'fetched_at': datetime.now(timezone.utc).isoformat(), 'characters': rows}
    return {'output': write_json(output, snapshot), 'characters': len(rows)}


def main():
    if hasattr(sys.stdout, 'reconfigure'):
        sys.stdout.reconfigure(encoding='utf-8')
        sys.stderr.reconfigure(encoding='utf-8')
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    p = commands.add_parser('compile', help='Convert speaker text or source JSON')
    p.add_argument('--input', required=True)
    p.add_argument('--output', required=True)
    p.add_argument('--catalog', default=str(DEFAULT_CATALOG))
    p.add_argument('--base', help='Append to a native export without rewriting existing content')
    p = commands.add_parser('validate', help='Validate a native editor JSON')
    p.add_argument('file')
    p = commands.add_parser('characters', help='Search offline name/alias/ID/avatar catalog')
    p.add_argument('--query', required=True)
    p.add_argument('--catalog', default=str(DEFAULT_CATALOG))
    p = commands.add_parser('refresh', help='Fetch current public character metadata')
    p.add_argument('--output', required=True)
    p.add_argument('--direct', action='store_true', help='Bypass environment proxy, keep HTTPS verification')
    args = parser.parse_args()
    try:
        if args.command == 'compile':
            path = Path(args.input).resolve()
            require(path != Path(args.output).resolve(), 'Input and output must be different files')
            source = read_json(path) if path.suffix.lower() == '.json' else parse_text(path.read_text(encoding='utf-8-sig'))
            data = compile_story(source, catalog_rows(args.catalog), path.parent, read_json(args.base) if args.base else None)
            output = {'output': write_json(args.output, data), **validate(data)}
        elif args.command == 'validate':
            output = {'valid': True, **validate(read_json(args.file))}
        elif args.command == 'refresh':
            output = refresh(args.output, args.direct)
        else:
            query = norm(args.query)
            output = [r for r in catalog_rows(args.catalog) if any(query in norm(v) for v in [r['Name'], str(r['Id']), *r.get('Nickname', [])])]
        print(json.dumps(output, ensure_ascii=False, indent=2))
    except (ValueError, OSError, KeyError, TypeError, IndexError) as error:
        print('Error: ' + str(error), file=sys.stderr)
        return 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
