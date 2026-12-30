import sqlite3, tempfile, os, unittest, json
from pathlib import Path
from unittest.mock import patch
from agent.incidents import scan


class Incidents(unittest.IsolatedAsyncioTestCase):
    async def test_open_incident(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = sqlite3.connect(tmp + "/pulse")
            db.executescript("""
        create table monitors(id,name,enabled);
        create table incidents(id,monitor_id,opened_at,resolved_at);
        create table checks(monitor_id,ok,checked_at);
        insert into monitors values(1,'Checkout',1);
        insert into incidents values(1,1,datetime('now'),null);
        insert into checks values(1,0,datetime('now'));
        """)
            db.close()
            with patch.dict(os.environ, ATLAS_PULSE_DB=tmp + "/pulse"):
                await scan(Path(tmp))
                await scan(Path(tmp))
            files = list(Path(tmp).glob("*.json"))
            self.assertEqual(len(files), 1)
            self.assertIn("Checkout", json.loads(files[0].read_text())["answer"])
