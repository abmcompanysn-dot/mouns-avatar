"""Un « bisou » dans le chat : l'image part à la scène tout de suite, puis Moun's remercie. python tests/bisou_test.py"""
import asyncio,json,sys
sys.path[:0]=['.','../..']; sys.stdout.reconfigure(encoding='utf-8')
import serveur
l=serveur.Live(json.load(open('config.json',encoding='utf-8')),json.load(open('produits.json',encoding='utf-8'))); l.cerveau.ia_ok=False; l.ouvert=True; l.journal=lambda t:None
E=[]
async def envoyer(role,m):
    if role=="scene": E.append((m.get("type"),m.get("sorte"),m.get("prenom")))
l.envoyer=envoyer
async def m():
    for t in ("bisou 😘","💋","un bisou pour toi"): await l.recevoir({"type":"message","nom":"Awa","texte":t,"plateforme":"t"})
    await l.recevoir({"type":"message","nom":"Modou","texte":"mouah","plateforme":"t"})
    R=[e for e in E if e[1]=="bisou"]; print(R); assert R==[("reaction","bisou","Awa"),("reaction","bisou","Modou")]   # Awa trois fois de suite : une seule trace
    s=l.choisir(); r=await l.cerveau.decider(None,s); print(s["type"],r["geste"],r["dire"]); assert s["sens"][0]=="bisou" and "bisou" in r["dire"].lower()
asyncio.run(m()); print("OK")
