import unittest
from unittest.mock import patch
from bs4 import BeautifulSoup
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_identity_bootstrap import bootstrap
from scripts.exhibition_identity_preview import preview_app

class VenueGroupsTest(unittest.TestCase):
    def test_groups(self):
        rows=[dict(museum="m",title_zh=state,dates=dates) for state,dates in [
            ("current","2026.11.01 – 2026.11.29"),
            ("upcoming","2026.11.30 – 2026.12.01"),
            ("ended","2026.11.01 – 2026.11.28"),
            ("unknown","")]]
        records,rejected=bootstrap(rows)
        self.assertFalse(rejected)
        from datetime import date
        from scripts.exhibition_identity_eligibility import viewing_state
        with patch("scripts.exhibition_identity_eligibility.viewing_state",side_effect=lambda r,p:viewing_state(r,p,date(2026,11,29))):
            client=preview_app(lambda:IdentityRegistry(records),lambda:{"museums":[{"id":"m","name":{"zh":"M"}}]},lambda *a,**k:"").test_client()
            for lang,labels in [("zh",["展出中","即將展出","過往展覽","展期未確認"]),("ja",["開催中","開催予定","過去の展示","会期未確認"]),("en",["On view","Upcoming","Past exhibitions","Dates unconfirmed"])]:
                response=client.get("/venue/m?lang="+lang)
                self.assertEqual(response.status_code,200)
                soup=BeautifulSoup(response.data,"html.parser")
                self.assertEqual([h.get_text() for h in soup.select("section h2")],labels)
                self.assertEqual([s["data-state"] for s in soup.select("section")],["current","upcoming","ended","unknown"])
                self.assertEqual(len(soup.select("section article a")),4)
