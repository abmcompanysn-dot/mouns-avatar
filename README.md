# Moun's, l'avatar IA qui anime des directs

Moun's présente, accueille les gens par leur prénom, répond aux questions du chat et lance des quiz, en direct sur TikTok, YouTube ou Facebook. Elle est conçue par **ABMCY**, le département numérique de **MAHU** (Dakar).

**Démonstration : [avatar.abmcy.com](https://avatar.abmcy.com)**

> **Code consultable, pas libre.** Toute utilisation commerciale, revente ou redistribution demande l'accord écrit de MAHU. Voir [LICENSE](LICENSE).
> *Source-available, not open source: no commercial use without written permission.*

## Ce qu'elle fait

- **Répond aux questions** : la question s'affiche avec le prénom, puis elle répond. Elle suit le fil (« et c'est combien ? » porte sur le produit dont on vient de parler).
- **Ne fait pas semblant** : elle dit qu'elle est une IA. Quand elle ne sait pas, elle le dit et garde la question pour l'équipe.
- **Rebondit** sur une ville, un métier, un compliment.
- **Lance des quiz et des votes** : le public écrit 1, 2 ou 3 et les résultats bougent à l'écran.
- **Obéit à la régie** : pause, phrase imposée, changement de sujet, produit à montrer.

## Techniques

| Partie | Technique |
|---|---|
| Serveur | Python 3.12, asyncio, aiohttp, WebSocket |
| Scène | HTML, CSS, SVG animé, Canvas 2D, Web Audio (les lèvres et l'onde suivent la voix), sans framework |
| Voix | Synthèse neuronale, avec le minutage de chaque mot pour les sous-titres |
| Réponses | Compréhension locale du français + modèle de langage (API Groq, facultatif) |
| Chat | TikTok, YouTube, Facebook |
| Diffusion | OBS Studio ou TikTok LIVE Studio |

## Comment ça marche

```
chat du direct ──► sources.py ──► serveur.py ──► cerveau.py       (que dire ?)
                                      │          conversation.py  (messages simples, quiz, votes)
                                      ├──► voix.py ──► audio + minutage des mots
                                      └──► WebSocket ──► scene.html (OBS)  et  regie.html (l'équipe)
```

## L'essayer chez soi (usage personnel)

```
pip install -r requirements.txt
cd live/avatar-ia
python serveur.py --tiktok ""
```

Régie : http://localhost:8765/ · Scène : http://localhost:8765/scene. Sans direct, un faux public fait la conversation.

Variables facultatives, jamais dans un fichier du dépôt : `GROQ_API_KEY`, `YOUTUBE_API_KEY`, `MOUNS_MOT_DE_PASSE` (à mettre dès que le serveur est accessible depuis Internet).

La version 3D n'est pas publiée ici.

## Avoir le vôtre

Votre nom, vos couleurs, votre voix, vos produits : [WhatsApp +221 76 904 79 99](https://wa.me/221769047999) ou support@abmcy.com.

© 2026 MAHU. Tous droits réservés.
