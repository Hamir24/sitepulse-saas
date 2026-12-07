"""
Batch Audit Runner - Exécute la tournée d'inspection nocturne pour l'ensemble des clients du SaaS.
Produit un rapport individuel pour chaque client et un Master Digest pour le fondateur.
"""

import os
import sys
import json
from datetime import datetime
from audit_engine import run_audit, generate_markdown_report
from mailer import send_audit_email
import db
import re

if sys.platform == "win32":
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
CLIENTS_FILE = os.path.join(BASE_DIR, "clients.json")
REPORTS_DIR = os.path.join(BASE_DIR, "reports")

def run_all():
    settings = {"saas_name": "SitePulse AI"}
    legacy_clients = []
    if os.path.exists(CLIENTS_FILE):
        try:
            with open(CLIENTS_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            settings = data.get("settings", settings)
            legacy_clients = [c for c in data.get("clients", []) if c.get("active", True)]
        except (OSError, json.JSONDecodeError):
            print(f"[!] Fichier {CLIENTS_FILE} illisible; les sites SQLite seront utilisés.")

    # Keep legacy clients.json entries and add sites registered in client accounts.
    clients = list(legacy_clients)
    by_name_and_url = {
        (str(c.get("name", "")).strip().lower(), str(c.get("url", "")).strip().lower().rstrip("/")): c
        for c in clients
    }
    for site in db.get_all_active_sites():
        key = (str(site.get("name", "")).strip().lower(), str(site.get("url", "")).strip().lower().rstrip("/"))
        existing = by_name_and_url.get(key)
        if existing:
            existing["site_id"] = site["site_id"]
            if not existing.get("email"):
                existing["email"] = site.get("email")
        else:
            site_client = {
                "id": f"site_{site['site_id']}",
                "site_id": site["site_id"],
                "name": site.get("name") or "Site client",
                "url": site.get("url"),
                "email": site.get("email"),
                "plan": site.get("plan"),
                "active": True
            }
            clients.append(site_client)
            by_name_and_url[key] = site_client

    today_str = datetime.now().strftime("%Y-%m-%d")
    timestamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    os.makedirs(REPORTS_DIR, exist_ok=True)

    print(f"=== {settings.get('saas_name', 'SitePulse AI')} ===")
    print(f"[*] Tournée d'inspection lancée le {timestamp}")
    print(f"[*] Nombre de sites clients sous surveillance : {len(clients)}\n")

    results = []
    for client in clients:
        site_id = client.get("site_id")
        cid = str(client.get("id") or (f"site_{site_id}" if site_id else "client"))
        cid = re.sub(r"[^A-Za-z0-9_-]", "_", cid)[:80] or "client"
        cname = client.get("name", "Client")
        url = client.get("url")
        if not isinstance(url, str) or not url.strip():
            print(f"[!] Site ignoré ({cname}) : URL manquante.")
            continue

        print(f"-> Analyse de [{cname}] ({url})...")
        audit_res = run_audit(url)
        audit_res["client_name"] = cname
        audit_res["client_email"] = client.get("email")
        audit_res["client_plan"] = client.get("plan")
        results.append(audit_res)

        if site_id and audit_res.get("success"):
            db.save_audit_result(int(site_id), audit_res)

        client_dir = os.path.join(REPORTS_DIR, cid)
        os.makedirs(client_dir, exist_ok=True)
        report_path = os.path.join(client_dir, f"audit_{today_str}.md")
        json_path = os.path.join(client_dir, f"audit_{today_str}.json")
        with open(report_path, "w", encoding="utf-8") as f:
            f.write(generate_markdown_report(audit_res))
        with open(json_path, "w", encoding="utf-8") as f:
            json.dump(audit_res, f, ensure_ascii=False, indent=2)

        score = audit_res.get("score", 0)
        badge = "🟢" if score >= 80 else ("🟡" if score >= 50 else "🔴")
        print(f"   {badge} Score : {score}/100 | Rapport généré : {report_path}")

        client_email = client.get("email")
        if client_email:
            send_audit_email(client_email, cname, url, audit_res)

    digest = []
    digest.append(f"# 🛡️ Master Digest Quotidien — {settings.get('saas_name', 'SitePulse AI')}")
    digest.append(f"**Date :** {timestamp} | **Sites surveillés :** {len(results)}\n")
    scores = [r.get("score", 0) for r in results if r.get("success")]
    avg_score = round(sum(scores) / len(scores), 1) if scores else 0
    digest.append("### 📊 Synthèse Globale du Portefeuille")
    digest.append(f"- **Score de santé moyen :** {avg_score} / 100")
    digest.append(f"- **Sites opérationnels (HTTP 200) :** {sum(1 for r in results if r.get('status_code') == 200)} / {len(results)}")
    digest.append(f"- **Sites nécessitant une intervention urgente (Score < 60) :** {sum(1 for r in results if r.get('score', 0) < 60)}\n")
    digest.append("### 📋 Tableau de bord des clients")
    digest.append("| Client | URL | Score | Vitesse | Statut | Alertes critiques |")
    digest.append("| :--- | :--- | :--- | :--- | :--- | :--- |")
    for result in results:
        score = result.get("score", 0)
        badge = "🟢" if score >= 80 else ("🟡" if score >= 50 else "🔴")
        speed = f"{result.get('response_time_ms', 0)} ms"
        status = result.get("status_code", "ERR")
        alerts_count = len(result.get("alertes", []))
        url = result.get("url", "")
        digest.append(f"| **{result.get('client_name')}** | [{url}]({url}) | {badge} {score}/100 | {speed} | {status} | {alerts_count} alertes |")

    digest.append("\n---\n*Ce digest est destiné exclusivement au fondateur du SaaS pour piloter les alertes clients.*")
    master_path = os.path.join(REPORTS_DIR, f"master_digest_{today_str}.md")
    with open(master_path, "w", encoding="utf-8") as f:
        f.write("\n".join(digest))
    print(f"\n[+] Master Digest généré avec succès : {master_path}")
    return master_path


if __name__ == "__main__":
    run_all()
