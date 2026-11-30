#!/usr/bin/env python3
"""Generate initial D1 SQL for two users and their shared collection."""
import base64, getpass, hashlib, secrets, sys, uuid

def sql(s): return "'" + s.replace("'", "''") + "'"
def password_hash(password):
    salt=secrets.token_bytes(16); iterations=310_000
    key=hashlib.pbkdf2_hmac('sha256',password.encode(),salt,iterations,dklen=32)
    return 'pbkdf2$%d$%s$%s'%(iterations,base64.b64encode(salt).decode(),base64.b64encode(key).decode())

def main():
    usernames=[input('First username: ').strip(),input('Second username: ').strip()]
    if not all(usernames) or usernames[0].casefold()==usernames[1].casefold(): raise SystemExit('Enter two unique usernames.')
    passwords=[getpass.getpass(f'Password for {name}: ') for name in usernames]
    if any(len(x)<12 for x in passwords): raise SystemExit('Use passwords with at least 12 characters.')
    c=str(uuid.uuid4()); ids=[str(uuid.uuid4()),str(uuid.uuid4())]
    statements=[f"INSERT INTO collections(id,name) VALUES({sql(c)},'Shared collection');"]
    for i,(name,pw) in enumerate(zip(usernames,passwords)):
        statements.append(f"INSERT INTO users(id,username,password_hash) VALUES({sql(ids[i])},{sql(name)},{sql(password_hash(pw))});")
        statements.append(f"INSERT INTO collection_members(collection_id,user_id,role) VALUES({sql(c)},{sql(ids[i])},{sql('owner' if i==0 else 'member')});")
    path='provision-users.sql'
    open(path,'w',encoding='utf-8').write('\n'.join(statements)+'\n')
    print(f'Wrote {path}. Apply it using: npx wrangler d1 execute pokemon-collection --remote --file={path}')

if __name__=='__main__': main()
