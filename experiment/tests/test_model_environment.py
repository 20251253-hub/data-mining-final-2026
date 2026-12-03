"""The local digest subprocess must not inherit the provider credential."""

import os
import unittest
from unittest.mock import patch

from skill import run_solar_report


class ModelEnvironmentTests(unittest.TestCase):
    def test_digest_child_loses_key_without_changing_parent_authentication(self):
        with patch.dict(os.environ, {'UPSTAGE_API_KEY': 'test-only-placeholder',
                                     'PYTHONPATH': 'test-local-guard'}, clear=True):
            with patch.object(run_solar_report.subprocess, 'run') as child:
                run_solar_report.rebuild_digest()
            self.assertEqual(os.environ['UPSTAGE_API_KEY'], 'test-only-placeholder')
            call = child.call_args
            self.assertNotIn('UPSTAGE_API_KEY', call.kwargs['env'])
            self.assertEqual(call.kwargs['env']['PYTHONPATH'], 'test-local-guard')
            self.assertEqual(call.args[0][-1], str(run_solar_report.ROOT/'skill/build_report_digest.py'))
            self.assertTrue(call.kwargs['check'])


if __name__ == '__main__':
    unittest.main()
