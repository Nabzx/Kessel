"""Reject changed selection, hidden teacher use and unearned qualification."""

import copy
import importlib.util
from pathlib import Path
import unittest
from unittest.mock import patch

PATH = Path(__file__).resolve().parents[1] / 'verify-complete-cycle-imitation.py'
SPEC = importlib.util.spec_from_file_location('cycle_receipts', PATH)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


class CompleteCycleReceipts(unittest.TestCase):
    def reject_report_change(self, mutate, message):
        original = MODULE.read
        def read(name):
            value = copy.deepcopy(original(name))
            if name == 'report.json':
                mutate(value)
            return value
        with patch.object(MODULE, 'read', side_effect=read):
            with self.assertRaisesRegex(ValueError, message):
                MODULE.verify()

    def test_rejects_admission_from_negative_result(self):
        self.reject_report_change(lambda r: r.update(admitted=True), 'unsupported admission')

    def test_rejects_unreported_teacher_queries(self):
        self.reject_report_change(lambda r: r.update(new_teacher_queries=0), 'teacher cost omitted')

    def test_rejects_changed_validation_selection(self):
        self.reject_report_change(lambda r: r['selection'].update(round=3), 'selection changed')

    def test_rejects_teacher_at_learner_evaluation(self):
        self.reject_report_change(lambda r: r['rounds'][0]['validation'].update(teacher_queries=1), 'summary changed|teacher entered')

    def test_rejects_removed_failed_round(self):
        self.reject_report_change(lambda r: r['rounds'].pop(), 'round allocation')

    def test_rejects_relabelled_teacher_collection(self):
        self.reject_report_change(lambda r: r['rounds'][1]['collection'].update(learner_only=True), 'collection summary')


if __name__ == '__main__':
    unittest.main()
