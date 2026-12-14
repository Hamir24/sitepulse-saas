"""
Serveur Web & API Backend pour SitePulse AI SaaS — Version 2 (Espace Membre & Multi-Comptes).
100% Python Standard Library.
Gère l'authentification (sessions sécurisées), l'espace client privé et les audits en direct.
"""

import os
import sys
import json
import re
import urllib.parse
import ipaddress
from http.server import ThreadingHTTPServer, SimpleHTTPRequestHandler
from audit_engine import run_audit
import ai_insights
from mailer import send_audit_email
import db
import time
import threading

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

PORT = int(os.environ.get("PORT", 8080))
try:
    TRUSTED_PROXY_COUNT = max(0, min(int(os.environ.get("TRUSTED_PROXY_COUNT", "0")), 10))
except ValueError:
    TRUSTED_PROXY_COUNT = 0
BASE_DIR = os.path.dirname(os.path.abspath(__file__))

# Seuls ces fichiers sont accessibles publiquement (tout le reste = 404)
PUBLIC_FILES = {"/", "/index.html", "/manifest.json", "/success.html"}

# Limiteur de requêtes simple (par adresse IP)
_HITS = {}
_HITS_LOCK = threading.Lock()

def too_many_requests(key, limit, window_seconds):
    now = time.time()
    with _HITS_LOCK:
        recent = [t for t in _HITS.get(key, []) if now - t < window_seconds]
        limited = len(recent) >= limit
        if not limited:
            recent.append(now)
        _HITS[key] = recent
        if len(_HITS) > 1000:
            stale = [
                hit_key for hit_key, timestamps in _HITS.items()
                if not timestamps or now - timestamps[-1] >= 3600
            ]
            for hit_key in stale:
                _HITS.pop(hit_key, None)
        return limited


class BoundedThreadingHTTPServer(ThreadingHTTPServer):
    """Serve independent requests concurrently with a small thread ceiling."""
    daemon_threads = True
    request_queue_size = 32

    def __init__(self, *args, max_threads=32, **kwargs):
        self._request_slots = threading.BoundedSemaphore(max_threads)
        super().__init__(*args, **kwargs)

    def process_request(self, request, client_address):
        self._request_slots.acquire()
        try:
            super().process_request(request, client_address)
        except BaseException:
            self._request_slots.release()
            raise

    def process_request_thread(self, request, client_address):
        try:
            super().process_request_thread(request, client_address)
        finally:
            self._request_slots.release()

