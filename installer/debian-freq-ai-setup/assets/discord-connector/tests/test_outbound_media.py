import asyncio
import hashlib
import importlib.util
import json
import os
from pathlib import Path
import pwd
import tempfile
import unittest
from unittest.mock import AsyncMock, patch

import attachments
from connector import Connector, read_record


class MediaTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.root = Path(self.temp.name)
        self.root.chmod(0o755)
        self.sender = pwd.getpwuid(os.geteuid()).pw_name
        self.media = self.root / 'art.png'
        self.data = b'\x89PNG\r\n\x1a\nfixture-media'
        self.media.write_bytes(self.data)
        self.media.chmod(0o644)
        self.digest = hashlib.sha256(self.data).hexdigest()

    def tearDown(self):
        self.temp.cleanup()

    def read(self, path=None, digest=None):
        return attachments.read_media(path or self.media, self.sender, digest or self.digest, self.root)

    def test_public_exact_own_media(self):
        data, meta = self.read()
        self.assertEqual(data, self.data)
        self.assertEqual(meta['content_type'], 'image/png')

    def test_no_private_file_or_ancestor(self):
        self.media.chmod(0o600)
        with self.assertRaises(ValueError): self.read()
        self.media.chmod(0o644)
        self.root.chmod(0o700)
        with self.assertRaises(ValueError): self.read()

    def test_wrong_hash_refused(self):
        with self.assertRaises(ValueError): self.read(digest='0'*64)

    def test_peer_owner_refused(self):
        other = 'root' if self.sender != 'root' else 'nobody'
        with self.assertRaises(ValueError):
            attachments.read_media(self.media, other, self.digest, self.root)

    def test_symlink_and_hardlink_refused(self):
        link = self.root / 'link.png'
        link.symlink_to(self.media)
        with self.assertRaises(OSError): self.read(link)
        link.unlink()
        os.link(self.media, link)
        with self.assertRaises(ValueError): self.read()

    def test_parent_symlink_refused(self):
        directory = self.root / 'real'
        directory.mkdir()
        file = directory / 'art.png'
        file.write_bytes(self.data)
        file.chmod(0o644)
        (self.root / 'alias').symlink_to(directory, target_is_directory=True)
        with self.assertRaises(OSError): self.read(self.root / 'alias/art.png')

    def test_fifo_does_not_block(self):
        self.media.unlink()
        os.mkfifo(self.media, 0o644)
        with self.assertRaises(ValueError): self.read()

    def test_file_type_and_oversize_refused(self):
        self.media.write_bytes(b'credential-text')
        with self.assertRaises(ValueError): self.read(digest=hashlib.sha256(self.media.read_bytes()).hexdigest())
        with self.media.open('wb') as f: f.truncate(attachments.MAX_BYTES+1)
        with self.assertRaises(ValueError): self.read()

    def test_media_outside_projects_refused(self):
        with self.assertRaises(ValueError):
            attachments.read_media('/etc/passwd', self.sender, self.digest)

    def test_policy_missing_or_unselected_refuses(self):
        with self.assertRaises(FileNotFoundError):
            attachments.permitted(self.sender, self.root/'absent')
        p = self.root/'policy.json'
        p.write_text('{"schema":1,"agents":[]}')
        with self.assertRaises(ValueError): attachments.permitted(self.sender, p)

    def test_mp4_metadata_qualification(self):
        def box(name, data): return (8+len(data)).to_bytes(4,'big')+name+data
        a=box(b'ftyp',b'isom')+box(b'moov',b'old')+box(b'mdat',b'encoded-video-and-audio')
        b=box(b'ftyp',b'isom')+box(b'moov',b'new')+box(b'mdat',b'encoded-video-and-audio')
        self.assertEqual(attachments.mp4_payload(a),attachments.mp4_payload(b))
        with self.assertRaises(ValueError): attachments.mp4_payload(b'broken')

    def test_schema_forgery_and_caption_bound(self):
        _, meta=self.read()
        record=dict(schema=2,sender=self.sender,title='title',message='caption',attachments=[meta])
        p=self.root/f'2026-12-28_123456_1234_123_{self.sender}.json'
        p.write_text(json.dumps(record));p.chmod(0o660)
        self.assertEqual(read_record(p,[self.sender])[0],record)
        record['schema']=1;p.write_text(json.dumps(record))
        with self.assertRaises(ValueError): read_record(p,[self.sender])
        record['schema']=2;record['message']='x'*4097;p.write_text(json.dumps(record))
        with self.assertRaises(ValueError): read_record(p,[self.sender])

    def test_real_receipt_idempotency_binds_media_and_no_generic_retry(self):
        root=Path(__file__).resolve().parents[2]/'coms-system/lib/freq_coms_receipts.py'
        spec=importlib.util.spec_from_file_location('fixture_receipts',root)
        receipts=importlib.util.module_from_spec(spec);spec.loader.exec_module(receipts)
        coms=self.root/'coms';(coms/self.sender).mkdir(parents=True)
        outbox=self.root/'discord/outbox';outbox.mkdir(parents=True)
        _,meta=self.read()
        env={'FREQ_COMS_TESTING':'1','FREQ_COMS_ROOT':str(coms),'FREQ_DISCORD_ROOT':str(outbox.parent)}
        with patch.dict(os.environ,env),patch('attachments.permitted'),patch('attachments.read_media',return_value=(self.data,meta)):
            one=attachments.queue(self.sender,'title','caption',str(self.media),self.digest,'fixture-key',receipts,outbox)
            two=attachments.queue(self.sender,'title','caption',str(self.media),self.digest,'fixture-key',receipts,outbox)
            self.assertEqual(one['message_id'],two['message_id'])
            self.assertTrue(two['no_resend'])
            self.assertEqual(len(list(outbox.glob('*.json'))),1)
            with self.assertRaises(ValueError): receipts.retry(one['message_id'],3)
            altered=dict(meta,sha256='0'*64)
            with self.assertRaises(ValueError): receipts.begin('sonny','title','fixture-key','caption',attachments=[altered])


