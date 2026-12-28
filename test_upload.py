"""Offline tests using real Windows protection and a simulated upload endpoint."""
import tempfile, unittest, pathlib
from unittest.mock import patch
from types import SimpleNamespace
import requests
import tube as t
import jobs as j

class UploadTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        base=pathlib.Path(self.temp.name)
        for module,attr,path in [(t,'ROOT',base),(j,'W',base),(j,'OUT',base),(t,'AUTH',base/'auth.bin')]:
            ctx=patch.object(module,attr,path)
            ctx.start()
            self.addCleanup(ctx.stop)
        small=patch.object(t,'CHUNK',4)
        small.start()
        self.addCleanup(small.stop)
        self.path=base/'test.mp4'
        self.path.write_bytes(b'abcdefgh')
        self.ticket=dict(stamp=j.stamp(self.path),meta=t.metadata('Test','Türkçe','private'),account='a')
        self.events=[]
        self.calls=[]
        self.responses=[]
        self.stopped=False
    def post(self,url,**kw):
        self.assertEqual(url,t.API)
        self.assertEqual(kw['json']['status']['privacyStatus'],'private')
        self.assertEqual(kw['params']['notifySubscribers'],'false')
        self.calls.append('post')
        return SimpleNamespace(status_code=200,headers={'Location':t.API+'?upload_id=example'})
    def put(self,url,**kw):
        self.assertFalse(kw['allow_redirects'])
        self.calls.append((kw['headers']['Content-Range'],kw['data']))
        resp=self.responses.pop(0)
        if resp=='disconnect':raise requests.ConnectionError()
        if resp=='pause':
            self.stopped=True
            resp=4
        if resp=='expired':return SimpleNamespace(status_code=404)
        if resp=='success':return SimpleNamespace(status_code=200,json=lambda:{'id':'testMovie42'})
        return SimpleNamespace(status_code=308,headers={'Range':f'bytes=0-{resp-1}'})
    def transfer(self):
        t.transfer(self.ticket,self,lambda *a:self.events.append(a),lambda s:None,lambda:self.stopped)
    def test_resume_at_server_offset(self):
        self.responses=['disconnect',3,7,'success']
        self.transfer()
        self.assertEqual(self.calls,['post',('bytes 0-3/8',b'abcd'),('bytes */8',b''),
            ('bytes 3-6/8',b'defg'),('bytes 7-7/8',b'h')])
        self.transfer()
        self.assertEqual(self.events[-1][0],'Daha önce yüklendi')
        self.assertEqual(self.calls.count('post'),1)
    def test_pause_and_restart(self):
        t.store(t.AUTH,dict(account='a'))
        self.assertIsNone(t.pending_metadata(self.path))
        self.responses=['pause',4,'success']
        self.transfer()
        self.assertEqual(self.events[-1][0],'Duraklatıldı')
        self.assertEqual(t.pending_metadata(self.path),self.ticket['meta'])
        self.stopped=False
        self.transfer()
        self.assertEqual(self.calls[-1],('bytes 4-7/8',b'efgh'))
        self.assertEqual(self.calls.count('post'),1)
        with self.assertRaises(t.UploadError):t.pending_metadata(self.path)
    def test_different_account_cannot_resume(self):
        self.responses=['pause']
        self.transfer()
        t.store(t.AUTH,dict(account='other'))
        with self.assertRaises(t.UploadError):t.pending_metadata(self.path)
        self.stopped=False
        self.ticket['account']='other'
        with self.assertRaises(t.UploadError):self.transfer()
        self.assertEqual(len(self.calls),2)
    def test_expired(self):
        self.responses=['expired']
        with self.assertRaises(t.UploadError):self.transfer()
        self.assertEqual(self.calls.count('post'),1)
    def test_change(self):
        self.path.write_bytes(b'changed')
        with self.assertRaises(t.UploadError):self.transfer()
        self.assertFalse(self.calls)
    def test_no_implicit_or_existing_auto_upload(self):
        c=dict(analysis=[],join=[{'id':'1'},{'id':'2'}],size='4K',zoom=2,engine='CPU')
        t.store(t.AUTH,dict(account='a'))
        with self.assertRaises(t.UploadError):t.arm(c,{'snippet':{},'status':{}})
        with patch.object(t,'launch') as launch:
            t.on_merged(c)
            launch.assert_not_called()
            t.arm(c,self.ticket['meta'])
            t.on_merged(c)
            launch.assert_not_called()
            j.merged(c).write_bytes(b'output')
            t.on_merged(c)
            t.on_merged(c)
            launch.assert_called_once_with(j.merged(c),self.ticket['meta'],automatic=True)
            with self.assertRaises(t.UploadError):t.arm(c,self.ticket['meta'])
    def test_origin_and_metadata(self):
        for s in ['https://www.googleapis.com.example.org/upload/x','http://www.googleapis.com/upload/x']:
            with self.assertRaises(t.UploadError):t.safe_url(s)
        with self.assertRaises(t.UploadError):t.metadata('','')
        with self.assertRaises(t.UploadError):t.metadata('a','ü'*2600)
    def test_protection(self):
        t.store(t.AUTH,dict(secret='sensitive-example'))
        self.assertNotIn(b'sensitive-example',t.AUTH.read_bytes())
        self.assertEqual(t.read(t.AUTH)['secret'],'sensitive-example')

    def client(self):
        import json
        info=dict(project_id='example-project-123',client_id='example.apps.googleusercontent.com',client_secret='sample',
                  auth_uri='https://example.invalid',token_uri='https://example.invalid')
        path=t.ROOT/'test.json'
        path.write_text(json.dumps({'installed':info}))
        t.configure(path)
        path.unlink()
        return info
    def test_bad_config(self):
        with patch.object(j,'BASE',t.ROOT):
            with self.assertRaises(t.UploadError):t.desktop_client()
            self.path.write_text('{"web":{}}')
            with self.assertRaises(t.UploadError):t.configure(self.path)
            self.assertFalse((t.ROOT/'desktop.bin').exists())
    def test_browser_login(self):
        from urllib.parse import urlsplit,parse_qs
        import json
        t.deps()
        from google_auth_oauthlib.flow import InstalledAppFlow
        info=self.client()
        self.assertNotIn(b'example.apps', (t.ROOT/'desktop.bin').read_bytes())
        def login(flow,**kwargs):
            self.assertTrue(kwargs['open_browser'])
            self.assertEqual(kwargs['host'],'127.0.0.1')
            self.assertEqual(kwargs['port'],0)
            flow.redirect_uri='http://127.0.0.1:12345/'
            url,_=flow.authorization_url()
            self.assertEqual(urlsplit(url).hostname,'accounts.google.com')
            self.assertEqual(flow.client_config['token_uri'],'https://oauth2.googleapis.com/token')
            q=parse_qs(urlsplit(url).query)
            self.assertEqual(q['code_challenge_method'],['S256'])
            self.assertEqual(q['scope'],[t.SCOPE])
            self.assertEqual(q['access_type'],['offline'])
            return SimpleNamespace(refresh_token='dummy',granted_scopes=[t.SCOPE],to_json=lambda:json.dumps(info))
        with patch.object(InstalledAppFlow,'run_local_server',login):
            t.connect()
            old=t.read(t.AUTH)
            t.connect()
            self.assertNotEqual(old['account'],t.read(t.AUTH)['account'])
        saved=t.AUTH.read_bytes()
        with patch.object(InstalledAppFlow,'run_local_server',side_effect=TimeoutError):
            with self.assertRaises(TimeoutError):t.connect()
        self.assertEqual(saved,t.AUTH.read_bytes())
        with patch.object(t,'STATUS',t.ROOT/'status'):
            t.disconnect()
        self.assertFalse(t.AUTH.exists())
        self.assertFalse(t.configured())
        with self.assertRaises(t.UploadError):t.desktop_client()
    def test_loopback(self):
        import http.client, threading
        from urllib.parse import urlsplit,parse_qs,urlencode
        self.client()
        t.deps()
        from google_auth_oauthlib.flow import InstalledAppFlow
        threads=[]
        replies=[]
        def callback(port,state):
            from contextlib import closing
            with closing(http.client.HTTPConnection('127.0.0.1',port,timeout=5)) as conn:
                conn.request('GET','/?'+urlencode(dict(code='example',state=state)))
                replies.append(conn.getresponse().read().decode())
        def browser(url,**kw):
            params=parse_qs(urlsplit(url).query)
            redirect=urlsplit(params['redirect_uri'][0])
            self.assertEqual(redirect.hostname,'127.0.0.1')
            thread=threading.Thread(target=callback,args=(redirect.port,params['state'][0]))
            threads.append(thread)
            thread.start()
            return True
        def token(flow,**kw):
            self.assertIn('code=example',kw['authorization_response'])
            flow.oauth2session.token=dict(access_token='mock',refresh_token='mock',
                token_type='Bearer',expires_at=2000000000,scope=[t.SCOPE])
        with patch('webbrowser.get',return_value=SimpleNamespace(open=browser)),patch.object(InstalledAppFlow,'fetch_token',token):
            t.connect()
        threads[0].join(6)
        self.assertIn('Basketbol Reji Odası',replies[0])
        self.assertEqual(t.read(t.AUTH)['credentials']['refresh_token'],'mock')
    def test_legacy_client(self):
        info=self.client()
        (t.ROOT/'desktop.bin').unlink()
        t.store(t.AUTH,dict(credentials=info))
        with patch.object(t,'STATUS',t.ROOT/'status'):
            t.disconnect()
        self.assertFalse(t.configured())
        with self.assertRaises(t.UploadError):t.desktop_client()
    def test_explicit_request(self):
        for visibility in ('private','unlisted','public'):
            for auto in (False,True):
                self.ticket.update(meta=t.metadata('test','',visibility),automatic=auto)
                t.session_file(self.ticket['stamp']).unlink(missing_ok=True)
                self.responses=['success']
                with patch.object(self,'post',return_value=SimpleNamespace(status_code=200,headers={'Location':t.API+'?upload_id=mock'})) as post:
                    self.transfer()
                    self.assertEqual(post.call_args.kwargs['json']['status']['privacyStatus'],visibility)
                    self.assertIn('status',post.call_args.kwargs['params']['part'])
    def test_no_fallback(self):
        with self.assertRaises(t.UploadError):t.metadata('title','')
        for status in ({},{'privacyStatus':None},{'privacyStatus':'none'}):
            self.ticket['meta']['status']=status
            with self.assertRaises(t.UploadError):self.transfer()
        self.assertFalse(self.calls)
    def test_demo_only_private(self):
        with patch.object(t,'launch') as launch:
            for mode in (None,'public','unlisted'):
                with self.assertRaises(t.UploadError):t.private_test(mode)
            launch.assert_not_called()
            t.private_test('private')
            self.assertEqual(launch.call_args.args[0],t.test_clip())
            self.assertEqual(launch.call_args.args[1]['status']['privacyStatus'],'private')
    def test_lost_initial_response(self):
        with patch.object(self,'post',side_effect=requests.Timeout()) as post:
            for _ in range(2):
                with self.assertRaises(t.UploadError):self.transfer()
            post.assert_called_once()
    def test_bounded_retries(self):
        self.responses=['disconnect']*15
        with self.assertRaises(t.UploadError):self.transfer()
        self.assertEqual(self.calls.count('post'),1)
        self.assertEqual(len(self.calls),14)
    def test_cancel(self):
        t.store(t.AUTH,dict(account='a'))
        self.responses=['pause']
        self.transfer()
        with patch.object(t,'STATUS',t.ROOT/'status'):t.cancel_pending(self.path)
        self.assertEqual(self.path.read_bytes(),b'abcdefgh')
        self.assertIsNone(t.pending_metadata(self.path))
