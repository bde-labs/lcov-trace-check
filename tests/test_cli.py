import ast
import configparser
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

from cases import CASES

ROOT = Path(__file__).resolve().parent.parent
# Public export adds these publisher files. Other license* names stay forbidden.
PUBLISHER_LICENSE_NAMES = {'license', 'license.md'}


def extra_license_name(name):
    lowered = name.lower()
    if lowered in PUBLISHER_LICENSE_NAMES:
        return False
    return lowered.startswith('license')


def privacy_skip(path, root):
    """Ignore a real .git checkout and publisher .github files.

    A symlink named .git is not ignored. A bad project file still fails.
    """
    rel = path.relative_to(root)
    if '.git' in rel.parts[:-1]:
        return True
    if path.name == '.git' and not path.is_symlink():
        return True
    if rel.parts and rel.parts[0] == '.github':
        return True
    return False


def privacy_problem(root):
    banned = ('@' + 'superficial' + 'SI', 'bigdegen' + 'energy', 'software' + '-factory', 'codex' + '-local', 'rusty' + '-' + 'prod' + '-codex', 'indexer' + '-v3', '/home/' + 'factory')
    for path in root.rglob('*'):
        if privacy_skip(path, root):
            continue
        rel = path.relative_to(root).as_posix()
        if path.is_symlink():
            return 'symlink: ' + rel
        if path.is_file():
            try:
                content = path.read_bytes().decode('utf-8')
            except UnicodeError:
                return 'utf8: ' + rel
            for value in banned:
                if value in content:
                    return 'banned: ' + rel
            if re.search(r'[\w.+-]+@[\w.-]+\.[A-Za-z]{2,}', content):
                return 'email: ' + rel
            if re.search(r'#\d+', content):
                return 'issue: ' + rel
    return None


def run(*args, data=b''):
    return subprocess.run([sys.executable, '-B', '-m', 'lcov_trace_check', *args], input=data, stdout=subprocess.PIPE, stderr=subprocess.PIPE, cwd=ROOT)


