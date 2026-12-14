"""Offline behavioral checks, no browser/user data touched."""
import copy
import html
import json
from pathlib import Path
import shutil
import uuid
import unittest

import momotalk as m


class CompilerTests(unittest.TestCase):
    def setUp(self):
        self.folder = Path.cwd() / ('momotalk-test-' + uuid.uuid4().hex)
        self.folder.mkdir()
        self.rows = [{'Id': 13010, 'Name': '优香', 'Nickname': ['Yuuka'],
                      'Avatars': ['https://example.com/yuuka.png']}]

    def tearDown(self):
        if self.folder.resolve().parent != Path.cwd().resolve():
            raise RuntimeError('Test cleanup must stay inside the working directory')
        shutil.rmtree(self.folder)

    def compile(self, source, base=None):
        return m.compile_story(source, self.rows, self.folder, base)

    def test_manual_literal_text_and_continuation(self):
        source = m.parse_text('优香：原文 **星号** <script> & 时间 12:30\n|第二行\n老师：好的\n回复：选项 A | 选项 B\n事件：标题\n系统：结束')
        data = self.compile(source)
        self.assertEqual([t['type'] for t in data['talkHistory']], [0, 1, 3, 2, 4])
        content = data['talkHistory'][0]['content']
        self.assertEqual(html.unescape(content.replace('<br>', '\n')), '原文 **星号** <script> & 时间 12:30\n第二行')
        self.assertNotIn('<script>', content)
        self.assertEqual(data['talkHistory'][2]['content'], '选项 A\n选项 B')
        self.assertEqual(data['selectList'][0]['Id'], 13010)

    def test_avatar_grouping_and_explicit_split(self):
        data = self.compile({'messages': [{'speaker': '优香', 'text': str(i), 'split': i == 2} for i in range(3)]})
        self.assertEqual([t['flag'] for t in data['talkHistory']], [2, 0, 1])

    def test_append_preserves_base_and_source(self):
        base = self.compile(m.parse_text('优香：旧剧情'))
        base['talkHistory'][0]['content'] = '<span style="color:red">旧剧情</span>'
        source = m.parse_text('优香：续写\n老师：完成')
        original_base, original_source = copy.deepcopy(base), copy.deepcopy(source)
        data = self.compile(source, base)
        self.assertEqual(data['talkHistory'][0], original_base['talkHistory'][0])
        self.assertEqual(base, original_base)
        self.assertEqual(source, original_source)
        self.assertEqual([t['Id'] for t in data['talkHistory']], [0, 1, 2])
        self.assertEqual(data['talkHistory'][1]['flag'], 0)
        self.assertEqual(data['talkId'], 3)

    def test_unknown_ambiguous_and_invalid_inputs_rejected(self):
        for source in [{'messages': []}, m.parse_text('未知学生：你好'),
                       {'messages': [{'kind': 'choice', 'options': ['']}]},
                       {'messages': [{'speaker': '老师', 'text': 'a', 'split': 'yes'}]}]:
            with self.subTest(source=source), self.assertRaises(ValueError):
                self.compile(source)
        ambiguous = self.rows + [{'Id': 10108, 'Name': '优香（睡衣）', 'Nickname': ['Yuuka'], 'Avatars': ['https://example.com/a.png']}]
        with self.assertRaisesRegex(ValueError, 'Ambiguous'):
            m.find_character('Yuuka', ambiguous)
        blank_nick = self.rows + [{'Id': 10143, 'Name': '瞬（泳装）', 'Nickname': ['  ', ''], 'Avatars': ['https://example.com/b.png']}]
        with self.assertRaisesRegex(ValueError, 'cannot be empty'):
            m.find_character('   ', blank_nick)
        with self.assertRaises(ValueError):
            m.parse_text('没有角色的正文')
        with self.assertRaises(ValueError):
            m.validate({'talkId': 0, 'talkHistory': [], 'selectList': []})

    def test_custom_ids_do_not_collide_and_reserved_names_work(self):
        base = self.compile({'characters': {'A': {'custom': True}}, 'messages': [{'speaker': 'A', 'text': '旧'}]})
        data = self.compile({'characters': {'老师': {'custom': True}}, 'messages': [{'speaker': '老师', 'text': '原创'}]}, base)
        self.assertEqual([c['Id'] for c in data['selectList']], [0, 1])
        self.assertEqual(data['talkHistory'][-1]['type'], 0)

    def test_image_embedding_and_literal_url(self):
        png = self.folder / 'pic.png'
        png.write_bytes(bytes.fromhex('89504e470d0a1a0a'))
        data = self.compile({'messages': [{'kind': 'image', 'path': 'pic.png'},
                                         {'text': 'https://example.com/pic.png'}]})
        self.assertTrue(data['talkHistory'][0]['content'].startswith('data:image/png;base64,'))
        self.assertNotIn('https://', data['talkHistory'][1]['content'])
        self.assertEqual(html.unescape(data['talkHistory'][1]['content']), 'https://example.com/pic.png')
        png.write_bytes(b'x' * (1024 * 1024 + 1))
        with self.assertRaisesRegex(ValueError, '1 MiB'):
            self.compile({'messages': [{'kind': 'image', 'path': 'pic.png'}]})
        with self.assertRaises(ValueError):
            self.compile({'messages': [{'kind': 'sticker', 'url': 'javascript:alert(1)'}]})

    def test_validator_rejects_duplicate_ids_and_stale_counter(self):
        data = self.compile(m.parse_text('老师：一\n老师：二'))
        data['talkHistory'][1]['Id'] = 0
        with self.assertRaisesRegex(ValueError, 'duplicate'):
            m.validate(data)
        data['talkHistory'][1]['Id'] = 1
        data['talkId'] = 1
        with self.assertRaisesRegex(ValueError, 'exceed'):
            m.validate(data)

    def test_overwrite_keeps_exact_backup(self):
        path = self.folder / 'story.json'
        path.write_text('{"original":true}', encoding='utf-8')
        m.write_json(path, {'new': True})
        backups = list(self.folder.glob('story.json.*.bak'))
        self.assertEqual(len(backups), 1)
        self.assertEqual(backups[0].read_text(encoding='utf-8'), '{"original":true}')
        self.assertEqual(json.loads(path.read_text(encoding='utf-8')), {'new': True})


if __name__ == '__main__':
    unittest.main()