class LocalRetryLedgerTests(unittest.TestCase):
    def test_scoped_maintenance_never_retries_generic_uncertainty_or_stale_revision(self):
        from types import SimpleNamespace
        from unittest.mock import MagicMock
        import sys
        file=Path(__file__).resolve().parents[3]/'installer/debian-freq-ai-setup/assets/host-admin/coms_maintenance.py'
        spec=importlib.util.spec_from_file_location('fixture_coms_maintenance',file)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        def require(ok,message):
            if not ok: raise ValueError(message)
        broker=SimpleNamespace(fields=lambda *a:None,agents=lambda:[],require=require)
        value=dict(revision=3,message_id='original',filename='original.json',downstream_state='DELIVERY_UNCERTAIN',discord_boundary='ATTACHMENT_LOCAL_REFUSED',discord_message_id=None,discord_attachment={'status':'LOCAL_REFUSED_NO_POST','post_attempts':0})
        request=dict(area='coms-maintenance',action='retry',message='original',expected_revision=3,approval='fixture-approval')
        fake=SimpleNamespace(authorize=lambda *a:dict(approval='fixture-approval',scope='coms:shared'),audit=MagicMock())
        with patch.dict(sys.modules,{'maintenance':fake}),patch.object(module,'lookup',return_value=value),patch.object(module,'ledger',return_value={'state':'ORIGINAL_LOCAL_RETRY_QUEUED'}) as ledger:
            self.assertEqual(module.dispatch(broker,request,'example',1001,False,{}),{'state':'ORIGINAL_LOCAL_RETRY_QUEUED'})
            ledger.assert_called_once_with('retry-local','original.json');ledger.reset_mock()
            request['expected_revision']=2
            with self.assertRaises(ValueError): module.dispatch(broker,request,'example',1001,False,{})
            request['expected_revision']=3;value['discord_boundary']='BEFORE_REMOTE_POST'
            with self.assertRaises(ValueError): module.dispatch(broker,request,'example',1001,False,{})
            ledger.assert_not_called()

    def test_only_exact_proven_local_refusal_may_requeue_without_deleting_history(self):
        import sqlite3
        file=Path(__file__).resolve().parents[3]/'installer/debian-freq-ai-setup/assets/host-admin/coms_ledger.py'
        spec=importlib.util.spec_from_file_location('fixture_ledger',file)
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as temp:
            module.LEDGER=Path(temp)/'ledger.sqlite'
            db=sqlite3.connect(module.LEDGER)
            db.execute('CREATE TABLE deliveries(name TEXT PRIMARY KEY,digest TEXT,status TEXT)')
            db.execute('CREATE TABLE delivery_receipts(name TEXT PRIMARY KEY,remote_id TEXT,boundary TEXT,updated_at TEXT)')
            db.execute("INSERT INTO deliveries VALUES ('original','digest','attempted')")
            db.execute("INSERT INTO delivery_receipts VALUES ('original',NULL,'BEFORE_REMOTE_POST','time')");db.commit()
            with self.assertRaises(ValueError): module.query('retry-local','original')
            db.execute("UPDATE deliveries SET status='local-refused'")
            db.execute("UPDATE delivery_receipts SET boundary='ATTACHMENT_LOCAL_REFUSED'");db.commit()
            result=module.query('retry-local','original')
            self.assertFalse(result['new_identity'])
            self.assertEqual(db.execute('SELECT digest,status FROM deliveries').fetchone(),('digest','retry-local-ready'))
            self.assertEqual(db.execute('SELECT count(*) FROM attachment_recovery').fetchone()[0],1)
            with self.assertRaises(ValueError): module.query('retry-local','original')
            db.close()


