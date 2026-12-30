# Contribuer à Moun's

Merci de votre aide ! Vous n'avez pas besoin d'être expert : un bug bien décrit est déjà une contribution.

## Ce qui aide le plus

- Un bug, avec ce que vous avez fait et ce qui s'est affiché
- Une langue ou un accent (wolof, bambara, anglais…)
- Des réponses plus naturelles dans `conversation.json` et `phrases.json`
- Une nouvelle source de chat
- Une bouche plus précise dans `page/humain.js` et `page/sons.js`

## Proposer un changement

1. Cliquez sur **Fork** : vous travaillez sur votre copie, vous ne risquez pas d'abîmer le projet.
2. Créez une branche : `git checkout -b ma-correction`
3. Faites un seul changement à la fois, puis lancez les tests :
   ```
   cd live/avatar-ia
   python tests/conversation_test.py
   ```
4. Envoyez une **Pull Request** : ce qui change, pourquoi, et une image si ça se voit à l'écran.

MAHU relit chaque proposition avant de l'accepter.

## Règles

- Jamais de clé, de mot de passe ni de donnée personnelle dans le code.
- Moun's dit toujours qu'elle est une IA, et n'invente ni prix ni témoignage. Le badge « Avatar IA » reste affiché.
- Pas de visage ni de voix d'une vraie personne sans son accord écrit.
- Rien pour tromper les plateformes : faux votes, faux spectateurs, contournement de leurs règles.
- Du respect entre nous.

## Droits

En proposant un changement, vous confirmez qu'il est de vous, et vous autorisez MAHU à l'utiliser, le modifier et le distribuer dans Moun's, sous la licence du projet et sous d'autres licences, y compris commerciales. Vous gardez vos droits d'auteur et votre nom reste dans l'historique.

**Une faille de sécurité ?** Ne la publiez pas : écrivez à support@abmcy.com.
