import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from scripts import ai_review, ci_commits


HEAD = "a" * 40
BASE = "b" * 40


def metadata(head=HEAD, base=BASE, total=4):
    return {"head": {"sha": head}, "base": {"sha": base}, "changed_files": total}


class ReviewTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "AGENTS.md").write_text("可信的项目指引", encoding="utf-8")
        self.env = {
            "GITHUB_REPOSITORY": "example/project",
            "PR_NUMBER": "12",
            "GITHUB_TOKEN": "github-test-token",
            "AI_REVIEW_API_KEY": "ai-test-key",
            "AI_REVIEW_BASE_URL": "https://provider.example/v1",
            "AI_REVIEW_MODEL": "test-model",
            "GITHUB_WORKSPACE": str(self.root),
            "GITHUB_STEP_SUMMARY": str(self.root / "summary.md"),
        }

    def test_configuration_requires_safe_url_and_positive_pr(self):
        for url in ("http://provider.example/v1", "https://user:secret@provider.example", "https://provider.example/v1?key=secret"):
            with self.subTest(url=url), self.assertRaises(ai_review.ReviewError):
                ai_review.Config.from_env({**self.env, "AI_REVIEW_BASE_URL": url})
        for number in ("0", "-1", "12;echo x", "1\n2"):
            with self.subTest(number=number), self.assertRaises(ai_review.ReviewError):
                ai_review.Config.from_env({**self.env, "PR_NUMBER": number})
        with self.assertRaises(ai_review.ReviewError):
            ai_review.Config.from_env({**self.env, "AI_REVIEW_TOKEN_PARAMETER": "unexpected"})

    def test_end_to_end_sends_only_selected_text_and_writes_summary(self):
        files = [
            {"filename": "backend/app/main.py", "status": "modified", "patch": "@@ -1 +1 @@\n-old\n+new"},
            {"filename": ".env.production", "status": "added", "patch": "+DO_NOT_SEND"},
            {"filename": "renamed.txt", "previous_filename": "config/key.pem", "status": "renamed", "patch": "+DO_NOT_SEND"},
            {"filename": "image.png", "status": "added"},
        ]
        calls = []

        def fake_request(url, token, label, body=None):
            calls.append((url, token, label, body))
            if '/reviews?' in url:
                return []
            if label == "AI API":
                return {"choices": [{"message": {"content": "- [P1] 问题及修复建议"}, "finish_reason": "stop"}]}
            return files if "/files?" in url else metadata()

        with patch.object(ai_review, "request_json", side_effect=fake_request):
            ai_review.run(ai_review.Config.from_env(self.env))

        ai_calls = [call for call in calls if call[2] == "AI API"]
        self.assertEqual(len(ai_calls), 1)
        self.assertEqual(ai_calls[0][0], "https://provider.example/v1/chat/completions")
        self.assertEqual(ai_calls[0][1], "ai-test-key")
        payload = ai_calls[0][3]
        self.assertEqual(payload["model"], "test-model")
        self.assertEqual(payload["max_tokens"], 16384)
        context = json.loads(payload["messages"][1]["content"])
        self.assertEqual(context["repository_instructions"], "可信的项目指引")
        self.assertEqual(context["base_sha"], BASE)
        self.assertEqual([f["filename"] for f in context["files"]], ["backend/app/main.py"])
        self.assertFalse(context["files"][0]["patch_truncated"])
        self.assertNotIn("DO_NOT_SEND", json.dumps(payload))
        summary = (self.root / "summary.md").read_text(encoding="utf-8")
        self.assertIn("提交模型的文件：1 / 4", summary)
        self.assertIn("敏感路径跳过 2", summary)
        self.assertIn("无文本补丁 1", summary)
        self.assertIn("[P1]", summary)
        self.assertNotIn("ai-test-key", summary)
        reviews = [call for call in calls if call[0].endswith('/reviews')]
        self.assertEqual(len(reviews), 1)
        self.assertEqual(reviews[0][3]['event'], 'COMMENT')
        self.assertEqual(reviews[0][3]['commit_id'], HEAD)

    def test_automatic_fork_pr_is_resolved_from_github_metadata(self):
        event = {"workflow_run": {"event": "pull_request", "path": ".github/workflows/ci.yml@refs/pull/12/merge",
            "head_repository": {"full_name": "contributor/fork"}, "head_branch": "feature/test",
            "head_sha": HEAD, "pull_requests": []}}
        event_path = self.root / "event.json"
        event_path.write_text(json.dumps(event), encoding="utf-8")
        pr = {"number": 12, "state": "open", "head": {"sha": HEAD, "ref": "feature/test", "repo": {"full_name": "contributor/fork"}}}
        with patch.object(ai_review, "request_json", return_value=[pr]) as request:
            result = ai_review.resolve_automatic_pr({**self.env, "GITHUB_EVENT_PATH": str(event_path)})
        self.assertEqual(result, (12, HEAD))
        self.assertIn('head=contributor%3Afeature%2Ftest', request.call_args.args[0])

    def test_pull_request_is_reviewed_only_once(self):
        calls = []
        def fake_request(url, token, label, body=None):
            calls.append((url, label))
            if '/reviews?' in url:
                return [{'user': {'login': 'github-actions[bot]'}, 'state': 'COMMENTED', 'commit_id': HEAD,
                         'body': f'old review\n<!-- yuelane-ai-reviewed:{HEAD} -->\n'}]
            return metadata()
        with patch.object(ai_review, 'request_json', side_effect=fake_request):
            ai_review.run(ai_review.Config.from_env(self.env))
        self.assertFalse(any(label == 'AI API' for _, label in calls))
        self.assertFalse(any(url.endswith('/reviews') for url, _ in calls))

    def test_automatic_resolve_skips_reviewed_pull_request(self):
        event = {"workflow_run": {"event": "pull_request", "path": ".github/workflows/ci.yml",
            "head_repository": {"full_name": "example/project"}, "head_branch": "feature",
            "head_sha": HEAD, "pull_requests": [{"number": 12}]}}
        event_path = self.root / "event.json"
        event_path.write_text(json.dumps(event), encoding="utf-8")
        pr = {"number": 12, "state": "open", "head": {"sha": HEAD, "ref": "feature", "repo": {"full_name": "example/project"}}}
        reviews = [{"user": {"login": "github-actions[bot]"}, "state": "COMMENTED", "commit_id": HEAD,
                    "body": f"old review\n<!-- yuelane-ai-reviewed:{HEAD} -->\n"}]

        def fake_request(url, token, label, body=None):
            if '/reviews?' in url:
                return reviews
            if '/pulls?' in url:
                return [pr]
            return metadata()

        with patch.object(ai_review, 'request_json', side_effect=fake_request):
            targets = ai_review.resolve_targets({**self.env, "GITHUB_EVENT_NAME": "workflow_run", "GITHUB_EVENT_PATH": str(event_path)})
        self.assertEqual(targets, [])

    def test_manual_run_reviews_again_when_a_review_exists(self):
        posted = []
        def fake_request(url, token, label, body=None):
            if '/reviews?' in url:
                return [{'user': {'login': 'github-actions[bot]'}, 'state': 'COMMENTED', 'commit_id': HEAD,
                         'body': f'old\n<!-- yuelane-ai-reviewed:{HEAD} -->\n'}]
            if url.endswith('/reviews'):
                posted.append(body)
                return {}
            if '/files?' in url:
                return [{'filename': 'a.py', 'patch': '+x'}]
            if label == 'AI API':
                return {'choices': [{'message': {'content': 'review'}, 'finish_reason': 'stop'}]}
            return metadata(total=1)
        with patch.object(ai_review, 'request_json', side_effect=fake_request):
            ai_review.run(ai_review.Config.from_env({**self.env, 'GITHUB_EVENT_NAME': 'workflow_dispatch'}))
        self.assertEqual(len(posted), 1)
        self.assertIn(f'<!-- yuelane-ai-reviewed:{HEAD} -->', posted[0]['body'])

    def test_duplicate_head_does_not_call_model(self):
        calls = []
        def fake_request(url, token, label, body=None):
            calls.append((url, label))
            if '/reviews?' in url:
                return [{'user': {'login': 'github-actions[bot]'}, 'state': 'COMMENTED', 'commit_id': HEAD,
                         'body': f'<!-- yuelane-ai-reviewed:{HEAD} -->'}]
            return metadata()
        with patch.object(ai_review, 'request_json', side_effect=fake_request):
            ai_review.run(ai_review.Config.from_env(self.env))
        self.assertFalse(any(label == 'AI API' for _, label in calls))

    def test_review_shows_whole_pull_request(self):
        config = ai_review.Config.from_env(self.env)
        files = [{'filename': 'a.py', 'patch': '+x'}]
        with patch.object(ai_review, 'request_json', return_value=files) as request:
            result, total, scope = ai_review.review_files(config, 'https://api.github.com/repos/example/project/pulls/12', (HEAD, BASE, 1))
        self.assertEqual(result, files)
        self.assertEqual(total, 1)
        self.assertIn('完整 PR', scope)
        self.assertIn('/files?', request.call_args.args[0])

    def test_target_branch_push_does_not_resolve_for_ai(self):
        event = {'workflow_run': {'event': 'push', 'path': '.github/workflows/ci.yml@main'}}
        event_path = self.root / 'event.json'
        event_path.write_text(json.dumps(event), encoding='utf-8')
        with self.assertRaisesRegex(ai_review.ReviewError, '仅支持 PR'):
            ai_review.resolve_targets({**self.env, 'GITHUB_EVENT_NAME': 'workflow_run', 'GITHUB_EVENT_PATH': str(event_path)})

    def test_foreign_or_unmarked_review_does_not_count_as_reviewed(self):
        body = f'<!-- yuelane-ai-reviewed:{HEAD} -->'
        reviews = [{'user': {'login': 'person'}, 'state': 'COMMENTED', 'commit_id': HEAD, 'body': body},
                   {'user': {'login': 'github-actions[bot]'}, 'state': 'COMMENTED', 'commit_id': HEAD, 'body': 'partial'}]
        with patch.object(ai_review, 'request_json', return_value=reviews):
            self.assertFalse(ai_review.has_published_review('https://example.com/pr', 'token'))

    def test_target_branch_changes_do_not_interrupt_pr_review(self):
        posted = []
        calls = 0
        def fake_request(url, token, label, body=None):
            nonlocal calls
            if '/reviews?' in url:
                return []
            if url.endswith('/reviews'):
                posted.append(body)
                return {}
            if '/files?' in url:
                return [{'filename': 'a.py', 'patch': '+x'}]
            if label == 'AI API':
                return {'choices': [{'message': {'content': 'review'}, 'finish_reason': 'stop'}]}
            calls += 1
            return metadata(base=BASE if calls == 1 else 'c' * 40, total=1)
        with patch.object(ai_review, 'request_json', side_effect=fake_request):
            ai_review.run(ai_review.Config.from_env(self.env))
        self.assertEqual(len(posted), 1)

    def test_incomplete_review_is_marked_and_not_retried(self):
        posted = []
        def fake_request(url, token, label, body=None):
            if '/reviews?' in url:
                return []
            if url.endswith('/reviews'):
                posted.append(body)
                return {}
            if '/files?' in url:
                return [{'filename': 'a.py', 'patch': '+x'}]
            if label == 'AI API':
                return {'choices': [{'message': {'content': 'partial'}, 'finish_reason': 'length'}]}
            return metadata(total=1)
        with patch.object(ai_review, 'request_json', side_effect=fake_request):
            ai_review.run(ai_review.Config.from_env(self.env))
        self.assertIn(f'<!-- yuelane-ai-reviewed:{HEAD} -->', posted[0]['body'])
        self.assertIn('本次审查不完整', posted[0]['body'])

    def test_ci_checks_each_pushed_commit_and_pr_merge(self):
        self.assertEqual(ci_commits.select_commits('push', {'commits': [{'id': HEAD}, {'id': BASE}, {'id': HEAD}]}, BASE), [HEAD, BASE])
        self.assertEqual(ci_commits.select_commits('pull_request', {}, BASE), [BASE])
        with self.assertRaises(ValueError):
            ci_commits.select_commits('push', {}, BASE)
        with self.assertRaisesRegex(ValueError, '256'):
            ci_commits.select_commits('push', {'commits': [{'id': f'{i:040x}'} for i in range(257)]}, BASE)

    def test_automatic_stale_ci_does_not_resolve_new_head(self):
        event = {"workflow_run": {"event": "pull_request", "path": ".github/workflows/ci.yml",
            "head_repository": {"full_name": "example/project"}, "head_branch": "feature",
            "head_sha": HEAD, "pull_requests": [{"number": 12}]}}
        event_path = self.root / "event.json"
        event_path.write_text(json.dumps(event), encoding="utf-8")
        pr = {"number": 12, "state": "open", "head": {"sha": "c" * 40, "ref": "feature", "repo": {"full_name": "example/project"}}}
        with patch.object(ai_review, "request_json", return_value=[pr]):
            self.assertIsNone(ai_review.resolve_automatic_pr({**self.env, "GITHUB_EVENT_PATH": str(event_path)}))

    def test_ambiguous_automatic_pr_does_not_guess(self):
        event = {"workflow_run": {"event": "pull_request", "path": ".github/workflows/ci.yml",
            "head_repository": {"full_name": "contributor/fork"}, "head_branch": "feature",
            "head_sha": HEAD, "pull_requests": []}}
        event_path = self.root / "event.json"
        event_path.write_text(json.dumps(event), encoding="utf-8")
        head = {"sha": HEAD, "ref": "feature", "repo": {"full_name": "contributor/fork"}}
        prs = [{"number": 12, "state": "open", "head": head}, {"number": 13, "state": "open", "head": head}]
        with patch.object(ai_review, "request_json", return_value=prs):
            with self.assertRaisesRegex(ai_review.ReviewError, "无法唯一确定"):
                ai_review.resolve_automatic_pr({**self.env, "GITHUB_EVENT_PATH": str(event_path)})

    def test_model_markdown_is_rendered_without_unsafe_embeds(self):
        result, truncated = ai_review.safe_review_markdown(
            '## 发现\n- **问题**：`file.py`\n![image](https://example.com/x)\n@user\n<!-- marker -->')
        self.assertFalse(truncated)
        self.assertTrue(result.startswith('## 发现\n- **问题**'))
        self.assertIn(r'\![image]', result)
        self.assertIn('@\u200buser', result)
        self.assertIn('&lt;!-- marker --&gt;', result)

    def test_oversized_review_is_marked_incomplete(self):
        posted = []
        def fake_request(url, token, label, body=None):
            if '/reviews?' in url:
                return []
            if url.endswith('/reviews'):
                posted.append(body)
                return {}
            if '/files?' in url:
                return [{'filename': 'a.py', 'patch': '+x'}]
            if label == 'AI API':
                return {'choices': [{'message': {'content': '问题' * 4000}, 'finish_reason': 'stop'}]}
            return metadata(total=1)
        with patch.object(ai_review, 'request_json', side_effect=fake_request):
            ai_review.run(ai_review.Config.from_env(self.env))
        self.assertIn('审查正文超过展示上限', posted[0]['body'])
        self.assertIn('本次审查不完整', posted[0]['body'])
        self.assertIn(f'<!-- yuelane-ai-reviewed:{HEAD} -->', posted[0]['body'])
        self.assertLess(len(posted[0]['body'].encode('utf-8')), 7000)

    def test_changed_pr_stops_before_calling_ai(self):
        calls = []

        def fake_request(url, token, label, body=None):
            calls.append(label)
            if '/reviews?' in url:
                return []
            if "/files?" in url:
                return [{"filename": "a.py", "patch": "+x"}]
            return metadata(head=HEAD if len(calls) < 4 else "c" * 40)

        with patch.object(ai_review, "request_json", side_effect=fake_request):
            with self.assertRaisesRegex(ai_review.ReviewError, "发生变化"):
                ai_review.run(ai_review.Config.from_env(self.env))
        self.assertNotIn("AI API", calls)

    def test_sensitive_only_pr_does_not_call_ai(self):
        calls = []

        def fake_request(url, token, label, body=None):
            calls.append(label)
            if '/reviews?' in url:
                return []
            if "/files?" in url:
                return [{"filename": ".env.production", "patch": "+SECRET=private"}]
            return metadata(total=1)

        with patch.object(ai_review, "request_json", side_effect=fake_request):
            with self.assertRaisesRegex(ai_review.ReviewError, "未调用 AI API"):
                ai_review.run(ai_review.Config.from_env(self.env))
        self.assertNotIn("AI API", calls)

    def test_deepseek_thinking_exhausts_output_without_final_answer(self):
        def fake_request(url, token, label, body=None):
            if '/reviews?' in url:
                return []
            if label == "AI API":
                self.assertEqual(url, "https://api.deepseek.com/chat/completions")
                self.assertEqual(body["model"], "deepseek-flash")
                self.assertEqual(body["max_tokens"], 4096)
                return {"choices": [{"message": {"content": "", "reasoning_content": "思考内容"}, "finish_reason": "length"}]}
            if "/files?" in url:
                return [{"filename": "a.py", "patch": "+x"}]
            return metadata(total=1)

        env = {**self.env, "AI_REVIEW_BASE_URL": "https://api.deepseek.com", "AI_REVIEW_MODEL": "deepseek-flash", "AI_REVIEW_MAX_OUTPUT_TOKENS": "4096"}
        with patch.object(ai_review, "request_json", side_effect=fake_request):
            with self.assertRaisesRegex(ai_review.ReviewError, "额度已耗尽"):
                ai_review.run(ai_review.Config.from_env(env))

    def test_marks_stale_and_truncated_model_result(self):
        calls = 0
        posted = []

        def fake_request(url, token, label, body=None):
            nonlocal calls
            if '/reviews?' in url:
                return []
            if url.endswith('/reviews'):
                posted.append(body)
            if label == "AI API":
                return {"choices": [{"message": {"content": "部分结果"}, "finish_reason": "length"}]}
            if "/files?" in url:
                return [{"filename": "a.py", "patch": "+x"}]
            calls += 1
            return metadata(head=HEAD if calls < 3 else "c" * 40, total=1)

        with patch.object(ai_review, "request_json", side_effect=fake_request):
            ai_review.run(ai_review.Config.from_env(self.env))
        summary = (self.root / "summary.md").read_text(encoding="utf-8")
        self.assertIn("结果可能过时", summary)
        self.assertIn("输出因长度限制被截断", summary)
        self.assertEqual(posted, [])

    def test_patch_limits_preserve_utf8_and_report_omissions(self):
        files = [{"filename": f"{i}.py", "patch": "字" * 6000} for i in range(55)]
        included, counts = ai_review.collect_patches(files, total=110)
        self.assertLessEqual(sum(len(item["patch"].encode("utf-8")) for item in included), ai_review.MAX_DIFF_BYTES)
        self.assertGreater(counts["truncated"], 0)
        self.assertGreater(counts["limited"], 0)
        self.assertEqual(counts["not_fetched"], 55)
        self.assertTrue(all("�" not in item["patch"] for item in included))
        self.assertTrue(any(item["patch_truncated"] for item in included))

    def test_token_parameter_is_configurable(self):
        config = ai_review.Config.from_env({**self.env, "AI_REVIEW_TOKEN_PARAMETER": "max_completion_tokens", "AI_REVIEW_MAX_OUTPUT_TOKENS": "1000"})
        self.assertEqual(config.token_parameter, "max_completion_tokens")
        self.assertEqual(config.max_output_tokens, 1000)

    def test_output_token_limit_supports_reasoning_models(self):
        for value in ("16384", "65536"):
            with self.subTest(value=value):
                config = ai_review.Config.from_env({**self.env, "AI_REVIEW_MAX_OUTPUT_TOKENS": value})
                self.assertEqual(config.max_output_tokens, int(value))
        for value in ("0", "65537", "100000"):
            with self.subTest(value=value):
                with self.assertRaises(ai_review.ReviewError):
                    ai_review.Config.from_env({**self.env, "AI_REVIEW_MAX_OUTPUT_TOKENS": value})

    def test_no_redirects(self):
        handler = ai_review.NoRedirect()
        self.assertIsNone(handler.redirect_request(None, None, 302, "Found", {}, "https://other.example"))

    def test_http_request_sends_json_and_bearer_auth(self):
        captured = {}

        class FakeResponse:
            def __enter__(self):
                return self

            def __exit__(self, *args):
                pass

            def read(self, size):
                return b'{"choices": []}'

        class FakeOpener:
            def open(self, request, timeout):
                captured["request"] = request
                captured["timeout"] = timeout
                return FakeResponse()

        with patch.object(ai_review, "build_opener", return_value=FakeOpener()) as opener:
            result = ai_review.request_json("https://provider.example/v1/chat/completions", "test-key", "AI API", {"model": "test"})
        request = captured["request"]
        self.assertEqual(result, {"choices": []})
        self.assertEqual(request.get_method(), "POST")
        self.assertEqual(request.get_header("Authorization"), "Bearer test-key")
        self.assertEqual(json.loads(request.data), {"model": "test"})
        self.assertEqual(captured["timeout"], ai_review.AI_TIMEOUT_SECONDS)
        self.assertIsInstance(opener.call_args.args[0], ai_review.NoRedirect)

    def test_transport_errors_do_not_expose_credentials(self):
        class FakeOpener:
            def open(self, request, timeout):
                raise ValueError("Invalid header with sensitive-test-key")

        with patch.object(ai_review, "build_opener", return_value=FakeOpener()):
            with self.assertRaises(ai_review.ReviewError) as error:
                ai_review.request_json("https://provider.example/chat/completions", "sensitive-test-key", "AI API", {})
        self.assertNotIn("sensitive-test-key", str(error.exception))


if __name__ == "__main__":
    unittest.main()