class NativeReadbackTests(unittest.IsolatedAsyncioTestCase):
    async def test_exact_native_readback_and_bad_destination_refusal(self):
        from types import SimpleNamespace
        data=b'\x89PNG\r\n\x1a\nfixture'
        digest=hashlib.sha256(data).hexdigest()
        record=dict(sender='example',schema=2,title='title',message='caption',attachments=[dict(path='/fixture/art.png',filename='art.png',bytes=len(data),sha256=digest,content_type='image/png')])
        message=dict(id='111',channel_id='789',author={'id':'1001'},embeds=[dict(title='[title]',description='caption')],attachments=[dict(id='222',filename='art.png',size=len(data),url='https://cdn.discordapp.com/attachments/fixture?private-signature')])
        class Response:
            status=200
            async def __aenter__(self): return self
            async def __aexit__(self,*a): pass
            async def json(self): return message
            @property
            def content(self): return self
            async def iter_chunked(self,size): yield data
        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self,*a): pass
            def get(self,*a,**kw): return Response()
        client=SimpleNamespace(site={'channel_id':789,'application_id':1001},token='fixture')
        with patch('connector.aiohttp.ClientSession',return_value=Session()),patch('attachments.load_media',return_value=data):
            proof=await Connector.verify_attachment(client,record,'111')
            self.assertTrue(proof['byte_identity'])
            self.assertEqual(proof['attachment_id'],'222')
            self.assertNotIn('private-signature',json.dumps(proof))
            message['attachments'][0]['url']='https://example.invalid/arbitrary'
            with self.assertRaises(ValueError): await Connector.verify_attachment(client,record,'111')

    async def test_one_native_multipart_post_and_caption(self):
        from types import SimpleNamespace
        data=b'\x89PNG\r\n\x1a\nfixture'
        record=dict(sender='example',schema=2,title='title',message='caption',attachments=[dict(filename='art.png',content_type='image/png')])
        calls=[]
        class Response:
            status=200
            async def __aenter__(self): return self
            async def __aexit__(self,*a): pass
            async def json(self): return {'id':'111'}
        class Session:
            async def __aenter__(self): return self
            async def __aexit__(self,*a): pass
            def post(self,*a,**kw): calls.append((a,kw)); return Response()
        client=SimpleNamespace(control_only=False,bound_agent='example',site={'channel_id':789},token='fixture')
        with patch('connector.aiohttp.ClientSession',return_value=Session()),patch('attachments.load_media',return_value=data):
            self.assertEqual(await Connector.post_record(client,record),'111')
        self.assertEqual(len(calls),1)
        fields=calls[0][1]['data']._fields
        self.assertEqual(fields[1][2],data)
        self.assertEqual(json.loads(fields[0][2])['embeds'][0]['description'],'caption')
        self.assertEqual(json.loads(fields[0][2])['attachments'][0]['filename'],'art.png')


