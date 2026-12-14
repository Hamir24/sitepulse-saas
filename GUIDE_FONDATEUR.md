# 🚀 Guide Fondateur — Lancer & Vendre Votre SaaS Sans Savoir Coder

Bienvenue dans votre projet **SitePulse AI**.

Le dépôt contient le moteur d'audit et l'espace client. Le stockage persistant, l'envoi réel des e-mails, les paiements et la planification des audits doivent être configurés avant un lancement commercial.

---

## 🏗️ 1. Comment fonctionne votre système

1. Les sites ajoutés depuis l'espace client sont enregistrés dans SQLite.
2. batch_audit.py audite les sites actifs de la base et les clients historiques de clients.json.
3. Le script génère un rapport Markdown et JSON par site, enregistre le résultat en base, puis crée un Master Digest.

**La planification nocturne n'est pas incluse dans le dépôt.** Configure un planificateur sur l'hébergeur ou un serveur toujours actif pour lancer batch_audit.py à l'heure voulue. Sur Render, configure un stockage persistant et DATABASE_PATH avant de t'appuyer sur SQLite en production.

---

## 👥 2. Comment ajouter un site à suivre

Connecte-toi à l'espace client, choisis **Ajouter un site à surveiller**, puis saisis son nom et son adresse. Le site sera enregistré dans SQLite et pris en compte par le prochain lancement de batch_audit.py.

Les entrées de clients.json restent prises en charge pour les clients historiques. Évite d'y mettre de vraies adresses e-mail ou des données client dans le dépôt public.

---

## 🎯 3. Une méthode simple pour trouver vos premiers clients

Comme vous avez un moteur d'audit déjà prêt, vous avez une arme de vente massive : **l'audit gratuit d'accroche**.

### Étape A : Repérez 5 sites de PME ou commerces locaux
Prenez des entreprises de votre ville ou de votre réseau qui ont un site web (artisans, boutiques en ligne, agences immobilières, restaurants, cabinets comptables).

### Étape B : Générez leur rapport en 1 clic
Lancez le moteur sur leur site :
```bash
python audit_engine.py https://adresse-de-leur-site.fr
```
Le rapport d'audit est créé instantanément dans le dossier `reports/`.

### Étape C : Envoyez-leur cet e-mail percutant
> **Objet :** 3 anomalies détectées sur votre site [Nom du site]
> 
> *Bonjour [Nom du gérant],*
> 
> *J'ai effectué une analyse de routine de la santé technique et du référencement naturel de votre site web cette nuit.*
> 
> *Votre score actuel est de [X]/100. J'ai notamment repéré [ex: un temps de chargement ralenti / plusieurs images sans description / des balises SEO manquantes] qui peuvent pénaliser votre visibilité sur Google.*
> 
> *Je vous joins le rapport complet en pièce jointe, c'est totalement offert.*
> 
> *Si vous souhaitez des audits réguliers et des rapports par e-mail, nous pouvons configurer la planification et l'envoi selon vos besoins.*
> 
> *Bien cordialement,*
> *[Votre Prénom]*

💡 Cette approche peut aider à ouvrir une conversation, mais elle ne garantit ni rendez-vous ni vente. Vérifie les constats du rapport avant de l'envoyer.

---

## 💳 4. Comment encaisser les abonnements

1. Créez un compte gratuit sur [Stripe.com](https://stripe.com).
2. Dans le menu **Produits**, créez un abonnement nommé : `Surveillance Web Pro - 29€ / mois` (ou 49€).
3. Cliquez sur **Créer un lien de paiement** (Stripe Payment Link).
4. Dès qu'un client dit oui, envoyez-lui ce lien sécurisé pour qu'il renseigne sa carte bancaire.
5. Vous touchez votre revenu récurrent chaque mois.

---

## 💻 5. Votre tableau de bord & vitrine

Vous disposez d'une page de présentation moderne déjà créée :
* Fichier : `index.html`
* Vous pouvez faire un double-clic dessus pour l'ouvrir dans Chrome, Edge ou Firefox et voir votre tableau de bord en direct !

---

## ✅ 6. Avant d'accueillir des clients payants

Le site en ligne est une version de démonstration tant que les étapes ci-dessous ne sont pas terminées.

1. **Conserver les comptes** : le service Render gratuit perd les fichiers locaux lors des redémarrages et redéploiements. Passe le service Web sur un forfait payant puis attache un disque persistant d'au moins 1 Go. Configure `DATABASE_PATH=/var/data/sitepulse.db` dans Render pour écrire la base sur ce disque. Le code actuel utilise SQLite. Pour PostgreSQL, il faudra d'abord ajouter et tester la migration dans l'application.
2. **Configurer les paiements** : crée des liens d'abonnement en mode Live dans Stripe, puis ajoute `STRIPE_STARTER_URL`, `STRIPE_PRO_URL` et `STRIPE_AGENCY_URL` dans l'environnement Render. Les liens de test sont ignorés par l'application.
3. **Configurer les e-mails** : vérifie ton domaine d'envoi auprès de Resend puis ajoute `RESEND_API_KEY` et `EMAIL_FROM` à Render. Sans fournisseur configuré, l'application indique maintenant que l'e-mail n'est pas parti.
4. **Publier les informations légales** : ajoute des mentions légales, conditions de vente et politique de confidentialité contenant les informations réelles de l'entreprise, les coordonnées et les pratiques de traitement des données.
5. **Compléter les parcours compte et facturation** : il manque encore la vérification d'adresse e-mail, la réinitialisation du mot de passe et la synchronisation automatique des abonnements Stripe avec les comptes. Ne configure pas de paiements Live avant d'avoir terminé et testé ces fonctions.

Ne colle jamais de clé API ou de mot de passe dans le dépôt GitHub ni dans une conversation. Ajoute ces valeurs dans **Render > Environment**.
