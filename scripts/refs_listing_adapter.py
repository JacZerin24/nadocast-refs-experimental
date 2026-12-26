"""Bounded REFS daily listing decoder. Network transport is deliberately not wired."""
from datetime import date
import re
from urllib.parse import urlencode
from xml.etree import ElementTree as ET

NS = "{http://s3.amazonaws.com/doc/2006-03-01/}"
PAGE_BYTES_LIMIT = 2_000_000
MAX_PAGES = 100
PAGE_SIZE = 1000


def read_page(body, prefix, token):
    if len(body) > PAGE_BYTES_LIMIT:
        raise ValueError("page_too_large")
    # S3 ListObjectsV2 has no DTD or entity definitions.
    if b"<!DOCTYPE" in body or b"<!ENTITY" in body:
        raise ValueError("unexpected_xml_declaration")
    root = ET.fromstring(body.decode("utf-8"))

    def required(tag):
        nodes = root.findall(NS + tag)
        if len(nodes) != 1:
            raise ValueError("invalid_page_schema")
        return nodes[0].text or ""

    if (root.tag != NS + "ListBucketResult" or required("Prefix") != prefix
            or required("Name") != "noaa-rrfs-ops-pds"
            or root.find(NS + "EncodingType") is not None
            or root.find(NS + "CommonPrefixes") is not None):
        raise ValueError("wrong_listing_scope")
    echoed = root.findtext(NS + "ContinuationToken")
    if echoed != token:
        raise ValueError("token_echo_mismatch")
    truncated = required("IsTruncated")
    if truncated not in ("true", "false"):
        raise ValueError("invalid_truncation")
    nxt = root.findtext(NS + "NextContinuationToken")
    if (truncated == "true" and (not nxt or len(nxt) > 8192)) or (truncated == "false" and nxt is not None):
        raise ValueError("invalid_next_token")
    objects = root.findall(NS + "Contents")
    if (len(objects) > PAGE_SIZE or int(required("KeyCount")) != len(objects)):
        raise ValueError("invalid_key_count")
    keys = set()
    retained = []
    target = re.compile(re.escape(prefix)
                        + r"(00|06|12|18)/ensprod/refs\.t\1z\.(mean|prob)\.f(0[1-9]|[12][0-9]|3[0-6])\.conus\.grib2")
    for obj in objects:
        key = obj.findtext(NS + "Key")
        size = obj.findtext(NS + "Size")
        if (not key or not key.startswith(prefix) or key in keys
                or not size or re.fullmatch(r"[0-9]{1,20}", size) is None):
            raise ValueError("invalid_object_metadata")
        keys.add(key)
        if target.fullmatch(key):
            last_modified, etag = obj.findtext(NS + "LastModified"), obj.findtext(NS + "ETag")
            if any(value is not None and len(value) > 1024 for value in (last_modified, etag)):
                raise ValueError("invalid_object_metadata")
            retained.append({"key": key, "size": int(size),
                             "last_modified": last_modified, "etag": etag})
    return {"prefix": prefix, "token": token, "next_token": nxt,
            "truncated": truncated == "true", "objects": retained}, keys


def collect_day(day, fetch_page, max_pages=MAX_PAGES):
    """fetch_page(query_string) returns bounded UTF-8 response bytes or raises OSError.

    A failure keeps prior decoded pages for diagnosis. Only a complete result
    exports pages through listing_pages for availability classification.
    """
    stamp = date.fromisoformat(day)
    if not 1 <= max_pages <= MAX_PAGES:
        raise ValueError("invalid_page_cap")
    prefix = f"refs.{stamp:%Y%m%d}/"
    token = None
    seen_tokens = set()
    last_key = None
    pages = []
    error = None
    for _ in range(max_pages):
        params = {"list-type": "2", "prefix": prefix, "max-keys": PAGE_SIZE}
        if token is not None:
            params["continuation-token"] = token
        try:
            body = fetch_page(urlencode(params))
        except OSError:
            error = "transport_error"
            break
        try:
            page, keys = read_page(body, prefix, token)
            if keys:
                first, last = min(keys), max(keys)
                if last_key is not None and first <= last_key:
                    raise ValueError("overlapping_or_unordered_pages")
                last_key = last
        except (ET.ParseError, UnicodeDecodeError):
            error = "invalid_xml"
            break
        except ValueError as exc:
            error = str(exc)
            break
        # Only preserve the valid prefix of the chain. The offending page
        # must not become replayable evidence, even as a partial page.
        if page["truncated"] and page["next_token"] in seen_tokens:
            error = "repeated_token"
            break
        pages.append(page)
        if not page["truncated"]:
            return {"complete": True, "error": None, "listing_pages": pages,
                    "partial_pages": []}
        token = page["next_token"]
        seen_tokens.add(token)
    return {"complete": False, "error": error or "page_cap",
            "listing_pages": [], "partial_pages": pages}
