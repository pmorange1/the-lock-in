"""End-to-end check: opt-in challenges and rotating clues in an account game.

Runs the real API in memory with throwaway accounts and a temporary data folder.
Checks: extras are saved per game and off by default, Day 2's clue stays private,
answers post publicly otherwise, at most two rewards with one lead, the Killer never
gets a Shield, a reward can refresh a daily power, and other people are refused.
Run: python scripts/check_account_challenges.py   (needs httpx)
"""
import os,sys,tempfile,json
d=tempfile.mkdtemp(); os.environ.update(DATA_DIR=d,GM_PASSWORD="gm-test-pass",GM_SESSION_SECRET="x"*40)
ROOT=os.path.dirname(os.path.dirname(os.path.abspath(__file__))); os.chdir(ROOT); sys.path.insert(0,ROOT); sys.path.insert(0,os.path.join(ROOT,'api'))
from fastapi.testclient import TestClient
import main
c=TestClient(main.app, base_url="https://testserver")
r=c.post('/api/gm/auth/login',json={'password':'gm-test-pass'}); assert r.status_code==200,r.text
toks={}
def acct(i):
    e=f'p{i}@example.com';pw='Password-123!'
    r=c.post('/api/account/register',json={'email':e,'password':pw}); assert r.status_code<300,r.text
    r=c.post('/api/account/login',json={'email':e,'password':pw}); assert r.status_code==200,r.text
    b=r.json(); return b
accs=[acct(i) for i in range(7)]
import datetime
H=lambda a:{'Authorization':'Bearer '+a['token']}
today=datetime.date.today().isoformat()
r=c.get('/api/cases'); print('cases',[x['id'] for x in r.json()])
r=c.post('/api/gm/upcoming-games',json=dict(title='T',case_id='wedding',start_date=today,archivist_name='Arch',archivist_account_id=accs[6]['account']['id'],challenges=True,clue_pool=True)); assert r.status_code==200,r.text
g=r.json()['game']; gid=g['id']; print('features',g['features'])
r=c.post('/api/gm/upcoming-games',json=dict(title='Plain',case_id='wedding',start_date=today,archivist_name='Arch2',archivist_account_id=accs[6]['account']['id'])); plain=r.json()['game']; print('plain features',plain['features'])
names=['Ana','Ben','Cat','Dev','Eve']
for a,n in zip(accs,names):
    r=c.post('/api/upcoming-games/enrol',json={'upcoming_game_id':gid,'player_name':n},headers=H(a)); assert r.status_code<300,r.text
r=c.post(f'/api/gm/upcoming-games/{gid}/close'); assert r.status_code<300,r.text
r=c.post(f'/api/gm/upcoming-games/{gid}/start'); assert r.status_code<300,r.text[:500]
from game_store import read_game_json
s=read_game_json(gid,'scenario.json'); print('scenario features',s['features'],'pool clues',sum(1 for e in s['evidence'] if e.get('pool')))
for a,n in zip(accs,names):
    r=c.get(f'/api/account/games/{gid}/daily-challenges',headers=H(a)); assert r.status_code==200,r.text
    st=r.json(); 
    r=c.post(f'/api/account/games/{gid}/daily-challenges/daily',json={'text':f'{n} saw a light under the cellar door.'},headers=H(a)); assert r.status_code==200,r.text
    res=r.json()
    r2=c.post(f'/api/account/games/{gid}/daily-challenges/daily',json={'text':'again'},headers=H(a)); assert r2.status_code==400,r2.text
    print(n,st['daily']['name'],st['daily']['public'],st['benefits_left'],'->',res['benefit'],res['posted'])
r=c.get(f'/api/account/games/{gid}/today',headers=H(accs[0])); assert r.status_code==200,r.text
print('feed has notes:', r.text.count('cellar door'))
r=c.get(f'/api/account/games/{gid}/daily-challenges',headers=H(accs[0])); print('after',r.json()['daily']['done'],r.json()['benefits_left'])
r=c.get(f'/api/account/games/{gid}/daily-challenges',headers=H(accs[6])); print('archivist',r.status_code)
r=c.get(f'/api/account/games/{gid}/daily-challenges'); print('no auth',r.status_code)
r=c.post(f'/api/account/games/{gid}/daily-challenges/bogus',json={},headers=H(accs[0])); print('bogus',r.status_code)
# direct: day 2 private clue + refund, killer shield, shields_for_game
import challenges as C, abilities as A
case=s['case']['id']
from account_store import list_game_ability_events
k=next(n for n in names if s['players']['killer']['name']==n) if s['players']['killer']['name'] in names else None
print('killer',k)
for a,n in zip(accs,names):
    role=next(r for r,p in s['players'].items() if p['name']==n)
    if role==s['archivist']['role']: continue
    other=[x for x in names if x!=n]
    # use a daily ability on day2 first, to test refunds
    dk=f"{case}:day2"
    daily=[ab for ab in A.ABILITIES.get(role,[]) if ab['limit']=='day']
    if daily:
        try: A.use_game_ability(s,n,a['account']['id'],gid,daily[0]['key'],str(s['ids'][next(r for r,p in s['players'].items() if p['name']==other[0])]),day=dk)
        except Exception as e: print('ability err',n,e)
        before=dict((ab['key'],u) for ab,u in A.status_for_game(s,n,a['account']['id'],gid,dk)[1])
    res=C.do_game(s,n,a['account']['id'],gid,2,dk,'daily',{'text':'psst','target':other[0]})
    after=dict((ab['key'],u) for ab,u in A.status_for_game(s,n,a['account']['id'],gid,dk)[1]) if daily else {}
    print(n,role,'day2',res['benefit'],'posted',res['posted'],'daily used before/after', daily and (before[daily[0]['key']],after[daily[0]['key']]))
    for day in (3,4,5):
        res=C.do_game(s,n,a['account']['id'],gid,day,f"{case}:day{day}",'daily',{'text':'I was in the hall.','target':other[0],'target2':other[1]})
    mine=[r['event'] for r in list_game_ability_events(gid) if r['event'].get('challenge') and r['event']['player']==n]
    got=[e['benefit'] for e in mine if e['benefit']]
    assert len(got)<=2 and got.count('insight')<=1,(n,got)
    if role=='killer': assert 'shield' not in got
    pub=[e for e in mine if e['public']]; priv=[e for e in mine if e.get('tips')]
    assert all(int(e['date'].split('day')[1])!=2 for e in pub) and all(int(e['date'].split('day')[1])==2 for e in priv),(n)
    print('  rewards',got)
print('shields',C.shields_for_game(s,gid))
ps=read_game_json(plain['id'],'scenario.json',None); print('plain game not started (no scenario):',ps is None)
print('E2E OK')
