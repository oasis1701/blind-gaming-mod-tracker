import json
import unittest

from tracker.github import GitHub, LookupFailed, NotFound


def reply(status, body):
    return lambda request, timeout: (status, json.dumps(body).encode())


def no_sleep(seconds):
    pass


class GraphQL(unittest.TestCase):
    def test_returns_data(self):
        gh = GitHub("t", send=reply(200, {"data": {"r0": {"nameWithOwner": "a/b"}}}), sleep=no_sleep)
        self.assertEqual(gh.graphql("query { x }"), {"r0": {"nameWithOwner": "a/b"}})

    def test_not_found_is_not_an_error(self):
        body = {"data": {"r0": None}, "errors": [{"type": "NOT_FOUND", "path": ["r0"]}]}
        self.assertEqual(GitHub("t", send=reply(200, body), sleep=no_sleep).graphql("q"), {"r0": None})

    def test_null_data_is_a_failed_lookup(self):
        with self.assertRaises(LookupFailed):
            GitHub("t", send=reply(200, {"data": None, "errors": [{"message": "timeout"}]}), sleep=no_sleep).graphql("q")

    def test_server_error_is_retried_then_fails(self):
        calls = []

        def send(request, timeout):
            calls.append(1)
            return (502, b"Bad gateway")

        with self.assertRaises(LookupFailed):
            GitHub("t", send=send, sleep=no_sleep).graphql("q")
        self.assertEqual(len(calls), 4)

    def test_other_error_types_fail(self):
        body = {"data": {"r0": None}, "errors": [{"type": "RATE_LIMITED"}]}
        with self.assertRaises(LookupFailed):
            GitHub("t", send=reply(200, body), sleep=no_sleep).graphql("q")


class Rest(unittest.TestCase):
    def test_404_is_not_found(self):
        with self.assertRaises(NotFound):
            GitHub("t", send=reply(404, {"message": "Not Found"}), sleep=no_sleep).rest("repos/a/b")

    def test_commit_count_reads_the_last_page_number(self):
        seen = []
        link = ('<https://api.github.com/repositories/1/commits?sha=main&per_page=1&page=2>; rel="next", '
                '<https://api.github.com/repositories/1/commits?sha=main&per_page=1&page=412>; rel="last"')

        def send(request, timeout):
            seen.append(request.full_url)
            return (200, b'[{"sha": "x"}]', {"Link": link})

        self.assertEqual(GitHub("t", send=send, sleep=no_sleep).commit_count("o/r", "main"), 412)
        self.assertEqual(seen, ["https://api.github.com/repos/o/r/commits?sha=main&per_page=1"])

    def test_commit_count_of_one_page(self):
        self.assertEqual(GitHub("t", send=reply(200, [{"sha": "x"}]), sleep=no_sleep).commit_count("o/r", "main"), 1)

    def test_commit_count_of_an_empty_repository(self):
        self.assertEqual(GitHub("t", send=reply(409, {"message": "Git Repository is empty."}), sleep=no_sleep).commit_count("o/r", "main"), 0)
        self.assertEqual(GitHub("t", send=reply(500, {}), sleep=no_sleep).commit_count("o/r", None), 0)

    def test_commit_count_quotes_the_branch(self):
        seen = []

        def send(request, timeout):
            seen.append(request.full_url)
            return (200, b"[]")

        GitHub("t", send=send, sleep=no_sleep).commit_count("o/r", "feature/a b")
        self.assertEqual(seen, ["https://api.github.com/repos/o/r/commits?sha=feature%2Fa%20b&per_page=1"])

    def test_sends_token_and_agent(self):
        seen = {}

        def send(request, timeout):
            seen.update(request.header_items())
            return (200, b"{}")

        GitHub("secret", send=send, sleep=no_sleep).rest("repos/a/b")
        self.assertEqual(seen["Authorization"], "Bearer secret")
        self.assertEqual(seen["User-agent"], "blind-gaming-mod-tracker")


if __name__ == "__main__":
    unittest.main()