class SaaSHandler(SimpleHTTPRequestHandler):
    def __init__(self, *args, **kwargs):
        super().__init__(*args, directory=BASE_DIR, **kwargs)

    def send_head(self):
        # Sécurité : on ne sert que les fichiers publics (pas la base de données, ni le code)
        path = urllib.parse.urlparse(self.path).path
        if path not in PUBLIC_FILES:
            self.send_error(404, "Not found")
            return None
        return super().send_head()

    def _client_ip(self):
        # Only trust the address before an explicitly configured number of proxy hops.
        # This skips any caller-supplied X-Forwarded-For prefix.
        if TRUSTED_PROXY_COUNT:
            forwarded = self.headers.get("X-Forwarded-For", "")
            chain = [address.strip() for address in forwarded.split(",") if address.strip()]
            if len(chain) > TRUSTED_PROXY_COUNT:
                candidate = chain[-TRUSTED_PROXY_COUNT - 1]
                try:
                    return ipaddress.ip_address(candidate).compressed
                except ValueError:
                    pass
        return self.client_address[0]

    def _rate_limited(self, name, limit, window_seconds):
        if too_many_requests(f"{name}:{self._client_ip()}", limit, window_seconds):
            self._send_json({"success": False, "error": "Trop de tentatives. Réessaie plus tard."}, 429)
            return True
        return False

    def _send_json(self, data, status=200):
        self.send_response(status)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.end_headers()
        self.wfile.write(json.dumps(data, ensure_ascii=False).encode("utf-8"))

    def end_headers(self):
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "strict-origin-when-cross-origin")
        self.send_header("Permissions-Policy", "camera=(), microphone=(), geolocation=()")
        super().end_headers()

    def _get_auth_user(self):
        auth_header = self.headers.get("Authorization", "")
        if auth_header.startswith("Bearer "):
            token = auth_header[7:].strip()
            return db.get_user_from_token(token), token
        return None, None

    def _read_json_body(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
        except (TypeError, ValueError):
            return {}
        if length <= 0:
            return {}
        if length > 1024 * 1024:
            return None
        try:
            data = json.loads(self.rfile.read(length).decode("utf-8"))
            return data if isinstance(data, dict) else {}
        except Exception:
            return {}

    def do_OPTIONS(self):
        self.send_response(204)
        self.send_header("Allow", "GET, POST, OPTIONS")
        self.end_headers()

    def do_GET(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path

        if path == "/" or path == "/index.html":
            return super().do_GET()
            
        elif path == "/api/me":
            user, _ = self._get_auth_user()
            if not user:
                return self._send_json({"authenticated": False}, 401)
            return self._send_json({"authenticated": True, "user": user})

        elif path == "/api/my-sites":
            user, _ = self._get_auth_user()
            if not user:
                return self._send_json({"error": "Non authentifié"}, 401)
            is_admin = (user["role"] == "admin")
            sites = db.get_user_sites(user["id"], is_admin=is_admin)
            return self._send_json({"sites": sites, "is_admin": is_admin})

        elif path.startswith("/api/my-sites/") and path.endswith("/history"):
            user, _ = self._get_auth_user()
            if not user:
                return self._send_json({"error": "Non authentifié"}, 401)
            parts = path.strip("/").split("/")
            if len(parts) != 4 or parts[0:2] != ["api", "my-sites"] or parts[3] != "history":
                return self._send_json({"error": "Site introuvable."}, 404)
            try:
                site_id = int(parts[2])
            except ValueError:
                return self._send_json({"error": "Site introuvable."}, 404)
            history = db.get_site_audit_history(
                site_id, user["id"], is_admin=(user["role"] == "admin"), limit=30
            )
            if history is None:
                return self._send_json({"error": "Site introuvable."}, 404)
            return self._send_json({"history": history})

        elif path == "/api/config":
            cfg_path = os.path.join(BASE_DIR, "config.json")
            cfg_data = {}
            if os.path.exists(cfg_path):
                try:
                    with open(cfg_path, "r", encoding="utf-8") as f:
                        cfg_data = json.load(f)
                except Exception:
                    pass
            # Only expose valid live Stripe Payment Links. Test links never reach clients.
            stripe_settings = cfg_data.get("stripe_settings", {})
            if not isinstance(stripe_settings, dict):
                stripe_settings = {}
            stripe_env = {
                "starter_payment_url": "STRIPE_STARTER_URL",
                "pro_payment_url": "STRIPE_PRO_URL",
                "agency_payment_url": "STRIPE_AGENCY_URL",
            }
            public_stripe = {}
            for setting, env_name in stripe_env.items():
                raw_payment_url = os.environ.get(env_name) or stripe_settings.get(setting) or ""
                payment_url = raw_payment_url.strip() if isinstance(raw_payment_url, str) else ""
                if (
                    not payment_url.lower().startswith("https://buy.stripe.com/")
                    or "test_" in payment_url.lower()
                ):
                    payment_url = ""
                public_stripe[setting] = payment_url

            return self._send_json({
                "stripe": public_stripe,
                "payments_available": any(public_stripe.values()),
                "general": cfg_data.get("general", {}),
                "ai_available": ai_insights.is_enabled()
            })

        elif path == "/api/clients":
            # Compatibilité V1 — réservé aux utilisateurs connectés
            user, _ = self._get_auth_user()
            if not user:
                return self._send_json({"error": "Non authentifié"}, 401)
            sites = db.get_user_sites(user["id"], is_admin=(user["role"] == "admin"))
            return self._send_json({"clients": sites})

        else:
            return super().do_GET()

    def do_POST(self):
        parsed = urllib.parse.urlparse(self.path)
        path = parsed.path
        body = self._read_json_body()
        if body is None:
            return self._send_json({"success": False, "error": "Requête trop volumineuse."}, 413)

        # Inscription
        if path == "/api/register":
            if self._rate_limited("register", 10, 3600):
                return
            name = body.get("name", "")
            email = body.get("email", "")
            password = body.get("password", "")
            if not all(isinstance(value, str) for value in (name, email, password)):
                return self._send_json({"success": False, "error": "Formulaire invalide."}, 400)
            name = name.strip()
            email = email.strip().lower()

            if not name or not email or not password:
                return self._send_json({"success": False, "error": "Tous les champs sont requis."}, 400)
            if len(name) > 100 or len(email) > 254 or not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email):
                return self._send_json({"success": False, "error": "Nom ou adresse e-mail invalide."}, 400)
            if len(password) < 12 or len(password) > 128:
                return self._send_json({"success": False, "error": "Le mot de passe doit contenir entre 12 et 128 caractères."}, 400)

            auth_res, err = db.register_user(name, email, password)
            if err:
                return self._send_json({"success": False, "error": err}, 400)
            return self._send_json({"success": True, **auth_res})

        # Connexion
        elif path == "/api/login":
            if self._rate_limited("login", 10, 300):
                return
            email = body.get("email", "")
            password = body.get("password", "")
            if not isinstance(email, str) or not isinstance(password, str):
                return self._send_json({"success": False, "error": "Identifiants invalides."}, 400)
            email = email.strip()

            auth_res, err = db.login_user(email, password)
            if err:
                return self._send_json({"success": False, "error": err}, 401)
            return self._send_json({"success": True, **auth_res})

        # Déconnexion
        elif path == "/api/logout":
            _, token = self._get_auth_user()
            if token:
                db.logout_user(token)
            return self._send_json({"success": True})

        # Audit en direct
        elif path == "/api/audit":
            if self._rate_limited("audit", 30, 3600):
                return
            url = body.get("url", "")
            if not isinstance(url, str) or not url.strip():
                return self._send_json({"success": False, "error": "URL manquante ou invalide."}, 400)
            site_id = body.get("site_id")
            if site_id is not None:
                if isinstance(site_id, bool) or not isinstance(site_id, int):
                    return self._send_json({"success": False, "error": "Site invalide."}, 400)
                user, _ = self._get_auth_user()
                if not user:
                    return self._send_json({"success": False, "error": "Connexion requise."}, 401)
                site = db.get_user_site(site_id, user["id"], is_admin=(user["role"] == "admin"))
                if not site:
                    return self._send_json({"success": False, "error": "Site introuvable."}, 404)
                # Audit the saved URL, never a caller-supplied substitute for its ID.
                url = site["url"]
            audit_result = run_audit(url.strip())
            if site_id is not None and audit_result.get("success"):
                db.save_audit_result(site_id, audit_result)
            return self._send_json(audit_result)

        # Explication IA des résultats mesurés; réservée aux comptes connectés.
        elif path == "/api/ai-insights":
            user, _ = self._get_auth_user()
            if not user:
                return self._send_json({"success": False, "error": "Connexion requise pour l'analyse IA."}, 401)
            if not ai_insights.is_enabled():
                return self._send_json({"success": False, "error": "L'analyse IA n'est pas configurée sur ce serveur."}, 503)
            if self._rate_limited("ai", 20, 3600):
                return
            if too_many_requests("ai:global", 100, 3600):
                return self._send_json({"success": False, "error": "Limite horaire du conseiller IA atteinte. Réessaie plus tard."}, 429)
            if too_many_requests(f"ai-user:{user['id']}", 5, 3600):
                return self._send_json({"success": False, "error": "Limite d'analyses IA atteinte. Réessaie plus tard."}, 429)
            audit_data = body.get("audit_data")
            try:
                analysis = ai_insights.analyze_audit(audit_data)
            except ValueError as exc:
                return self._send_json({"success": False, "error": str(exc)}, 400)
            except RuntimeError as exc:
                status = 503 if "pas configurée" in str(exc) else 502
                return self._send_json({"success": False, "error": str(exc)}, status)
            return self._send_json({"success": True, "analysis": analysis})

        # Ajouter un site à son compte
        elif path == "/api/my-sites":
            user, _ = self._get_auth_user()
            if not user:
                return self._send_json({"error": "Connexion requise pour sauvegarder un site"}, 401)
                
            site_name = body.get("name", "Mon Site")
            site_url = body.get("url", "")
            if not isinstance(site_name, str) or not isinstance(site_url, str):
                return self._send_json({"error": "Nom ou URL invalide."}, 400)
            site_name = site_name.strip() or "Mon Site"
            site_url = site_url.strip()
            if not site_url:
                return self._send_json({"error": "URL requise"}, 400)
                
            site_id = db.add_user_site(user["id"], site_name, site_url)
            return self._send_json({"success": True, "site_id": site_id})

        # Tester l'envoi d'e-mail de rapport
        elif path == "/api/send-test-email":
            user, _ = self._get_auth_user()
            if not user:
                return self._send_json({"success": False, "error": "Connexion requise pour envoyer le rapport."}, 401)
            if self._rate_limited("email", 3, 3600):
                return
            site_url = body.get("url", "")
            if not isinstance(site_url, str) or not site_url.strip():
                return self._send_json({"success": False, "error": "URL invalide."}, 400)
            audit_data = body.get("audit_data")
            if not isinstance(audit_data, dict):
                audit_data = run_audit(site_url.strip())
            ok, msg = send_audit_email(
                user.get("email"), user.get("name", "Client"), site_url.strip(), audit_data
            )
            return self._send_json({"success": ok, "message": msg})

        else:
            return self._send_json({"error": "Route introuvable"}, 404)

def run_server():
    server_address = ("", PORT)
    httpd = BoundedThreadingHTTPServer(server_address, SaaSHandler)
    print(f"======================================================")
    print(f"🚀 VERSION 2 DÉMARRÉE (Auth + Espace Membre + SQLite)")
    print(f"🌐 Accédez à votre SaaS sur : http://localhost:{PORT}")
    print(f"🔑 Compte Fondateur (Admin) : admin@sitepulse.ai (mot de passe = variable ADMIN_PASSWORD)")
    print(f"======================================================")
    httpd.serve_forever()

if __name__ == "__main__":
    run_server()

