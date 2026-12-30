import asyncio,json,sys,time
sys.path[:0]=['.','../..']
import serveur
from conversation import comprendre
c=json.load(open('config.json',encoding='utf-8')); pr=json.load(open('produits.json',encoding='utf-8'))
l=serveur.Live(c,pr); l.cerveau.ia_ok=False
async def rien(*a): pass
l.envoyer=rien; l.ouvert=True
class F: 
    parent=type('P',(),{'mkdir':lambda *a,**k:None})
l.journal=lambda t:None
l.fichier_questions=__import__('pathlib').Path(__import__('os').environ['TEMP'])/'q.txt'
async def dire(nom,t):
    await l.recevoir({"type":"message","nom":nom,"texte":t,"plateforme":"t"})
    s=l.choisir(); r=await l.cerveau.decider(None,s)
    if r.get('produit') and s.get('nom'): l.produit_de[s['nom']]=r['produit']
    print(f"{nom}: {t}\n   [{s['type']}{' ?' if r.get('inconnue') else ''}] {r['dire']}")
async def m():
    for n,t in [("Awa","c'est combien la carte nfc ?"),("Awa","et pour un avatar comme toi ?"),("Awa","c'est combien ?"),("Moussa","bonsoir"),
      ("Fatou","je suis couturière"),("Ousmane","Abidjan"),("Lamine","trop fort ce robot 🔥"),("Khady","tu es une vraie personne ?"),
      ("Modou","pourquoi le ciel est bleu ?"),("Astou","je veux un site web"),("Pape","mdr"),("Coumba","vous livrez en combien de jours ?"),("Lamine","je suis informaticien")]:
        l.coupures=0; await dire(n,t)
    for tour in range(2):
        l.jeux.suivant(); s={"type":"jeu","jeu":l.jeux.public()}; print((await l.cerveau.decider(None,s))["dire"])
        l.jeux.ouvrir(0.05)
        for n,t in [("Awa","2"),("Moussa","réponse 2"),("Pape","B"),("Fatou","un"),("Awa","1")]: await l.recevoir({"type":"message","nom":n,"texte":t})
        print(l.jeux.comptes()); time.sleep(.1); s=l.choisir(); print(s['type'],s['resultat'],(await l.cerveau.decider(None,s))["dire"])
asyncio.run(m())
