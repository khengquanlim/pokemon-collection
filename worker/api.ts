export interface Env { DB: D1Database; GITHUB_TOKEN?:string; GITHUB_OWNER?:string; GITHUB_REPO?:string }
const PBKDF2_ITERATIONS = 100_000;
const PBKDF2_SALT_BYTES = 16;
const PBKDF2_DERIVED_BYTES = 32;
const json = (body: unknown, statusOrInit: number | ResponseInit = 200, headers: HeadersInit = {}) => {
 const init = typeof statusOrInit === 'number' ? {status:statusOrInit,headers} : statusOrInit;
 return new Response(JSON.stringify(body), { ...init, headers: { 'content-type': 'application/json; charset=utf-8', 'cache-control': 'no-store', 'x-content-type-options':'nosniff', 'referrer-policy':'strict-origin-when-cross-origin', 'x-frame-options':'DENY', 'permissions-policy':'camera=(), microphone=(), geolocation=()', ...(init.headers||{}) } });
};
const enc = new TextEncoder();
const SUPPORTED_LANGUAGES = new Set(['EN','JP','ZH-CN','ZH-TW']);
function validImageUrl(value: unknown) { if (!value) return true; try { const url = new URL(String(value)); return url.protocol === 'https:' && String(value).length <= 1000; } catch { return false; } }
function validCustomPayload(body: any) { return !!body && typeof body === 'object' && !Array.isArray(body) && typeof body.name === 'string' && body.name.trim().length > 0 && body.name.length <= 160 && SUPPORTED_LANGUAGES.has(String(body.lang)) && (!body.collectorNumber || String(body.collectorNumber).length <= 120) && (!body.englishName || String(body.englishName).length <= 160) && (!body.setName || String(body.setName).length <= 200) && (!body.rarity || String(body.rarity).length <= 120) && validImageUrl(body.imageUrl) && JSON.stringify(body).length <= 20_000; }
const bytesToHex = (b: ArrayBuffer) => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
async function digest(value: string) { return bytesToHex(await crypto.subtle.digest('SHA-256', enc.encode(value))); }
async function userFor(request: Request, env: Env) {
 const token = request.headers.get('Cookie')?.split(';').map(v=>v.trim()).find(v=>v.startsWith('pc_session='))?.slice('pc_session='.length);
 if (!token) return null;
 const hash = await digest(token), now = Math.floor(Date.now()/1000);
 return env.DB.prepare('SELECT users.id, users.username, members.collection_id FROM sessions JOIN users ON users.id=sessions.user_id JOIN collection_members members ON members.user_id=users.id WHERE sessions.token_hash=? AND sessions.expires_at>? LIMIT 1').bind(hash,now).first<{id:string;username:string;collection_id:string}>();
}
async function authorized(request:Request,env:Env){
 const site = request.headers.get('Sec-Fetch-Site');
 const origin=request.headers.get('Origin');
 if (site === 'cross-site'||(origin&&new URL(origin).host!==new URL(request.url).host)) return {response:json({error:'Cross-site request blocked'},403)};
 const user = await userFor(request,env);
 return user ? {user} : {response:json({error:'Authentication required'},401)};
}
export async function handleApiRequest(request: Request, env: Env): Promise<Response> {
 const url = new URL(request.url), path = url.pathname.replace(/^\/api\/?/, '');
 const declaredLength = Number(request.headers.get('content-length') || 0);
 if (['POST','PATCH','PUT'].includes(request.method) && Number.isFinite(declaredLength) && declaredLength > 1_000_000) return json({error:'Request payload is too large'},413);
 if (path === 'health' && request.method === 'GET') return json({ok:true});
 if(path==='auth/login'&&(request.headers.get('Sec-Fetch-Site')==='cross-site'||(request.headers.get('Origin')&&new URL(request.headers.get('Origin')!).host!==url.host)))return json({error:'Cross-site request blocked'},403);
 if (path === 'auth/login' && request.method === 'POST') {
  let input:any; try {input=await request.json()} catch{return json({error:'Invalid JSON'},400)}
  const username=String(input?.username||'').trim(), password=String(input?.password||'');
  if (!username || !password || username.length>80 || password.length>200) return json({error:'Enter username and password'},400);
  const ip=request.headers.get('CF-Connecting-IP')||'unknown', ipHash=await digest(ip), now=Math.floor(Date.now()/1000);
  const attempt=await env.DB.prepare('SELECT attempts,window_start FROM login_attempts WHERE ip_hash=?').bind(ipHash).first<{attempts:number;window_start:number}>();
  if (attempt && now-attempt.window_start<900 && attempt.attempts>=10) return json({error:'Too many login attempts. Try again in 15 minutes.'},429);
  const row=await env.DB.prepare('SELECT id,username,password_hash FROM users WHERE username=? COLLATE NOCASE').bind(username).first<{id:string;username:string;password_hash:string}>();
  let valid=false;
  if(row){
   const [scheme,iterationValue,salt64,expected64]=row.password_hash.split('$');
   const iterations=Number(iterationValue);
   if(scheme==='pbkdf2'&&Number.isSafeInteger(iterations)&&iterations===PBKDF2_ITERATIONS&&salt64&&expected64){
    try {
     const salt=Uint8Array.from(atob(salt64),c=>c.charCodeAt(0));
     const expected=Uint8Array.from(atob(expected64),c=>c.charCodeAt(0));
     if(salt.length===PBKDF2_SALT_BYTES&&expected.length===PBKDF2_DERIVED_BYTES){
      const material=await crypto.subtle.importKey('raw',enc.encode(password),'PBKDF2',false,['deriveBits']);
      const derived=await crypto.subtle.deriveBits({name:'PBKDF2',hash:'SHA-256',salt,iterations},material,PBKDF2_DERIVED_BYTES*8);
      valid=bytesToHex(derived)===bytesToHex(expected.buffer);
     }
    } catch {
     // Bad or unsupported stored hashes are treated as failed authentication,
     // never allowed to turn the login endpoint into a runtime error.
     valid=false;
    }
   }
  }
  if(!row||!valid){
   await env.DB.prepare('INSERT INTO login_attempts(ip_hash,attempts,window_start) VALUES(?,1,?) ON CONFLICT(ip_hash) DO UPDATE SET attempts=CASE WHEN ?-window_start>=900 THEN 1 ELSE attempts+1 END, window_start=CASE WHEN ?-window_start>=900 THEN ? ELSE window_start END').bind(ipHash,now,now,now,now).run();
   return json({error:'Incorrect username or password'},401);
  }
  await env.DB.prepare('DELETE FROM login_attempts WHERE ip_hash=?').bind(ipHash).run();
  const token=bytesToHex(crypto.getRandomValues(new Uint8Array(32)).buffer), hash=await digest(token), expires=now+60*60*24*30;
  await env.DB.prepare('INSERT INTO sessions(token_hash,user_id,expires_at,created_at,last_seen) VALUES(?,?,?,?,?)').bind(hash,row.id,expires,now,now).run();
  const member=await env.DB.prepare('SELECT collection_id FROM collection_members WHERE user_id=? LIMIT 1').bind(row.id).first<{collection_id:string}>();
  return json({username:row.username,collectionId:member?.collection_id||null},{status:200,headers:{'set-cookie':`pc_session=${token}; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=${60*60*24*30}`}});
 }
 if (path === 'auth/logout' && request.method === 'POST') {
  const token=request.headers.get('Cookie')?.split(';').map(v=>v.trim()).find(v=>v.startsWith('pc_session='))?.slice('pc_session='.length);
  if(token) await env.DB.prepare('DELETE FROM sessions WHERE token_hash=?').bind(await digest(token)).run();
  return json({ok:true},{status:200,headers:{'set-cookie':'pc_session=; Path=/; HttpOnly; Secure; SameSite=Strict; Max-Age=0'}});
 }
 if(path==='auth/me'&&request.method==='GET'){
  const user=await userFor(request,env); return user?json({username:user.username,collectionId:user.collection_id}):json({error:'Authentication required'},401);
 }
 const auth=await authorized(request,env); if(!auth.user)return auth.response;
 const user=auth.user;
 if(path==='collection'&&request.method==='GET'){
  const {results}=await env.DB.prepare('SELECT card_id AS cardId, variant_id AS variantId, status, quantity, added_by AS addedBy, created_at AS createdAt, updated_at AS updatedAt FROM collection_items WHERE collection_id=? ORDER BY updated_at DESC').bind(user.collection_id).all();
  return json({items:results,username:user.username,collectionId:user.collection_id,serverTime:new Date().toISOString()});
 }
 if(path==='collection'&&request.method==='POST'){
  let body:any;try{body=await request.json()}catch{return json({error:'Invalid JSON'},400)}
  const cardId=String(body?.cardId||''),variant=String(body?.variantId||'normal'),status=body?.status,quantity=Math.max(1,Math.min(999,Math.trunc(Number(body?.quantity)||1)));
  if(!cardId||cardId.length>220||variant.length>80||!['Wishlist','Ordered','Owned'].includes(status))return json({error:'Invalid collection item'},400);
  await env.DB.prepare(`INSERT INTO collection_items(collection_id,card_id,variant_id,status,quantity,added_by) VALUES(?,?,?,?,?,?) ON CONFLICT(collection_id,card_id,variant_id) DO UPDATE SET status=excluded.status,quantity=CASE WHEN excluded.status='Owned' THEN excluded.quantity ELSE 1 END,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')`).bind(user.collection_id,cardId,variant,status,status==='Owned'?quantity:1,user.id).run();
  return json({ok:true});
 }
 if(path==='collection/remap'&&request.method==='POST'){
  let body:any;try{body=await request.json()}catch{return json({error:'Invalid JSON'},400)}
  const mappings=Array.isArray(body?.mappings)?body.mappings:[];
  if(mappings.length>3000)return json({error:'ID migration is limited to 3,000 mappings per request'},413);
  let migrated=0,conflicts=0;
  const checked:{oldId:string;newId:string}[]=mappings.map((pair:any)=>({oldId:String(pair?.oldId||''),newId:String(pair?.newId||'')}));
  if(checked.some(pair=>!pair.oldId||!pair.newId||pair.oldId===pair.newId||pair.oldId.length>220||pair.newId.length>220))return json({error:'Invalid catalogue ID mapping'},400);
  for(let offset=0;offset<checked.length;offset+=40){
   const chunk=checked.slice(offset,offset+40);
   const statements=chunk.flatMap(pair=>[
    env.DB.prepare('SELECT COUNT(*) AS count FROM collection_items old JOIN collection_items current ON current.collection_id=old.collection_id AND current.card_id=? AND current.variant_id=old.variant_id WHERE old.collection_id=? AND old.card_id=?').bind(pair.newId,user.collection_id,pair.oldId),
    env.DB.prepare('UPDATE collection_items AS old SET card_id=?,updated_at=strftime(\'%Y-%m-%dT%H:%M:%fZ\',\'now\') WHERE collection_id=? AND card_id=? AND NOT EXISTS (SELECT 1 FROM collection_items current WHERE current.collection_id=old.collection_id AND current.card_id=? AND current.variant_id=old.variant_id)').bind(pair.newId,user.collection_id,pair.oldId,pair.newId)
   ]);
   const results=await env.DB.batch(statements);
   for(let i=0;i<chunk.length;i++){
    conflicts+=Number((results[i*2] as any)?.results?.[0]?.count||0);
    migrated+=Number(results[i*2+1]?.meta?.changes||0);
   }
  }
  return json({ok:true,migrated,conflicts});
 }
 if(path==='collection'&&request.method==='DELETE'){
  const cardId=url.searchParams.get('cardId'),variant=url.searchParams.get('variantId')||'normal';
  if(!cardId)return json({error:'cardId is required'},400);
  await env.DB.prepare('DELETE FROM collection_items WHERE collection_id=? AND card_id=? AND variant_id=?').bind(user.collection_id,cardId,variant).run();
  return json({ok:true});
 }
 if(path==='collection/adjust'&&request.method==='POST'){
  let body:any;try{body=await request.json()}catch{return json({error:'Invalid JSON'},400)}
  const cardId=String(body?.cardId||''),variant=String(body?.variantId||'normal'),delta=Math.trunc(Number(body?.delta));
  if(!cardId||![-1,1].includes(delta))return json({error:'Invalid quantity adjustment'},400);
  if(delta===1) await env.DB.prepare(`INSERT INTO collection_items(collection_id,card_id,variant_id,status,quantity,added_by) VALUES(?,?,?,'Owned',1,?) ON CONFLICT(collection_id,card_id,variant_id) DO UPDATE SET status='Owned',quantity=quantity+1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')`).bind(user.collection_id,cardId,variant,user.id).run();
  else await env.DB.prepare(`UPDATE collection_items SET quantity=quantity-1,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now') WHERE collection_id=? AND card_id=? AND variant_id=? AND status='Owned' AND quantity>1`).bind(user.collection_id,cardId,variant).run();
  return json({ok:true});
 }
 if(path==='collection/import'&&request.method==='POST'){
  let body:any;try{body=await request.json()}catch{return json({error:'Invalid JSON'},400)}
  const incoming=Array.isArray(body?.items)?body.items:[];
  if(incoming.length>2000)return json({error:'Import is limited to 2,000 item rows per request'},413);
  const deduped=new Map<string,{cardId:string;variantId:string;status:string;quantity:number}>();
  for(const row of incoming){
   const cardId=String(row?.cardId||''),variantId=String(row?.variantId||'normal'),status=String(row?.status||''),quantity=Math.trunc(Number(row?.quantity)||0);
   if(!cardId||cardId.length>220||variantId.length>160||!['Wishlist','Ordered','Owned'].includes(status)||quantity<1||quantity>9999)return json({error:'Import contains an invalid collection item'},400);
   deduped.set(`${cardId}\u0000${variantId}`,{cardId,variantId,status,quantity});
  }
  const statements=[...deduped.values()].map(item=>env.DB.prepare(`INSERT INTO collection_items(collection_id,card_id,variant_id,status,quantity,added_by) VALUES(?,?,?,?,?,?) ON CONFLICT(collection_id,card_id,variant_id) DO UPDATE SET status=excluded.status,quantity=excluded.quantity,updated_at=strftime('%Y-%m-%dT%H:%M:%fZ','now')`).bind(user.collection_id,item.cardId,item.variantId,item.status,item.status==='Owned'?item.quantity:1,user.id));
  for(let i=0;i<statements.length;i+=100)await env.DB.batch(statements.slice(i,i+100));
  return json({ok:true,imported:deduped.size});
 }
 if(path==='catalogue/sync'&&request.method==='POST'){
  if(!env.GITHUB_TOKEN||!env.GITHUB_OWNER||!env.GITHUB_REPO)return json({error:'Manual catalogue sync is not configured. Use the repository GitHub Actions workflow_dispatch.'},503);
  const now=Math.floor(Date.now()/1000),previous=await env.DB.prepare('SELECT requested_at AS requestedAt FROM catalogue_sync_requests ORDER BY requested_at DESC LIMIT 1').first<{requestedAt:number}>();
  if(previous&&now-previous.requestedAt<3600)return json({error:'A catalogue sync was requested recently. Try again later.',requestedAt:previous.requestedAt},429);
  const endpoint=`https://api.github.com/repos/${encodeURIComponent(env.GITHUB_OWNER)}/${encodeURIComponent(env.GITHUB_REPO)}/actions/workflows/catalogue-sync.yml/dispatches`;
  const dispatched=await fetch(endpoint,{method:'POST',headers:{'accept':'application/vnd.github+json','authorization':`Bearer ${env.GITHUB_TOKEN}`,'x-github-api-version':'2022-11-28','user-agent':'Cardfolio-Tracker'},body:JSON.stringify({ref:'main'})});
  if(!dispatched.ok)return json({error:`GitHub rejected the workflow dispatch (${dispatched.status}). Check the repository settings and token scope.`},502);
  await env.DB.prepare('INSERT INTO catalogue_sync_requests(requested_by,requested_at) VALUES(?,?)').bind(user.id,now).run();
  return json({ok:true,message:'Catalogue sync queued in GitHub Actions.'},202);
 }
 if(path==='custom-cards'&&request.method==='GET'){
  const {results}=await env.DB.prepare('SELECT id,payload,created_at AS createdAt FROM custom_cards WHERE collection_id=? ORDER BY created_at DESC').bind(user.collection_id).all<{id:string;payload:string;createdAt:string}>();
  return json({cards:results.map(row=>({id:row.id,...JSON.parse(row.payload),createdAt:row.createdAt}))});
 }
 if(path==='custom-cards'&&request.method==='POST'){
  let body:any;try{body=await request.json()}catch{return json({error:'Invalid JSON'},400)}
  const id=`custom:${crypto.randomUUID()}`;
  if(!validCustomPayload(body))return json({error:'Invalid custom card. Check the language, required fields, lengths and image URL.'},400);
  await env.DB.prepare('INSERT INTO custom_cards(id,collection_id,payload,created_by) VALUES(?,?,?,?)').bind(id,user.collection_id,JSON.stringify(body),user.id).run();
  return json({id,...body},201);
 }
 if(path.startsWith('custom-cards/')&&request.method==='PATCH'){
  const id=decodeURIComponent(path.slice('custom-cards/'.length));let body:any;try{body=await request.json()}catch{return json({error:'Invalid JSON'},400)}
  const existing=await env.DB.prepare('SELECT payload FROM custom_cards WHERE id=? AND collection_id=?').bind(id,user.collection_id).first<{payload:string}>();if(!existing)return json({error:'Custom card not found'},404);
  const payload={...JSON.parse(existing.payload),...body};if(!validCustomPayload(payload))return json({error:'Invalid custom card. Check the language, required fields, lengths and image URL.'},400);
  await env.DB.prepare('UPDATE custom_cards SET payload=? WHERE id=? AND collection_id=?').bind(JSON.stringify(payload),id,user.collection_id).run();return json({id,...payload});
 }
 if(path.startsWith('custom-cards/')&&request.method==='DELETE'){
  const id=decodeURIComponent(path.slice('custom-cards/'.length));await env.DB.batch([env.DB.prepare('DELETE FROM collection_items WHERE collection_id=? AND card_id=?').bind(user.collection_id,id),env.DB.prepare('DELETE FROM custom_cards WHERE id=? AND collection_id=?').bind(id,user.collection_id)]);return json({ok:true});
 }
 return json({error:'Not found'},404);
}