class HeldTests(unittest.IsolatedAsyncioTestCase):
    async def test_proven_local_refusal_stops_before_http_and_needs_scoped_original_retry(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);sender=pwd.getpwuid(os.geteuid()).pw_name
            (root/'coms'/sender/'inbox').mkdir(parents=True)
            outbox=root/'outbox';outbox.mkdir()
            p=outbox/f'2026-12-28_123456_1234_123_{sender}.json'
            p.write_text(json.dumps(dict(schema=1,sender=sender,title='t',message='m')));p.chmod(0o660)
            config=dict(user_id=123,guild_id=456,channel_id=789,coms_root=str(root/'coms'),outbox=str(outbox),agent=sender,application_id=1001)
            client=Connector(config,'fixture-only',root)
            client.post_record=AsyncMock(side_effect=attachments.LocalMediaRefusal('fixture-publication-refusal'))
            await client.deliver(p);await client.deliver(p)
            client.post_record.assert_awaited_once()
            self.assertEqual(client.db.execute('SELECT status FROM deliveries').fetchone()[0],'local-refused')
            proof=json.loads(client.db.execute('SELECT safe_json FROM attachment_receipts').fetchone()[0])
            self.assertEqual(proof['post_attempts'],0)
            # A scoped maintenance transition preserves this original row/digest.
            client.db.execute("UPDATE deliveries SET status='retry-local-ready'");client.db.commit()
            client.post_record=AsyncMock(return_value='123456')
            await client.deliver(p);await client.deliver(p)
            client.post_record.assert_awaited_once()
            self.assertEqual(client.db.execute('SELECT status FROM deliveries').fetchone()[0],'posted')
            client.db.close();await client.close()

    async def test_post_is_not_repeated_after_unavailable_readback_or_restart(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);sender=pwd.getpwuid(os.geteuid()).pw_name
            (root/'coms'/sender/'inbox').mkdir(parents=True)
            outbox=root/'outbox';outbox.mkdir()
            record=dict(schema=2,sender=sender,title='title',message='caption',attachments=[dict(path='/fixture/art.png',filename='art.png',bytes=10,sha256='0'*64,content_type='image/png')])
            p=outbox/f'2026-12-28_123456_1234_123_{sender}.json';p.write_text(json.dumps(record));p.chmod(0o660)
            config=dict(user_id=123,guild_id=456,channel_id=789,coms_root=str(root/'coms'),outbox=str(outbox),agent=sender,application_id=1001)
            client=Connector(config,'fixture-only',root)
            client.post_record=AsyncMock(return_value='123456')
            client.verify_attachment=AsyncMock(side_effect=TimeoutError())
            await client.deliver(p)
            await client.deliver(p)
            client.post_record.assert_awaited_once()
            proof=json.loads(client.db.execute('SELECT safe_json FROM attachment_receipts').fetchone()[0])
            self.assertEqual(proof['status'],'POSTED_READBACK_UNAVAILABLE')
            client.db.close();await client.close()
            client=Connector(config,'fixture-only',root)
            client.post_record=AsyncMock()
            await client.deliver(p)
            client.post_record.assert_not_awaited()
            client.db.close();await client.close()

    async def test_ambiguous_post_stays_attempted_and_is_not_replayed(self):
        with tempfile.TemporaryDirectory() as temp:
            root=Path(temp);sender=pwd.getpwuid(os.geteuid()).pw_name
            (root/'coms'/sender/'inbox').mkdir(parents=True)
            outbox=root/'outbox';outbox.mkdir()
            p=outbox/f'2026-12-28_123456_1234_123_{sender}.json'
            p.write_text(json.dumps(dict(schema=1,sender=sender,title='t',message='m')));p.chmod(0o660)
            config=dict(user_id=123,guild_id=456,channel_id=789,coms_root=str(root/'coms'),outbox=str(outbox),agent=sender,application_id=1001)
            client=Connector(config,'fixture-only',root);client.post_record=AsyncMock(side_effect=TimeoutError())
            with self.assertRaises(TimeoutError): await client.deliver(p)
            await client.deliver(p);client.post_record.assert_awaited_once()
            self.assertEqual(client.db.execute('SELECT status FROM deliveries').fetchone()[0],'attempted')
            client.db.close();await client.close()


if __name__=='__main__': unittest.main()
