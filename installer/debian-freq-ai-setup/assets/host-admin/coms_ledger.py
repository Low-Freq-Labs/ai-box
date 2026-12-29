"""Fixed Discord metadata queries and scoped proven-local-refusal retry, as freq-discord."""
import json
from pathlib import Path
import sqlite3
import sys

LEDGER=Path('/var/lib/freq-discord/deliveries.sqlite')

def query(action,filename=None):
    path=LEDGER
    if path.is_symlink():raise ValueError('Unsafe ledger')
    db=sqlite3.connect('file:'+str(path)+('?mode=rw' if action=='retry-local' else '?mode=ro'),uri=True,timeout=3)
    try:
        if action=='retry-local':
            db.execute('BEGIN IMMEDIATE')
            row=db.execute('SELECT digest,status FROM deliveries WHERE name=?',(filename,)).fetchone()
            receipt=db.execute('SELECT remote_id,boundary FROM delivery_receipts WHERE name=?',(filename,)).fetchone()
            if not row or row[1]!='local-refused' or receipt!=(None,'ATTACHMENT_LOCAL_REFUSED'):
                raise ValueError('Original attachment is not proven locally refused before POST')
            db.execute('CREATE TABLE IF NOT EXISTS attachment_recovery (name TEXT, digest TEXT, before_status TEXT, action TEXT, at TEXT DEFAULT CURRENT_TIMESTAMP)')
            db.execute('INSERT INTO attachment_recovery(name,digest,before_status,action) VALUES (?,?,?,?)',
                       (filename,row[0],row[1],'SCOPED_ORIGINAL_LOCAL_RETRY'))
            db.execute('UPDATE deliveries SET status=? WHERE name=?',('retry-local-ready',filename))
            db.execute('UPDATE delivery_receipts SET boundary=? WHERE name=?',('ORIGINAL_LOCAL_RETRY_QUEUED',filename))
            db.commit()
            return dict(filename=filename,state='ORIGINAL_LOCAL_RETRY_QUEUED',original_digest=row[0],new_identity=False)
        if action=='health':return dict(db.execute('SELECT substr(status,1,40),count(*) FROM deliveries GROUP BY status LIMIT 10'))
        row=db.execute('SELECT substr(digest,1,64),substr(status,1,40) FROM deliveries WHERE name=?',(filename,)).fetchone()
        result={'filename':filename,'state':'DISCORD_POSTED' if row and row[1]=='posted' else 'DELIVERY_UNCERTAIN' if row else 'NO_ATTEMPT_RECORDED',
                'envelope_sha256':row[0] if row else None,'human_read_claimed':False}
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='delivery_receipts'").fetchone():
            r=db.execute('SELECT substr(remote_id,1,80),substr(boundary,1,80),substr(updated_at,1,80) FROM delivery_receipts WHERE name=?',(filename,)).fetchone()
            if r:result.update(discord_message_id=r[0],discord_boundary=r[1],discord_updated_at=r[2])
        if db.execute("SELECT 1 FROM sqlite_master WHERE name='attachment_receipts'").fetchone():
            a=db.execute('SELECT substr(safe_json,1,8192) FROM attachment_receipts WHERE name=?',(filename,)).fetchone()
            if a: result['discord_attachment']=json.loads(a[0])
        return result
    finally:db.close()

if __name__=='__main__':print(json.dumps(query(*sys.argv[1:])))
