"""Test doubles and builders shared by the tests."""

from tracker.github import NotFound


class ScriptedGitHub:
    """graphql returns the scripted replies in order; rest looks the path up."""

    def __init__(self, graphql=(), rest=None):
        self.replies = list(graphql)
        self.rest_replies = dict(rest or {})
        self.queries = []
        self.rest_calls = []

    def graphql(self, query):
        self.queries.append(query)
        return self.replies.pop(0)

    def rest(self, path):
        self.rest_calls.append(path)
        if path not in self.rest_replies:
            raise NotFound(path)
        return self.rest_replies[path]


def _stamp(day):
    return day if "T" in day else day + "T00:00:00Z"


def _ref(name, day):
    return {"name": name, "target": {"committedDate": _stamp(day)}}


def branches(default, recent, named=None, access=(), a11y=(), parent_default="master", parent_date="2026-11-25"):
    """The first reply of own_work: the fork's branches and the parent's default branch."""
    dates = dict(recent)
    fork = {
        "defaultBranchRef": _ref(default, dates.get(default, "2026-11-27")),
        "recent": {"nodes": [_ref(name, day) for name, day in recent]},
        "access": {"nodes": [_ref(name, day) for name, day in access]},
        "a11y": {"nodes": [_ref(name, day) for name, day in a11y]},
    }
    if named is not None:
        fork["named"] = _ref(*named)
    return {"fork": fork, "parent": {"defaultBranchRef": _ref(parent_default, parent_date)}}


def parent_refs(has):
    """The second reply of own_work: which candidate names the parent also has, in candidate order."""
    return {"parent": {"b%d" % i: ({"name": name} if present else None) for i, (name, present) in enumerate(has.items())}}
