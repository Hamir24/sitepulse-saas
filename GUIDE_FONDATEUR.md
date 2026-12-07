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

## 🎯 3. La méthode infaillible pour décrocher vos 3 premiers clients (0€ de pub)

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

💡 **Pourquoi ça marche ?** Parce que vous n'essayez pas de leur vendre du vent : vous leur apportez une preuve concrète et chiffrée dès le premier message.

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
