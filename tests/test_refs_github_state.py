import base64
import json
import unittest
from urllib.error import HTTPError
from scripts.refs_github_state import GitHubState

PATH="refs-state/2026-12-17/24h/claim.json"
BRANCH="refs-state/synthetic-test"


class Response:
    def __init__(self,status,body):
        self.status=status
        self.body=json.dumps(body).encode()
    def __enter__(self): return self
    def __exit__(self,*args): pass
    def read(self,n): return self.body[:n]


class Opener:
    def __init__(self,*responses):
        self.responses=list(responses)
        self.calls=[]
    def open(self,request,timeout):
        self.calls.append((request,timeout))
        response=self.responses.pop(0)
        if isinstance(response,Exception):
            raise response
        return response


class GitHubStateTests(unittest.TestCase):
    def test_create_and_read(self):
        op=Opener(Response(201,{"commit":{"sha":"a"*40}}),
                  Response(200,{"type":"file","path":PATH,"encoding":"base64","size":3,"content":"YWJj"}))
        client=GitHubState("fake-token",BRANCH,op)
        self.assertTrue(client.create(PATH,b"abc"))
        self.assertEqual(client.read(PATH),b"abc")
        req,timeout=op.calls[0]
        self.assertEqual(timeout,12)
        self.assertEqual(req.get_method(),"PUT")
        body=json.loads(req.data)
        self.assertNotIn("sha",body)
        self.assertEqual(body["branch"],BRANCH)
        self.assertEqual(base64.b64decode(body["content"]),b"abc")
        self.assertIn("ref=refs-state%2Fsynthetic-test",op.calls[1][0].full_url)

    def test_ambiguous_create_no_retry(self):
        for response in (TimeoutError("lost response"),Response(200,{}),
                         Response(201,{"commit":{"sha":"bad"}}),
                         HTTPError("https://api.github.com",422,"duplicate",None,None)):
            op=Opener(response)
            client=GitHubState("fake-token",BRANCH,op)
            with self.assertRaises((TimeoutError,RuntimeError)):
                client.create(PATH,b"abc")
            self.assertEqual(len(op.calls),1)

    def test_read_fail_closed(self):
        valid={"type":"file","path":PATH,"encoding":"base64","size":3,"content":"YWJj"}
        for changes in ({"path":"wrong"},{"encoding":"none"},{"size":4},{"content":"bad!"},{"size":True}):
            op=Opener(Response(200,dict(valid,**changes)))
            with self.assertRaises(ValueError):
                GitHubState("fake-token",BRANCH,op).read(PATH)

    def test_scope(self):
        with self.assertRaises(ValueError):
            GitHubState("fake-token","main")
        op=Opener()
        c=GitHubState("fake-token",BRANCH,op)
        for path in ("../README.md","refs-state/2026-12-17/24h/extra.json"):
            with self.assertRaises(ValueError):
                c.create(path,b"abc")
        self.assertEqual(op.calls,[])
