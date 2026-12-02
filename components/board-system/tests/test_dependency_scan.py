"""Dependency reads stay bounded without charging unused historical images."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
import uuid
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'lib'))
import freq_board as board
import freq_board_dependencies as dependencies
import freq_board_transaction as tx
from freq_board_inspect import regular as inspection_regular


class DependencyScanTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.project = self.root / 'board/projects/TEST'
        for status in board.STATUSES:
            (self.project / status).mkdir(parents=True)
        (self.project / 'active/finn').mkdir()
        self.env = patch.dict(os.environ, {
            'FREQ_BOARD_TESTING': '1', 'FREQ_BOARD_ROOT': str(self.root / 'board'),
            'FREQ_BOARD_AGENT': 'finn'})
        self.env.start()
        tx.CONTEXT.clear()
        self.dependent = self.project / 'blocked/Dependent.md'
        self.dependent.write_text(board.set_blocked_reason('# Dependent\n', 'Waiting for prerequisite'))
        self.prerequisite = self.project / 'ready/Prerequisite.md'
        self.prerequisite.write_text('# Prerequisite\n')
        history = self.project / 'archive/Historical.md'
        history.write_text('# Historical\n' + 'x' * 128 * 1024)
        result = tx.transition(self.project, board.task_location(self.project, history),
                               'archive', '# Historical\n')
        self.history = tx.journal_root(self.project) / result['operation_id']
        self.links = [{'project': 'TEST', 'task_id': tx.identity(self.project, 'Prerequisite'),
                       'title': 'Prerequisite', 'scope': 'Required infrastructure result'}]

    def tearDown(self):
        tx.CONTEXT.clear()
        self.env.stop()
        self.temp.cleanup()

    def command(self, *args):
        results = []
        with patch.object(dependencies, 'output', side_effect=results.append):
            dependencies.run(list(args))
        self.assertEqual(len(results), 1)
        return results[0]

    def set_links(self, **kwargs):
        return self.command('set', 'TEST', '--title', 'Dependent',
                            '--expected-revision', tx.revision(self.project, self.dependent),
                            '--links', json.dumps(self.links), **kwargs)

    def test_large_retained_history_allows_list_set_and_committed_review(self):
        before = (self.history / 'before.bin').read_bytes()
        with patch.object(dependencies, 'MAX_SCAN_BYTES', 32768):
            self.assertEqual(self.command('list', 'TEST')['candidates'], [])
            result = self.set_links()
            candidate = self.command('list', 'TEST')['candidates'][0]
            self.assertEqual(candidate['state'], 'needs_reassessment')
            self.command('review', 'TEST', '--title', 'Dependent',
                         '--expected-revision', result['revision'],
                         '--fingerprint', candidate['fingerprint'])
            self.assertEqual(self.command('list', 'TEST')['candidates'][0]['state'],
                             'reviewed_unchanged')
        self.assertEqual((self.history / 'before.bin').read_bytes(), before)
        self.assertTrue(self.dependent.exists())
        self.assertTrue(self.prerequisite.exists())

    def test_exhausted_analysis_refuses_before_transaction_creation(self):
        before = self.dependent.read_bytes()
        journals = set(tx.journal_root(self.project).iterdir())
        with patch.object(dependencies, 'MAX_SCAN_BYTES', 1):
            with self.assertRaises(ValueError):
                self.set_links()
        self.assertEqual(self.dependent.read_bytes(), before)
        self.assertEqual(set(tx.journal_root(self.project).iterdir()), journals)

    def test_referenced_review_images_are_charged_not_skipped(self):
        self.set_links()
        self.dependent.write_text(self.dependent.read_text() + 'x' * 65536)
        candidate = self.command('list', 'TEST')['candidates'][0]
        self.command('review', 'TEST', '--title', 'Dependent',
                     '--expected-revision', tx.revision(self.project, self.dependent),
                     '--fingerprint', candidate['fingerprint'])
        metadata, _ = dependencies.parse(self.dependent.read_text())
        small = board.set_blocked_reason('# Dependent\n', 'Still waiting')
        small += dependencies.BEGIN + '\n' + dependencies.encoded(metadata) + '\n' + dependencies.END + '\n'
        tx.CONTEXT.clear()
        tx.transition(self.project, board.task_location(self.project, self.dependent), 'blocked', small)
        with patch.object(dependencies, 'MAX_SCAN_BYTES', 32768):
            with self.assertRaisesRegex(ValueError, 'byte scan bound exceeded'):
                self.command('list', 'TEST')

    def test_aborted_before_prepare_validation_remains_bounded(self):
        folder = tx.journal_root(self.project) / str(uuid.uuid4())
        folder.mkdir()
        image = b'x' * 65536
        (folder / 'before.bin').write_bytes(image)
        value = {'operation_id': folder.name, 'project': 'TEST',
                 'files': {'before.bin': hashlib.sha256(image).hexdigest()}, 'state': 'NOT_PREPARED'}
        fingerprint = hashlib.sha256(json.dumps(value, sort_keys=True, separators=(',', ':')).encode()).hexdigest()
        (folder / 'aborted.json').write_text(json.dumps({
            'state': 'ABORTED_BEFORE_PREPARE', 'snapshot_sha256': fingerprint}))
        with patch.object(dependencies, 'MAX_SCAN_BYTES', 32768):
            with self.assertRaisesRegex(ValueError, 'byte scan bound exceeded'):
                self.command('list', 'TEST')

    def test_oversized_unused_image_is_still_refused(self):
        with (self.history / 'before.bin').open('r+b') as stream:
            stream.truncate(tx.MAX_BYTES + 1)
        with self.assertRaisesRegex(ValueError, 'file byte bound exceeded'):
            self.command('list', 'TEST')

    def test_entry_and_path_safety_limits_remain(self):
        with patch.object(dependencies, 'MAX_SCAN_ENTRIES', 1):
            with self.assertRaisesRegex(ValueError, 'entry bound exceeded'):
                self.command('list', 'TEST')
        link = self.history / 'link'
        link.symlink_to(self.prerequisite)
        with self.assertRaisesRegex(ValueError, 'symlink'):
            self.command('list', 'TEST')
        link.unlink()
        fifo = self.history / 'fifo'
        os.mkfifo(fifo)
        with self.assertRaisesRegex(ValueError, 'nonregular'):
            self.command('list', 'TEST')

    def test_stale_revision_and_peer_ownership_still_refuse(self):
        before = self.dependent.read_bytes()
        with self.assertRaisesRegex(ValueError, 'Authority or revision conflict'):
            self.command('set', 'TEST', '--title', 'Dependent',
                         '--expected-revision', '0' * 64, '--links', json.dumps(self.links))
        destination = self.project / 'active/finn/Dependent.md'
        self.dependent.rename(destination)
        (self.project / 'active/jarvis').mkdir()
        with patch.dict(os.environ, {'FREQ_BOARD_AGENT': 'jarvis'}):
            with self.assertRaisesRegex(ValueError, 'Authority or revision conflict'):
                self.command('set', 'TEST', '--title', 'Dependent',
                             '--expected-revision', tx.revision(self.project, destination),
                             '--links', json.dumps(self.links))
        self.assertEqual(destination.read_bytes(), before)

    def test_read_budget_counts_imported_aliases_and_resets_after_failure(self):
        path = self.root / 'bytes'
        path.write_bytes(b'abcd')
        with self.assertRaisesRegex(ValueError, 'byte scan bound exceeded'):
            with tx.bounded_reads(6):
                self.assertEqual(inspection_regular(path), b'abcd')
                tx.regular(path)
        self.assertEqual(tx.regular(path), b'abcd')

    def test_growth_after_stat_cannot_bypass_actual_byte_budget(self):
        path = self.root / 'growing'
        path.write_bytes(b'a')
        original = os.fstat
        def grow(fd):
            before = original(fd)
            path.write_bytes(b'abcdef')
            return before
        with patch.object(tx.os, 'fstat', side_effect=grow):
            with self.assertRaisesRegex(ValueError, 'byte scan bound exceeded'):
                with tx.bounded_reads(3):
                    tx.regular(path)

    def test_blocked_reason_reuses_bounded_content(self):
        with patch.object(board, 'read_text', side_effect=AssertionError('unbudgeted reread')):
            self.assertEqual(self.command('list', 'TEST')['candidates'], [])


if __name__ == '__main__':
    unittest.main()
