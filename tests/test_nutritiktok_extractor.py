import unittest
import os
import sys

BASE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, BASE_DIR)

import server
from auth_engine import AuthEngine

class TestNutriTikTok(unittest.TestCase):
    def setUp(self):
        self.test_db = os.path.join(BASE_DIR, "test_accounts.db")
        if os.path.exists(self.test_db):
            os.remove(self.test_db)
        self.auth = AuthEngine(self.test_db)

    def tearDown(self):
        if os.path.exists(self.test_db):
            os.remove(self.test_db)

    def test_recipe_db(self):
        self.assertIn("pasta", server.RECIPES_DB)

    def test_user_auth_and_nutrition_payload(self):
        # 1. Register user
        ok, res = self.auth.register("gourmet@tiktok.fr", "Foodie2026!", "ChefTikTok")
        self.assertTrue(ok)
        self.assertIn("token", res)
        self.assertEqual(res["user"]["email"], "gourmet@tiktok.fr")

        # 2. Verify token payload
        ok_v, payload = self.auth.verify_token(res["token"])
        self.assertTrue(ok_v)
        self.assertEqual(payload["email"], "gourmet@tiktok.fr")
        self.assertEqual(payload["tier"], "free")

if __name__ == "__main__":
    unittest.main()
