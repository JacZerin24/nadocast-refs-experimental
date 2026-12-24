"""Private GitHub Contents API state backend. No automatic live invocation.

Use a dedicated private state branch, a narrowly scoped credential and a
separately reviewed protection policy. No retry on ambiguous create results.
"""
import base64
import json
import re
from urllib.parse import quote,urlencode
from urllib.request import Request,build_opener,HTTPRedirectHandler
from urllib.error import HTTPError

MAX_BYTES=800_000
MAX_RESPONSE=2_000_000
PUBLIC_CODE_REPO="jaczerin24/nadocast-refs-experimental"


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self,*args,**kwargs):
        return None


class GitHubState:
    def __init__(self,token,branch,opener=None,*,repository):
        if not isinstance(repository,str) or not re.fullmatch(r"[A-Za-z0-9_.-]+/[A-Za-z0-9_.-]+",repository) or any(s in (".","..") for s in repository.split("/")) or repository.lower()==PUBLIC_CODE_REPO:
            raise ValueError("separate private state repository required")
        self.repository=repository
        if not isinstance(token,str) or not token or any(c.isspace() for c in token):
            raise ValueError("credential required")
        if not isinstance(branch,str) or not re.fullmatch(r"refs-state/[a-z0-9][a-z0-9-]{0,60}",branch):
            raise ValueError("dedicated state branch required")
        self._token=token
        self.branch=branch
        self._opener=build_opener(NoRedirect()) if opener is None else opener

    def _url(self,path):
        if not re.fullmatch(r"refs-state/\d{4}-\d{2}-\d{2}/(?:24|72)h/(?:claim|snapshot|digest)\.json",path):
            raise ValueError("invalid state path")
        return "https://api.github.com/repos/"+self.repository+"/contents/"+quote(path,safe="/")

    def _request(self,path,method,body=None):
        url=self._url(path)
        if method=="GET":
            url+="?"+urlencode({"ref":self.branch})
        status,meta=self._send("https://api.github.com/repos/"+self.repository,"GET")
        if (status!=200 or not isinstance(meta,dict) or meta.get("private") is not True or meta.get("visibility")!="private" or str(meta.get("full_name","")).lower()!=self.repository.lower()):
            raise RuntimeError("private state repository not verified")
        return self._send(url,method,body)

    def _send(self,url,method,body=None):
        req=Request(url,data=body,method=method,headers={
            "Authorization":"Bearer "+self._token,"Accept":"application/vnd.github+json",
            "X-GitHub-Api-Version":"2022-11-28","Content-Type":"application/json",
            "User-Agent":"nadocast-refs-state-preflight"})
        try:
            with self._opener.open(req,timeout=12) as response:
                raw=response.read(MAX_RESPONSE+1)
                if len(raw)>MAX_RESPONSE:
                    raise ValueError("oversize state response")
                return response.status,json.loads(raw)
        except HTTPError as exc:
            # Do not expose request/credential or response content in logs.
            raise RuntimeError("GitHub state HTTP "+str(exc.code)) from None

    def create(self,path,payload):
        if not isinstance(payload,bytes) or not 0<len(payload)<=MAX_BYTES:
            raise ValueError("invalid state payload")
        # No SHA means no permitted overwrite. Never retry or claim ownership
        # from a subsequent GET if this request fails or has an ambiguous reply.
        body=json.dumps({"message":"Create REFS research state record",
                         "branch":self.branch,"content":base64.b64encode(payload).decode("ascii")}).encode()
        status,result=self._request(path,"PUT",body)
        if status!=201 or not isinstance(result,dict) or not isinstance(result.get("commit"),dict):
            raise RuntimeError("unconfirmed state creation")
        sha=result["commit"].get("sha")
        if not isinstance(sha,str) or not re.fullmatch(r"[0-9a-f]{40}",sha):
            raise RuntimeError("unconfirmed state commit")
        return True

    def read(self,path):
        status,result=self._request(path,"GET")
        if status!=200 or not isinstance(result,dict) or result.get("type")!="file" or result.get("path")!=path or result.get("encoding")!="base64":
            raise ValueError("unconfirmed state file")
        size=result.get("size")
        if type(size) is not int or not 0<size<=MAX_BYTES or not isinstance(result.get("content"),str):
            raise ValueError("invalid remote state size")
        raw=base64.b64decode("".join(result["content"].split()),validate=True)
        if len(raw)!=size:
            raise ValueError("remote state length mismatch")
        return raw
