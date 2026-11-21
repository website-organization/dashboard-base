from unittest import TestCase

from app.generation_css import check_generation_css, css_syntax_issue
from app.website_validation import SiteValidationError


class GenerationCssCases(TestCase):
    def test_closed_responsive_rules_strings_comments_and_escaped_selectors_are_not_mistaken_for_cut_off_css(self):
        for content in [
            '@media (width < 600px) { a[title="}"] { width: calc((100% - 20px) / 2); } }',
            r'a::before { content: "A \" } B"; }',
            "a { /* unmatched characters } ' ] */ --own: [1 2]; color: red; }",
            ".own\\{name { background: url(assets/own\\(1\\).png); }",
            '@import url("styles.css"); a { color: red; }',
            "@media (width < 600px) { a { --own: { x y }; &:hover { color: blue; } } }",
        ]:
            with self.subTest(content=content):
                self.assertIsNone(css_syntax_issue(content))

    def test_cut_off_blocks_comments_strings_and_mismatched_delimiters_report_actual_source_location(self):
        for content in [
            "a { color: red;",
            "a { /* incomplete",
            "/*/",
            'a { content: "incomplete',
            "a { width: calc(100% ]; }",
            "a { color:red; }}",
            "a { color: red; } ra異",
            "@media (width < 600px) { a { color: red; } ra異 }",
        ]:
            with self.subTest(content=content):
                issue = css_syntax_issue("\n" + content)
                self.assertIsNotNone(issue)
                self.assertEqual(issue["line"], 2)
                self.assertGreater(issue["column"], 0)

    def test_only_returned_css_is_checked_and_feedback_keeps_its_exact_file_and_line(self):
        check_generation_css({"files": [{"path": "index.html", "content": "{"}, {"path": "own.css", "content": "a { color:red; }"}]})
        with self.assertRaises(SiteValidationError) as failure:
            check_generation_css({"files": [{"path": "assets/home.css", "content": "\na { color:red;"}]})
        feedback = failure.exception.feedback
        self.assertEqual(feedback["step"], "generation-css")
        self.assertEqual((feedback["issues"][0]["path"], feedback["issues"][0]["line"]), ("assets/home.css", 2))
