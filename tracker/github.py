"""A small client for GitHub's GraphQL and REST APIs, using only the standard library."""

import json
import os
import shutil
import subprocess
import sys
import re
import time
import urllib.error
import urllib.parse
import urllib.request

API = "https://api.github.com/"
AGENT = "blind-gaming-mod-tracker"
TRIES = 4
PAUSES = (3, 10, 30)
TIMEOUT = 30
LAST_PAGE = re.compile(r'<[^>]*[?&]page=(\d+)[^>]*>;\s*rel="last"')


class LookupFailed(Exception):
    """GitHub did not give a usable answer. This never means the repository is gone."""


class NotFound(Exception):
    """GitHub said the thing asked for does not exist."""


class _Retry(Exception):
    pass


def default_send(request, timeout):
    """Returns (status, body, headers)."""
    try:
        with urllib.request.urlopen(request, timeout=timeout) as response:
            return response.status, response.read(), response.headers
    except urllib.error.HTTPError as error:
        return error.code, error.read(), error.headers


class GitHub:
    def __init__(self, token, send=None, sleep=time.sleep):
        self.token = token
        self.send = send or default_send
        self.sleep = sleep

    def _request(self, url, body=None):
        request = urllib.request.Request(url, data=body, method="POST" if body is not None else "GET")
        request.add_header("Authorization", "Bearer " + self.token)
        request.add_header("User-Agent", AGENT)
        request.add_header("Accept", "application/vnd.github+json")
        request.add_header("X-GitHub-Api-Version", "2022-11-28")
        if body is not None:
            request.add_header("Content-Type", "application/json")
        return request

    def _try(self, make_request, read):
        """Run one call up to TRIES times. read(status, body, headers) returns the result or raises _Retry."""
        problem = "no attempt made"
        for attempt in range(TRIES):
            if attempt:
                self.sleep(PAUSES[min(attempt - 1, len(PAUSES) - 1)])
            try:
                answer = self.send(make_request(), TIMEOUT)
            except OSError as error:
                problem = "transport error: %s" % error
                continue
            status, body = answer[0], answer[1]
            headers = answer[2] if len(answer) > 2 and answer[2] is not None else {}
            try:
                return read(status, body, headers)
            except _Retry as retry:
                problem = str(retry)
        raise LookupFailed(problem)

    def graphql(self, query):
        payload = json.dumps({"query": query}).encode("utf-8")

        def read(status, body, headers):
            check_status(status, body)
            reply = parse_json(body)
            data = reply.get("data") if isinstance(reply, dict) else None
            if data is None:
                raise _Retry("reply has no data: %s" % short(body))
            for error in reply.get("errors") or []:
                if error.get("type") != "NOT_FOUND":
                    raise _Retry("GraphQL error: %s" % (error.get("type") or error.get("message")))
            return data

        return self._try(lambda: self._request(API + "graphql", payload), read)

    def rest(self, path):
        def read(status, body, headers):
            if status == 404:
                raise NotFound(path)
            check_status(status, body)
            return parse_json(body)

        return self._try(lambda: self._request(API + path), read)

    def commit_count(self, name_with_owner, branch):
        """The number of commits reachable from a branch, read from the last page number of a one-per-page listing."""
        if not branch:
            return 0
        path = "repos/%s/commits?sha=%s&per_page=1" % (name_with_owner, urllib.parse.quote(branch, safe=""))

        def read(status, body, headers):
            if status == 404:
                raise NotFound(path)
            if status == 409:  # GitHub's answer for an empty repository
                return 0
            check_status(status, body)
            last = LAST_PAGE.search(headers.get("Link") or "")
            if last:
                return int(last.group(1))
            listed = parse_json(body)
            return len(listed) if isinstance(listed, list) else 0

        return self._try(lambda: self._request(API + path), read)


def check_status(status, body):
    if status in (403, 429) or status >= 500:
        raise _Retry("HTTP %d: %s" % (status, short(body)))
    if status >= 400:
        raise LookupFailed("HTTP %d: %s" % (status, short(body)))


def parse_json(body):
    try:
        return json.loads(body.decode("utf-8"))
    except (UnicodeDecodeError, ValueError):
        raise _Retry("reply is not JSON: %s" % short(body))


def short(body):
    return body[:200].decode("utf-8", "replace")


def get_token():
    for name in ("TRACKER_TOKEN", "GITHUB_TOKEN"):
        value = os.environ.get(name, "").strip()
        if value:
            return value
    if shutil.which("gh"):
        result = subprocess.run(["gh", "auth", "token"], capture_output=True, text=True)
        if result.returncode == 0 and result.stdout.strip():
            return result.stdout.strip()
    sys.exit("No GitHub token found. Set TRACKER_TOKEN or GITHUB_TOKEN, or sign in with gh auth login.")
