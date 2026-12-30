import asyncio,os,sys,json,time
os.environ['MOUNS_PORT']='8793'; os.environ.pop('MOUNS_MOT_DE_PASSE',None)
sys.path[:0]=['.','../..']; S=sys.argv.pop(1)
import serveur; from aiohttp import ClientSession; from pathlib import Path
L=[]; o=serveur.Live.__init__
def i(self,*a,**k): o(self,*a,**k); L.append(self); self.r=dict(self.r,jeu_duree_s=3); self.fichier_questions=Path(S)/'q.txt'
serveur.Live.__init__=i; pr=serveur.principal; t0=time.time()
async def test():
    await asyncio.sleep(1.5); l=L[0]
    async with ClientSession() as c, c.ws_connect('http://127.0.0.1:8793/ws?role=scene') as w, c.ws_connect('http://127.0.0.1:8793/ws?role=regie') as g:
        async def dire(n,t,ty='message'): await l.recevoir({'type':ty,'nom':n,'texte':t,'plateforme':'tiktok'})
        async def scenario():
            await asyncio.sleep(4); await dire('Awa','je peux avoir un avatar comme toi ?')
            await asyncio.sleep(3); await dire('Fatou','je suis couturière'); await dire('Moussa','une rose','cadeau')
            await asyncio.sleep(6); await dire('Modou','quelle est la capitale du Pérou ?')
            await asyncio.sleep(4); await g.send_json({'type':'ordre','ordre':'jeu'})
            for _ in range(400):
                await asyncio.sleep(.1)
                if l.jeux.actuel and l.jeux.actuel.get('fin'): break
            for n,t in [('Awa','2'),('Moussa','2'),('Pape','1')]: await dire(n,t)
        x=asyncio.create_task(scenario())
        async for m in w:
            d=json.loads(m.data); T=round(time.time()-t0,1)
            if d['type']=='parle':
                print(T,d['situation'],'|',d['texte'][:110],'|',[k for k in('public','jeu','resultat') if d.get(k)],flush=True)
                async def fin(i=d['id']): await asyncio.sleep(2); await w.send_json({'type':'fini','id':i})
                asyncio.create_task(fin())
            elif d['type']!='etat': print(T,'   >',json.dumps(d,ensure_ascii=False)[:130],flush=True)
            if x.done() and x.exception(): raise x.exception()
async def principal(a):
    async def lim():
        try: await asyncio.wait_for(test(),70)
        except TimeoutError: pass
        except BaseException: __import__('traceback').print_exc()
        print('gardées régie:',list(getattr(L[0],'gardees',[]))[:3],flush=True); os._exit(0)
    t=asyncio.create_task(lim()); await pr(a)
serveur.principal=principal; serveur.main()
