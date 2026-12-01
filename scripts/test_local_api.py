#!/usr/bin/env python3
"""Local D1/Workers integration check; seeds and removes disposable users."""
import base64, hashlib, json, os, secrets, subprocess, sys, urllib.error, urllib.request, uuid
sys.path.insert(0,'scripts')
from provision_users import PBKDF2_ITERATIONS, password_hash

BASE=os.environ.get('APP_URL','http://127.0.0.1:8787')
def q(x): return "'"+str(x).replace("'","''")+"'"
def sql(command):
 path='.cache/local-test.sql';os.makedirs('.cache',exist_ok=True);open(path,'w',encoding='utf-8').write(command)
 subprocess.run(['node','node_modules/wrangler/bin/wrangler.js','d1','execute','pokemon-collection','--local','--file='+path],check=True,stdout=subprocess.DEVNULL)
class Client:
 def __init__(self): self.cookie=''
 def request(self,path,method='GET',body=None):
  data=json.dumps(body).encode() if body is not None else None
  headers={'content-type':'application/json'}
  if self.cookie:headers['cookie']=self.cookie
  req=urllib.request.Request(BASE+'/'+path.lstrip('/'),data=data,method=method,headers=headers)
  try:
   with urllib.request.urlopen(req,timeout=15) as r:
    if r.headers.get('set-cookie'):self.cookie=r.headers.get('set-cookie').split(';',1)[0]
    return r.status,json.loads(r.read() or b'{}'),r.headers
  except urllib.error.HTTPError as e:return e.code,json.loads(e.read() or b'{}'),e.headers
def client():return Client()
def request(opener,path,method='GET',body=None):
 data=json.dumps(body).encode() if body is not None else None
 req=urllib.request.Request(BASE+'/'+path.lstrip('/'),data=data,method=method,headers={'content-type':'application/json'})
 try:
  with opener.open(req,timeout=15) as r:return r.status,json.loads(r.read() or b'{}'),r.headers
 except urllib.error.HTTPError as e:return e.code,json.loads(e.read() or b'{}'),e.headers
