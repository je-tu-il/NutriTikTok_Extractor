"""
NutriTikTok Extractor - Backend Server avec Authentification & Gestion des Comptes (Payload JWT)
Port: 8086
"""
import os, sys, json, http.server, socketserver, urllib.parse, urllib.request

PORT = 8086
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, BASE_DIR)

from auth_engine import AuthEngine, handle_auth_routes, get_authenticated_user

auth_engine = AuthEngine(os.path.join(BASE_DIR, "accounts.db"))

RECIPES_DB = {
    "pasta": {
        "title": "One-Pot Pasta Feta & Tomates Roties (TikTok Trend)",
        "base_servings": 2,
        "ingredients": [
            {"name": "Pates Penne / Rigatoni", "amount": 200, "unit": "g", "protein_per_100": 12, "carbs_per_100": 72, "fat_per_100": 1.5, "kcal_per_100": 355},
            {"name": "Bloc de Feta AOP", "amount": 150, "unit": "g", "protein_per_100": 14, "carbs_per_100": 1.0, "fat_per_100": 21.0, "kcal_per_100": 250},
            {"name": "Tomates cerises mures", "amount": 300, "unit": "g", "protein_per_100": 0.9, "carbs_per_100": 3.9, "fat_per_100": 0.2, "kcal_per_100": 18},
            {"name": "Huile d'olive vierge extra", "amount": 25, "unit": "ml", "protein_per_100": 0, "carbs_per_100": 0, "fat_per_100": 100, "kcal_per_100": 884},
            {"name": "Ail & Basilic frais", "amount": 10, "unit": "g", "protein_per_100": 3, "carbs_per_100": 15, "fat_per_100": 0.5, "kcal_per_100": 70}
        ]
    }
}

def handle_get(handler, parsed):
    if parsed.path == "/api/sample_recipe":
        handler.send_response(200)
        handler.send_header("Content-Type", "application/json")
        handler.end_headers()
        handler.wfile.write(json.dumps({"recipe": RECIPES_DB["pasta"]}).encode("utf-8"))
        return True
    
    if parsed.path == "/api/auth/me":
        ok, user_payload = get_authenticated_user(handler, auth_engine)
        if not ok:
            handler.send_response(401)
            handler.send_header("Content-Type", "application/json")
            handler.end_headers()
            handler.wfile.write(json.dumps({"success": False, "error": user_payload}).encode("utf-8"))
            return True
        handler.send_response(200)
        handler.send_header("Content-Type", "application/json")
        handler.end_headers()
        handler.wfile.write(json.dumps({"success": True, "user": user_payload}).encode("utf-8"))
        return True

    return False

def handle_post(handler, parsed, payload):
    # 1. Routes Auth
    if handle_auth_routes(handler, parsed, payload, auth_engine):
        return True

    # 2. Mise a l'echelle recette
    if parsed.path == "/api/scale_recipe":
        auth_header = handler.headers.get("Authorization", "")
        user_info = None
        if "Bearer " in auth_header:
            ok, user_payload = get_authenticated_user(handler, auth_engine)
            if ok:
                user_info = user_payload
                auth_engine.deduct_credits(user_payload["sub"], amount=1)

        target_servings = max(1, int(payload.get("servings", 4)))
        base = RECIPES_DB["pasta"]
        ratio = target_servings / base["base_servings"]
        scaled = []
        tot_p = tot_c = tot_f = tot_kcal = 0
        for ing in base["ingredients"]:
            amt = round(ing["amount"] * ratio, 1)
            p = (amt * ing["protein_per_100"]) / 100
            c = (amt * ing["carbs_per_100"]) / 100
            f = (amt * ing["fat_per_100"]) / 100
            k = (amt * ing["kcal_per_100"]) / 100
            tot_p += p
            tot_c += c
            tot_f += f
            tot_kcal += k
            scaled.append({"name": ing["name"], "amount": amt, "unit": ing["unit"]})
        
        handler.send_response(200)
        handler.send_header("Content-Type", "application/json")
        handler.end_headers()
        handler.wfile.write(json.dumps({
            "title": base["title"],
            "servings": target_servings,
            "ingredients": scaled,
            "macros_total": {"protein_g": round(tot_p, 1), "carbs_g": round(tot_c, 1), "fat_g": round(tot_f, 1), "kcal": round(tot_kcal, 0)},
            "macros_per_serving": {"protein_g": round(tot_p/target_servings, 1), "carbs_g": round(tot_c/target_servings, 1), "fat_g": round(tot_f/target_servings, 1), "kcal": round(tot_kcal/target_servings, 0)},
            "user_authenticated": user_info is not None,
            "user_tier": user_info["tier"] if user_info else "guest"
        }).encode("utf-8"))
        return True
    return False

class CustomHandler(http.server.SimpleHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "Content-Type, Authorization")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        if parsed.path == "/health":
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "healthy", "service": "NutriTikTok_Extractor", "port": PORT, "auth": "enabled"}).encode("utf-8"))
            return
        if handle_get(self, parsed):
            return
        return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        content_len = int(self.headers.get("Content-Length", 0))
        body = self.rfile.read(content_len).decode("utf-8") if content_len > 0 else "{}"
        try:
            payload = json.loads(body)
        except Exception:
            payload = {}
        if handle_post(self, parsed, payload):
            return
        self.send_response(404)
        self.end_headers()

if __name__ == "__main__":
    socketserver.TCPServer.allow_reuse_address = True
    os.chdir(BASE_DIR)
    with socketserver.TCPServer(("", PORT), CustomHandler) as httpd:
        print(f"[NutriTikTok Extractor] Serveur actif avec Auth sur http://localhost:{PORT}")
        httpd.serve_forever()
