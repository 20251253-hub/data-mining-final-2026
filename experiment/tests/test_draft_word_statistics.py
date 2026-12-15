"""Draft word counts are checked separately from manuscript acceptance."""

from copy import deepcopy
import unittest

from experiment.tests.test_clinical_context_v9 import fixture_digest, synthetic_content
from skill import run_solar_report as writer


class DraftWordStatisticsTests(unittest.TestCase):
    def setUp(self):
        self.digest = fixture_digest()
        self.frozen = writer.json_bytes(self.digest)
        self.content = synthetic_content(9, self.digest)

    def diagnostics(self, content):
        return writer.draft_diagnostics(writer.json_bytes(content), self.frozen)

    def test_diagnostic_counts_only_authored_prose_and_counts_notes_once(self):
        sample = deepcopy(self.content)
        sample['abstract'] = 'An abstract, with punctuation.'
        for number, section in enumerate(sample['sections'], 1):
            section['paragraphs'][0]['text'] = ' '.join(['word'] * number)
        sample['sections'][0]['paragraphs'].append({'text': 'Two more.', 'citation_ids': []})
        sample['sections'][5]['design_notes'] = {
            'data_status': 'No data.', 'adjustment': 'Adjust for covariates.', 'interpretation': 'Interpret carefully.',
        }
        sample['sections'][3]['table']['rows'][0]['observed_finding'] = 'Not counted in caption or table prose.'
        sample['sections'][2]['figures'][0]['caption'] = 'Nor are caption words counted in the narrative budget.'
        result = self.diagnostics(sample)
        self.assertEqual(result['schema_version'], 3)
        self.assertEqual(result['narrative_word_counts'], {
            'abstract_words': 4, 'section_paragraph_words': [3, 2, 3, 4, 5, 6], 'paragraphs_words': 23,
            'design_notes_words': 7, 'combined_words': 30, 'target_words': {'min': 1200, 'max': 1350},
        })

    def test_unparseable_or_incomplete_counts_are_unavailable(self):
        malformed = writer.draft_diagnostics(b'{unfinished JSON', self.frozen)
        self.assertEqual(malformed['status'], 'invalid_json')
        self.assertIsNone(malformed.get('narrative_word_counts', 'missing'))
        variants = [
            {'schema_version': 9},
            {**self.content, 'schema_version': 8},
            {**self.content, 'abstract': ''},
            {**self.content, 'sections': self.content['sections'][:-1]},
        ]
        for damaged, key, value in ((0, 'paragraphs', []), (3, 'paragraphs', [{'text': 12}]),
                                    (5, 'design_notes', {'data_status': 'Only one design note.'})):
            changed = deepcopy(self.content)
            changed['sections'][damaged][key] = value
            variants.append(changed)
        for variant in variants:
            self.assertIsNone(self.diagnostics(variant).get('narrative_word_counts', 'missing'))

    def test_large_word_count_with_no_other_issues_still_passes(self):
        self.content['sections'][1]['paragraphs'][0]['text'] += ' ' + 'advisory ' * 1400
        result = self.diagnostics(self.content)
        self.assertEqual(result['status'], 'pass')
        count = result['narrative_word_counts']
        self.assertGreater(count['combined_words'], count['target_words']['max'])
        self.assertEqual(result['issues'], [])
