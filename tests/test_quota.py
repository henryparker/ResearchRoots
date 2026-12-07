"""Safety gates use temporary synthetic configuration, never real credentials."""
import asyncio
from datetime import datetime,timezone,timedelta
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from researchroots.agent.quota import GeminiQuota,QuotaBlocked

class QuotaTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.root=Path(self.temp.name);self.file=self.root/'quota.json'
        self.env=patch.dict(os.environ,{'RESEARCHROOTS_GEMINI_QUOTA_FILE':str(self.file),'RESEARCHROOTS_STATE_DIR':str(self.root)})
        self.env.start();self.addCleanup(self.env.stop)
        self.data={'model':'test-model','free_only_confirmed':True,'checked_at':datetime.now(timezone.utc).isoformat(),'rpm':5,'tpm':10000,'remaining_requests':3,'reserve_requests':2}
    def write(self):self.file.write_text(json.dumps(self.data))
    def test_missing_evidence_blocks(self):
        with self.assertRaises(QuotaBlocked):GeminiQuota('test-model').status()
    def test_unconfirmed_and_stale_block(self):
        for changes in ({'free_only_confirmed':False},{'checked_at':(datetime.now(timezone.utc)-timedelta(days=2)).isoformat()},{'model':'wrong'}):
            original=dict(self.data);self.data.update(changes);self.write()
            with self.assertRaises(QuotaBlocked):GeminiQuota('test-model').status()
            self.data=original
    def test_reserve_enforced_and_persists(self):
        self.write();asyncio.run(GeminiQuota('test-model').reserve({'public':'test'}))
        with self.assertRaises(QuotaBlocked):asyncio.run(GeminiQuota('test-model').reserve({'public':'test'}))
        self.assertEqual(len(json.loads((self.root/'gemini_requests.json').read_text())['requests']),1)
    def test_tpm_oversize_blocks_before_reserving(self):
        self.data['tpm']=10;self.write()
        with self.assertRaises(QuotaBlocked):asyncio.run(GeminiQuota('test-model').reserve({'public':'test'}))
        self.assertFalse((self.root/'gemini_requests.json').exists())
