# Moun's : avatar IA pour live TikTok, YouTube et Facebook

[![Moun's, présentatrice IA](site/partage.jpg)](https://avatar.abmcy.com)

**Une présentatrice IA réaliste qui anime vos directs** : elle parle, bouge les lèvres, accueille les gens par leur prénom, répond aux questions du chat et lance des quiz. Sans carte graphique, sur un PC ordinaire.

**[Essayer la démonstration](https://avatar.abmcy.com)** · [Installer](#installer) · [Créer votre visage](#mettre-votre-propre-visage) · [Contribuer](CONTRIBUTING.md)

*Moun's is a realistic, real-time AI presenter for TikTok / YouTube / Facebook live streams: lip-synced photo avatar in WebGL, French speech, chat replies, quizzes and polls. Runs on an ordinary laptop, no GPU needed.*

## Ce qu'elle fait

- **Un visage réaliste** : quatre photos d'une même personne, un maillage du visage, et des lèvres calculées en écoutant la voix, son par son (`studio/levres.py`). Les produits défilent derrière elle.
- **Elle répond** : la question s'affiche avec le prénom, puis elle répond. Elle suit le fil (« et c'est combien ? » porte sur le produit dont on vient de parler).
- **Elle ne fait pas semblant** : elle dit qu'elle est une IA. Quand elle ne sait pas, elle le dit et garde la question pour l'équipe.
- **Elle réagit** : un « bisou » dans le chat se pose sur sa joue, les j'aime font monter des cœurs, et elle invite le public à tapoter l'écran.
- **Pas de blanc** : la phrase suivante se prépare pendant qu'elle parle, avec une musique de fond au choix (trois morceaux composés pour le projet, dans `live/avatar-ia/musique`) qui baisse sous la voix.
- **Quiz et votes** : le public écrit 1, 2 ou 3 et les résultats bougent à l'écran.
- **Vous gardez la main** depuis la régie : pause, phrase imposée, changement de sujet, produit à montrer.

## Installer

Il faut [Python 3.12](https://www.python.org/downloads/), [Git](https://git-scm.com/downloads) et Internet (pour la voix).

```
git clone https://github.com/abmcompanysn-dot/mouns-avatar.git
cd mouns-avatar
pip install -r requirements.txt
cd live/avatar-ia
python serveur.py --tiktok ""
```

Ouvrez ensuite :

| Adresse | À quoi elle sert |
|---|---|
| http://localhost:8765/ | La régie, pour vous |
| http://localhost:8765/scene | La présentatrice réaliste, à mettre dans OBS (1080 × 1920) |
| http://localhost:8765/scene?dessin | La version dessinée, plus légère |

Sans direct, un faux public fait la conversation : vous pouvez tout essayer avant de passer en ligne. Pour lire un vrai chat : `python serveur.py --tiktok votrepseudo`.

**Dans OBS** : ajoutez une source « Navigateur » avec l'adresse de la scène, largeur 1080, hauteur 1920, et cochez « Contrôler l'audio via OBS ».

**Réponses plus riches (facultatif)** : mettez une clé [Groq](https://console.groq.com) dans la variable d'environnement `GROQ_API_KEY`. Jamais dans un fichier du projet. Autres variables : `YOUTUBE_API_KEY`, et `MOUNS_MOT_DE_PASSE` dès que le serveur est accessible depuis Internet.

## Mettre vos produits et votre texte

Dans `live/avatar-ia/` : `produits.json` (produits, prix, images), `config.json` (nom, voix, sujets), `prompt.md` (personnalité), `phrases.json` (phrases prêtes), `mots-interdits.txt`.

## Mettre votre propre visage

Il faut quatre photos de la **même** personne, même cadrage, 1080 × 1920 : bouche fermée, « A », « OU », « É ». Elles vont dans `live/avatar-ia/humain/source/`, puis :

```
pip install -r live/avatar-ia/humain/requirements.txt
python live/avatar-ia/humain/preparer_photos.py
python live/avatar-ia/humain/construire_humain.py
```

Pour le visage d'une vraie personne, il faut son accord écrit.

## Comment ça marche

```
chat du direct ──► sources.py ──► serveur.py ──► cerveau.py       (que dire ?)
                                      │          conversation.py  (messages simples, quiz, votes)
                                      ├──► voix.py ──► audio + minutage des mots ──► levres.py  (mouvement de la bouche)
                                      └──► WebSocket ──► scene.html (OBS)  et  regie.html (l'équipe)
                                                             └──► humain.js  (visage : WebGL)
```

Python 3.12, asyncio, aiohttp, WebSocket ; HTML, CSS, WebGL, SVG, Canvas et Web Audio, sans framework.

## Contribuer

Une idée, un bug, une langue à ajouter ? Lisez [CONTRIBUTING.md](CONTRIBUTING.md). Chaque proposition est relue avant d'entrer dans le projet.

## Soutenir le projet

- **Mettez une étoile** : bouton « Star » en haut de cette page. Plus il y en a, plus on trouve le projet facilement.
- **Contribuez** : une correction, une langue, une idée. Voir [CONTRIBUTING.md](CONTRIBUTING.md).
- **Achetez le livre** : [Crée ton avatar IA pour tes lives](https://diarra.app/p/cree-ton-avatar-ia-pour-tes-lives-un-visage-realiste-une-voix-et-des-reponses-au), étape par étape, paiement par mobile money.
- **Faites un don** : [avec PayPal](https://www.paypal.com/ncp/payment/T3MQPL8L4TBYN), ou par mobile money en [nous écrivant sur WhatsApp](https://wa.me/221769047999?text=Bonjour%2C%20je%20voudrais%20soutenir%20le%20projet%20Moun%27s).

Votre soutien nous aide à publier d'autres projets.

## Licence

[PolyForm Noncommercial 1.0.0](LICENSE). Vous pouvez installer, modifier, améliorer et partager Moun's **pour un usage non commercial** (apprendre, tester, école, association). Pour un usage commercial, y compris vendre pendant un direct, il faut l'accord de MAHU : support@abmcy.com.

Le nom « Moun's », les noms et logos de MAHU et ABMCY et leurs produits ne sont pas couverts : mettez les vôtres. Éléments de tiers : [TIERS.md](TIERS.md).

## Avoir le vôtre, installé pour vous

[WhatsApp +221 76 904 79 99](https://wa.me/221769047999) ou support@abmcy.com. Conçu à Dakar par **ABMCY**, le département numérique de **MAHU**.
