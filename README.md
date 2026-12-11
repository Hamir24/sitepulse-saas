# 🚀 SitePulse AI

**Audit technique et suivi de sites web, en SaaS.**
SitePulse analyse un site (vitesse, SEO, SSL, sécurité), lui donne une **note sur 100**, et envoie un rapport clair au client.

> 100% Python standard : **aucune dépendance à installer.**

<!-- 📸 Ajoute ici une capture d'écran : ![SitePulse](capture.png) -->

---

## ✨ Fonctionnalités

- **Audit d'un site en un clic** avec une note sur 100 et des recommandations.
- **Conseiller IA à la demande** : explique les résultats et propose jusqu'à trois actions prioritaires si les identifiants IA sont configurés.
- **Ce qui est vérifié :**
  - temps de réponse
  - HTTPS / certificat SSL
  - balise `<title>` et meta description
  - compatibilité mobile (viewport)
  - structure des titres H1
  - images sans balise `alt`
  - Open Graph (réseaux sociaux)
  - en-têtes de sécurité HTTP
  - détection du CMS / framework
- **Espace client** : inscription, connexion, ajout de ses propres sites (base SQLite).
- **Historique des audits** : les tests lancés depuis un site enregistré sont sauvegardés et consultables dans le tableau de bord.
- **Audit groupé** des sites enregistrés en base SQLite avec `batch_audit.py`; une planification externe doit être configurée pour l'exécuter chaque nuit.
- **Rapports** en Markdown et JSON, et **export PDF** (impression du navigateur).
- **Emails HTML** automatiques : Resend, SMTP, ou boîte d'envoi locale pour tester.
- **Abonnements** via des liens de paiement Stripe.
- **PWA** : installable sur téléphone.

---

## 🧱 Structure du projet

| Fichier | Rôle |
|---|---|
| `server.py` | Serveur web + API |
| `audit_engine.py` | Moteur d'audit (calcul de la note) |
| `batch_audit.py` | Audit groupé des sites SQLite et des clients historiques de `clients.json` |
| `ai_insights.py` | Explication optionnelle des mesures par l'API OpenAI |
| `db.py` | Base SQLite : utilisateurs, sessions, sites, audits |
| `mailer.py` | Envoi des emails (Resend / SMTP / outbox) |
| `index.html` | Interface (site + espace client) |
| `clients.json` | Liste des clients à surveiller |
| `GUIDE_FONDATEUR.md` | Guide pour lancer et vendre le SaaS |

---

## ▶️ Lancer en local

Il faut **Python 3.8+**. C'est tout.

```bash
git clone https://github.com/Hamir24/sitepulse-saas.git
cd sitepulse-saas
python server.py
```

Puis ouvre **http://localhost:8080** (change le port avec la variable `PORT`).

Au premier lancement, un compte admin est créé : `admin@sitepulse.ai`.
Son mot de passe vient de la variable d'environnement `ADMIN_PASSWORD`.
Si tu ne la définis pas, un mot de passe aléatoire s'affiche **une seule fois** dans la console : note-le.

```bash
# Windows (PowerShell)
$env:ADMIN_PASSWORD="ton_mot_de_passe_solide"; python server.py

# Mac / Linux / Git Bash
ADMIN_PASSWORD="ton_mot_de_passe_solide" python server.py
```

### Lancer l'audit de tous les clients

```bash
python batch_audit.py
```

Les rapports arrivent dans `reports/<client>/` et le résumé dans `reports/master_digest_<date>.md`.

---

## ⚙️ Configuration

### Clients (`clients.json`)

```json
{
  "id": "client_03",
  "name": "Boulangerie Dupont",
  "url": "https://boulangerie-dupont.ci",
  "email": "contact@boulangerie-dupont.ci",
  "plan": "Pro (29€/mois)",
  "active": true
}
```

### Emails (variables d'environnement)

| Variable | Utilité |
|---|---|
| `ADMIN_PASSWORD` | Mot de passe du compte admin |
| `PORT` | Port du serveur (8080 par défaut) |
| `RESEND_API_KEY` | Envoi via Resend |
| `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS` | Envoi via SMTP |
| `OPENAI_API_KEY` | Active le conseiller IA (clé conservée côté serveur) |
| `OPENAI_MODEL` | Modèle Responses API à utiliser (`gpt-6-luna` par défaut) |