class TraceTests(unittest.TestCase):
    def assert_unreadable(self, *args, data=b''):
        result = run(*args, data=data)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b'', b'unreadable\n'))

    def test_usage_no_args(self):
        result = run()
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b'', b'usage: lcov-trace-check FILE\n'))

    def test_usage_two_args(self):
        result = run('a', 'b')
        self.assertEqual((result.returncode, result.stdout, result.stderr), (2, b'', b'usage: lcov-trace-check FILE\n'))

    def test_missing_path(self):
        self.assert_unreadable('missing-file')

    def test_directory(self):
        self.assert_unreadable('.')

    def test_stdin(self):
        _, status, source, expected = CASES[0]
        result = run('-', data=source.encode())
        self.assertEqual((result.returncode, result.stdout.decode(), result.stderr), (int(status), expected, b''))

    def test_nul(self):
        self.assert_unreadable('-', data=bytes([0]))

    def test_bad_utf8(self):
        self.assert_unreadable('-', data=bytes([255]))

    def test_bom(self):
        self.assert_unreadable('-', data=bytes([239, 187, 191]))

    def test_too_big(self):
        self.assert_unreadable('-', data=b'a' * 2097153)

    def test_too_many_lines(self):
        self.assert_unreadable('-', data=b'\n' * 100001)

    def test_line_cap(self):
        self.assert_unreadable('-', data=b'A' * 1025)

    def test_line_exact(self):
        result = run('-', data=b'#' + b'A' * 1023)
        self.assertEqual((result.returncode, result.stdout, result.stderr), (0, b'totals sections=0 da=0 hit=0\nverdict clean\n', b''))

    def test_check_script(self):
        script = (ROOT / 'check').read_text()
        self.assertEqual(subprocess.run(['bash', '-n', 'check'], cwd=ROOT).returncode, 0)
        self.assertIn('cd "$(dirname "$0")"', script)
        self.assertIn('python3 -B -m lcov_trace_check', script)
        self.assertIn('python3 -B -m unittest', script)
        self.assertNotRegex(script, r'(?m)^\s*lcov-trace-check\b')

    def test_packaging(self):
        config = configparser.ConfigParser(interpolation=None)
        config.read(ROOT / 'pyproject.toml')
        project = config['project']
        self.assertEqual(ast.literal_eval(project['requires-python']), '>=3.9')
        self.assertEqual(ast.literal_eval(project['license']), 'MIT')
        self.assertEqual(ast.literal_eval(project['description']), 'Check one saved LCOV tracefile for summary counts, section shape, and bad records.')
        keywords = ast.literal_eval(project['keywords'])
        self.assertTrue(4 <= len(keywords) <= 8)
        self.assertTrue(set(keywords) <= {'lcov', 'coverage', 'tracefile', 'cli', 'summary', 'offline'})
        self.assertEqual(ast.literal_eval(project['dependencies']), [])
        self.assertEqual(ast.literal_eval(config['tool.setuptools']['packages']), ['lcov_trace_check'])
        self.assertEqual(ast.literal_eval(config['project.scripts']['lcov-trace-check']), 'lcov_trace_check.cli:main')
        self.assertEqual(set(ast.literal_eval(v) for v in config['project.urls'].values()), {'https://github.com/bde-labs/lcov-trace-check', 'https://github.com/bde-labs/lcov-trace-check/issues'})
        self.assertNotIn('build-system', config)
        self.assertFalse(any(extra_license_name(p.name) for p in ROOT.iterdir()))

    def test_readme(self):
        readme = (ROOT / 'README.md').read_text()
        self.assertTrue(readme.startswith('Saved LCOV tracefiles can contain inconsistent summaries and malformed records that are easy to miss.\n'))
        for text in ('actions/workflows/checks.yml/badge.svg', 'Python 3.9+', 'Zero dependencies', 'MIT', 'uvx --from git+https://github.com/bde-labs/lcov-trace-check lcov-trace-check', 'pipx install git+https://github.com/bde-labs/lcov-trace-check', 'python3 -B -m lcov_trace_check', 'totals sections=1 da=2 hit=1\nverdict clean', 'What it checks', 'Scope and non-goals', 'Contributing'):
            self.assertIn(text, readme)
        self.assertNotRegex(readme, r'#\d|/issues/\d')

    def test_privacy(self):
        self.assertIsNone(privacy_problem(ROOT))

    def test_publisher_license_names(self):
        self.assertFalse(extra_license_name('LICENSE'))
        self.assertFalse(extra_license_name('LICENSE.md'))
        self.assertTrue(extra_license_name('license.txt'))
        self.assertTrue(extra_license_name('LICENSE.rst'))

    def test_git_directory_nul_is_ignored(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            git_dir = root / '.git'
            git_dir.mkdir()
            (git_dir / 'index').write_bytes(b'\0\xad')
            (root / 'README.md').write_text('ok\n', encoding='utf-8')
            self.assertIsNone(privacy_problem(root))

    def test_git_file_is_ignored(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            (root / '.git').write_text('gitdir: ../other\n', encoding='utf-8')
            (root / 'README.md').write_text('ok\n', encoding='utf-8')
            self.assertIsNone(privacy_problem(root))

    def test_git_symlink_is_rejected(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            target = root / 'outside'
            target.mkdir()
            (target / 'index').write_bytes(b'\0')
            (root / '.git').symlink_to(target, target_is_directory=True)
            self.assertEqual(privacy_problem(root), 'symlink: .git')

    def test_project_file_bad_utf8_fails(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            (root / 'bad.txt').write_bytes(b'xxxxxxxxxxxx\xad')
            self.assertEqual(privacy_problem(root), 'utf8: bad.txt')

    def test_publisher_github_metadata_is_ignored(self):
        with tempfile.TemporaryDirectory(dir=ROOT) as tmp:
            root = Path(tmp)
            github = root / '.github'
            github.mkdir()
            (github / 'CODEOWNERS').write_text('* @' + 'bigdegen' + 'energy\n', encoding='utf-8')
            (root / 'LICENSE').write_text('MIT\n', encoding='utf-8')
            (root / 'README.md').write_text('ok\n', encoding='utf-8')
            self.assertIsNone(privacy_problem(root))

    def test_no_pyc(self):
        self.assertEqual(list(ROOT.rglob('__pycache__')), [])
        self.assertEqual(list(ROOT.rglob('*.pyc')), [])

    def test_orphan_is_immediate(self):
        result = run('-', data=b'SF:a\nFNDA:1,x\nFN:1,x\nFNF:1\nFNH:1\nend_of_record\n')
        self.assertIn(b'2 a fnda-orphan x\n', result.stdout)
        self.assertEqual(result.returncode, 1)

    def test_empty_da_fields(self):
        for value in (',1', '1,', '1,1,,'):
            result = run('-', data=('SF:a\nDA:' + value + '\nend_of_record\n').encode())
            self.assertIn(b'bad-da', result.stdout)


def example_test(name, status, source, expected):
    def test(self):
        data = source.replace('\n', '\r\n') if name == 'crlf' else source
        result = run('-', data=data.encode())
        self.assertEqual((result.returncode, result.stdout.decode(), result.stderr), (int(status), expected, b''))
    return test


for case in CASES:
    setattr(TraceTests, 'test_' + case[0].replace('-', '_'), example_test(*case))
