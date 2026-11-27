import sqlite3
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import access


class AccessTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.db = lambda: sqlite3.connect(Path(temp.name) / "lia.db")
        access.initialize(self.db)
        self.session = {}

    def test_logout_revokes(self):
        access.start(self.db, self.session)
        previous = self.session.copy()
        self.assertTrue(access.active(self.db, previous))
        access.end(self.db, self.session)
        self.assertFalse(access.active(self.db, previous))

    def test_timeout(self):
        with patch('access.time.time', return_value=1000):
            access.start(self.db, self.session)
        with patch('access.time.time', return_value=1900):
            self.assertFalse(access.active(self.db, self.session))

    def test_challenge_consumed_once(self):
        value = access.issue(self.db, self.session, "unlock")
        previous = self.session.copy()
        self.assertEqual(access.consume(self.db, self.session, "unlock"), value)
        self.assertIsNone(access.consume(self.db, previous, "unlock"))

    def test_purpose_and_expiry(self):
        access.issue(self.db, self.session, "unlock")
        self.assertIsNone(access.consume(self.db, self.session, "register"))
        with patch('access.time.time', return_value=1000):
            access.issue(self.db, self.session, "unlock")
        with patch('access.time.time', return_value=1121):
            self.assertIsNone(access.consume(self.db, self.session, "unlock"))