Les variables d'environnement non vides (`RESEND_API_KEY`, `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASS`, `EMAIL_FROM`) remplacent les valeurs de `config.json`. Sans identifiants d'envoi, les courriels sont enregistrés dans `reports/emails_outbox/` (mode de test).

Le conseiller IA n'est appelé qu'après clic d'un utilisateur connecté. Il reçoit des mesures numériques et des codes de contrôle; le HTML, les textes de la page, l'URL complète et les données du compte restent hors de sa requête. Les appels utilisent `store: false` et sont limités à 5 analyses par compte, 20 par adresse IP et 100 pour le service par heure. Les appels sont facturés par le compte API OpenAI associé à la clé. L'application n'active pas cette fonction tant que `OPENAI_API_KEY` n'est pas renseignée.

### Paiements Stripe (`config.json`)

Dans `config.json`, remplace les liens de test par tes vrais liens de paiement Stripe :

```json
{
  "stripe_settings": {
    "starter_payment_url": "https://buy.stripe.com/...",
    "pro_payment_url": "https://buy.stripe.com/...",
    "agency_payment_url": "https://buy.stripe.com/..."
  }
}
```

Le nom de chaque clé suit le modèle `<formule>_payment_url`. Tant qu'un lien contient `test_`, le site reste en mode démo.

> 🔒 Ne mets **jamais** de clé secrète (`sk_live_...`, mot de passe SMTP, clé Resend) dans ce fichier : utilise les variables d'environnement ci-dessus.

---

## 🔒 Sécurité

- Mots de passe hachés avec **PBKDF2-SHA256** (200 000 itérations).
- Seuls `index.html`, `manifest.json` et `success.html` sont servis publiquement.
- L'API des sites est réservée aux utilisateurs connectés.
- Limite de tentatives par adresse IP (connexion, inscription, audit, envoi d'email).
- Historique filtré par propriétaire; un compte ne peut pas consulter les audits des sites d'un autre.
- En-têtes HTTP de base contre l'intégration en iframe, le sniffing de type MIME et l'envoi inutile du référent.
- Traitement HTTP concurrent pour qu'un audit lent ne bloque pas toutes les autres requêtes.

---

## ☁️ Déploiement

Le projet est prêt pour **Render** (`render.yaml` et `Procfile` inclus) :
commande de démarrage `python server.py`.

Sur Render, ajoute `ADMIN_PASSWORD` dans l'onglet *Environment*. Pour activer l'analyse IA, ajoute aussi `OPENAI_API_KEY`; `OPENAI_MODEL` est facultatif. Le modèle configuré par défaut dans `render.yaml` peut être remplacé par une variable d'environnement. `TRUSTED_PROXY_COUNT` est configuré pour le chemin Cloudflare et Render afin de dériver l'adresse IP cliente sans faire confiance au préfixe fourni par l'appelant. Le plan gratuit n'offre pas de stockage persistant : la base SQLite peut être perdue au redéploiement. Pour conserver les comptes et les audits, configure un disque persistant et définis `DATABASE_PATH` vers son chemin de montage. Configure aussi un planificateur externe pour exécuter `python batch_audit.py` chaque nuit; le dépôt ne crée pas cette planification.

### Vérifications automatisées

GitHub Actions compile les fichiers Python et exécute les tests de régression à chaque push et pull request :

```bash
python -m unittest discover -s tests -v
```

---

## 🛣️ Pistes d'évolution

- Alertes quand un site tombe ou que sa note chute.
- Graphique d'évolution de la note dans le temps.
- Paiement mobile (Orange Money, MTN MoMo, Wave) pour les clients en Côte d'Ivoire.

---

## 👤 Auteur

**Ibrahima Diallo**
Étudiant BTS Réseau Informatique et Télécommunication (RIT), Côte d'Ivoire
GitHub : [@Hamir24](https://github.com/Hamir24)