def main():
 collection,user1,user2,card=[str(uuid.uuid4()) for _ in range(4)];names=['test-'+secrets.token_hex(5),'test-'+secrets.token_hex(5)];password='Test-'+secrets.token_urlsafe(24)
 assert PBKDF2_ITERATIONS==100000
 hashed=password_hash(password)
 sql(f"INSERT INTO collections(id,name) VALUES({q(collection)},'Integration test'); INSERT INTO users(id,username,password_hash) VALUES({q(user1)},{q(names[0])},{q(hashed)}); INSERT INTO users(id,username,password_hash) VALUES({q(user2)},{q(names[1])},{q(hashed)}); INSERT INTO collection_members(collection_id,user_id,role) VALUES({q(collection)},{q(user1)},'owner'); INSERT INTO collection_members(collection_id,user_id,role) VALUES({q(collection)},{q(user2)},'member');")
 try:
  a=client();b=client()
  assert a.request('api/collection')[0]==401,'Unauthenticated read must be denied'
  assert a.request('api/custom-cards')[0]==401,'Unauthenticated custom-card reads must be denied'
  assert a.request('api/collection/remap','POST',{'mappings':[]})[0]==401,'Unauthenticated ownership remapping must be denied'
  s,login,login_headers=a.request('api/auth/login','POST',{'username':names[0],'password':password});assert s==200,login
  cookie=login_headers.get('set-cookie','');assert all(flag in cookie for flag in ('HttpOnly','Secure','SameSite=Strict')),'Session cookie security attributes must remain enabled'
  s,login2,_=b.request('api/auth/login','POST',{'username':names[1],'password':password});assert s==200 and login2['collectionId']==login['collectionId']
  assert a.request('api/auth/me')[0]==200
  assert a.request('api/collection')[1]['items']==[]
  legacy_salt=secrets.token_bytes(16);legacy_digest=hashlib.pbkdf2_hmac('sha256',password.encode(),legacy_salt,310000,32)
  legacy_hash='pbkdf2$310000$'+base64.b64encode(legacy_salt).decode()+'$'+base64.b64encode(legacy_digest).decode()
  sql(f"UPDATE users SET password_hash={q(legacy_hash)} WHERE id={q(user1)};")
  try:
   status,legacy_body,_=client().request('api/auth/login','POST',{'username':names[0],'password':password})
   assert status==401 and legacy_body.get('error')=='Incorrect username or password',f'Unsupported 310,000-iteration legacy hash must fail cleanly, got {status}: {legacy_body}'
  finally:
   sql(f"UPDATE users SET password_hash={q(hashed)} WHERE id={q(user1)};")
  legacy='tcgdex:en:legacy-'+uuid.uuid4().hex; native='cardcorpus:english/test-set:'+uuid.uuid4().hex
  a.request('api/collection','POST',{'cardId':legacy,'variantId':'holo','status':'Owned','quantity':4})
  remap=a.request('api/collection/remap','POST',{'mappings':[{'oldId':legacy,'newId':native}]})
  assert remap[0]==200 and remap[1]['migrated']==1,remap
  migrated=next(x for x in a.request('api/collection')[1]['items'] if x['cardId']==native)
  assert migrated['status']=='Owned' and migrated['quantity']==4 and migrated['variantId']=='holo'
  legacy_collision='tcgdex:en:collision-'+uuid.uuid4().hex; native_collision='cardcorpus:english/test-set:'+uuid.uuid4().hex
  a.request('api/collection','POST',{'cardId':legacy_collision,'variantId':'normal','status':'Ordered','quantity':1})
  a.request('api/collection','POST',{'cardId':native_collision,'variantId':'normal','status':'Owned','quantity':3})
  collision=a.request('api/collection/remap','POST',{'mappings':[{'oldId':legacy_collision,'newId':native_collision}]})
  assert collision[0]==200 and collision[1]['conflicts']==1,collision
  preserved=a.request('api/collection')[1]['items']
  assert any(x['cardId']==legacy_collision and x['status']=='Ordered' for x in preserved)
  assert any(x['cardId']==native_collision and x['status']=='Owned' and x['quantity']==3 for x in preserved)
  a.request('api/collection?cardId='+native+'&variantId=holo','DELETE')
  a.request('api/collection?cardId='+legacy_collision+'&variantId=normal','DELETE')
  a.request('api/collection?cardId='+native_collision+'&variantId=normal','DELETE')
  assert a.request('api/collection','POST',{'cardId':card,'status':'Wishlist','quantity':1})[0]==200
  assert b.request('api/collection')[1]['items'][0]['status']=='Wishlist'
  b.request('api/collection','POST',{'cardId':card,'status':'Ordered','quantity':1})
  assert a.request('api/collection')[1]['items'][0]['status']=='Ordered'
  a.request('api/collection','POST',{'cardId':card,'status':'Owned','quantity':1})
  b.request('api/collection/adjust','POST',{'cardId':card,'delta':1})
  assert a.request('api/collection')[1]['items'][0]['quantity']==2
  # Live CardCorpus synchronization is intentionally opt-in so routine API tests
  # cannot stall on an upstream download. Run it separately with LIVE_CATALOGUE_SYNC=1.
  if os.environ.get('LIVE_CATALOGUE_SYNC') == '1':
   subprocess.run([sys.executable,'scripts/ingest_catalogue.py','--workers','40'],check=True,stdout=subprocess.DEVNULL)
  assert any(x['cardId']==card and x['quantity']==2 for x in a.request('api/collection')[1]['items'])
  a.request('api/collection','POST',{'cardId':card,'variantId':'reverse','status':'Owned','quantity':1})
  assert len(b.request('api/collection')[1]['items'])==2
  a.request('api/collection/import','POST',{'items':[{'cardId':card,'variantId':'normal','status':'Owned','quantity':3},{'cardId':card,'variantId':'normal','status':'Owned','quantity':3}]})
  assert a.request('api/collection')[1]['items'][0]['quantity']==3
  status,custom,_=a.request('api/custom-cards','POST',{'name':'Test Eevee','lang':'EN','collectorNumber':'TEST-1'});assert status==201
  custom_id=custom['id'];assert any(x['id']==custom_id for x in b.request('api/custom-cards')[1]['cards'])
  assert a.request('api/custom-cards/'+custom_id,'PATCH',{'rarity':'Test Rare'})[1]['rarity']=='Test Rare'
  assert a.request('api/custom-cards/'+custom_id,'DELETE')[0]==200
  b.request('api/collection?cardId='+card+'&variantId=normal','DELETE')
  assert len(a.request('api/collection')[1]['items'])==1
  a.request('api/auth/logout','POST',{})
  assert a.request('api/collection')[0]==401
  print('PASS: Worker-compatible password hashes, graceful 310,000-iteration legacy rejection, secure session cookies, authentication, protected reads, shared two-user collection, catalogue refresh ownership preservation, legacy ID remapping without loss or collision overwrite, statuses, quantities, import, custom-card CRUD, deletion, logout')
 finally:
  sql(f"DELETE FROM collections WHERE id={q(collection)}; DELETE FROM users WHERE id IN ({q(user1)},{q(user2)});")
if __name__=='__main__':main()
