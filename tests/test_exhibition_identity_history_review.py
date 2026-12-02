import unittest
from scripts.exhibition_identity import IdentityRegistry
from scripts.exhibition_history_review import review_history

class HistoryReviewTest(unittest.TestCase):
    def test_preservation(self):
        a="c13b2097-03c7-4d8d-9e47-73df7cf8a129"
        b="4a356cd0-cf7d-4cc3-87d0-23e6f9a3bd6e"
        registry=IdentityRegistry([dict(exhibition_id=a),dict(exhibition_id=b)])
        fav={"old":{"title":"X","url":"/exhibition/m/0"},"ambiguous":{"title":"Y"},"alias":{"title":"X"}}
        visited={"old":"2025-01-01","unknown":"2024-01-01"}
        def evidence(key,identity):
            return dict(legacy_key=key,exhibition_id=identity,verified=True,source="reviewed capture")
        result=review_history(fav,visited,[evidence("old",a),evidence("alias",a),evidence("ambiguous",a),evidence("ambiguous",b)],registry)
        self.assertEqual(result["favorites"],fav)
        self.assertEqual(result["visited"],visited)
        self.assertEqual(result["associations"],{"old":a,"alias":a})
        self.assertEqual(result["unresolved"],["ambiguous","unknown"])
        result["favorites"]["old"]["title"]="changed"
        self.assertEqual(fav["old"]["title"],"X")
