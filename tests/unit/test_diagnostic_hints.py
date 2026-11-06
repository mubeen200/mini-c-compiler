"""Explain likely editing mistakes without changing the accepted language."""

import unittest

from mini_c.compiler_types import Phase, SourceLocation
from mini_c.diagnostic_hints import KEYWORDS, spelling_hint
from mini_c.pipeline import compile_mips


class DiagnosticHintTests(unittest.TestCase):
    def diagnostic(self, source, phase=Phase.SYNTAX):
        result = compile_mips(source)
        self.assertFalse(result.succeeded)
        self.assertEqual(len(result.diagnostics), 1)
        diagnostic = result.diagnostics[0]
        self.assertEqual(diagnostic.phase, phase)
        return diagnostic

    def test_missing_main_opening_parenthesis_mentions_parameters(self):
        diagnostic = self.diagnostic("int main){return 0;}")
        self.assertEqual(diagnostic.code, "SYNTAX_DECLARATION_DELIMITER")
        self.assertIn("'(' for function parameters", diagnostic.message)
        self.assertEqual(diagnostic.span.start, SourceLocation(1, 9))

    def test_missing_function_parentheses_or_semicolon_remains_ambiguous(self):
        diagnostic = self.diagnostic("int main {return 0;}")
        self.assertIn("'(' for function parameters", diagnostic.message)
        self.assertIn("';'", diagnostic.message)

    def test_missing_builtin_call_opening_parenthesis(self):
        diagnostic = self.diagnostic("int main(){\n    print 1);\n}")
        self.assertEqual(str(diagnostic), "[Syntax Error at Line 2, Col 11]: Expected '(' after 'print' to start a function call but found '1'")
        self.assertEqual(diagnostic.code, "SYNTAX_MISSING_CALL_PAREN")

    def test_missing_input_opening_parenthesis_in_initializer(self):
        diagnostic = self.diagnostic("int main(){int n=input);}")
        self.assertIn("'(' after 'input'", diagnostic.message)
        self.assertEqual(diagnostic.code, "SYNTAX_MISSING_CALL_PAREN")

    def test_missing_call_parenthesis_in_return_value(self):
        diagnostic = self.diagnostic("int main(){return input);}")
        self.assertIn("'(' after 'input'", diagnostic.message)

    def test_unknown_function_missing_parenthesis_explains_alternatives(self):
        diagnostic = self.diagnostic("int main(){calculate 3);}")
        self.assertIn("an operator, '(' for a call, or ';'", diagnostic.message)
        self.assertEqual(diagnostic.code, "SYNTAX_INCOMPLETE_EXPRESSION")

    def test_extra_closing_parenthesis_explains_missing_or_extra_delimiter(self):
        diagnostic = self.diagnostic("int main(){return 1+2);}")
        self.assertEqual(diagnostic.code, "SYNTAX_UNMATCHED_DELIMITER")
        self.assertIn("missing '(' or an extra ')'", diagnostic.message)

    def test_extra_closing_bracket_explains_delimiters(self):
        diagnostic = self.diagnostic("int main(){int x=1];}")
        self.assertEqual(diagnostic.code, "SYNTAX_UNMATCHED_DELIMITER")
        self.assertIn("missing '[' or an extra ']'", diagnostic.message)

    def test_return_typo_points_to_word_instead_of_following_literal(self):
        diagnostic = self.diagnostic("int main(){\n    retrun 0;\n}")
        self.assertEqual(str(diagnostic), "[Syntax Error at Line 2, Col 5]: Expected a valid statement but found 'retrun'; did you mean the keyword 'return' instead of 'retrun'?")
        self.assertEqual(diagnostic.code, "SYNTAX_KEYWORD_HINT")

    def test_local_type_typos_suggest_the_correct_keyword(self):
        for word, expected in [("intt", "int"), ("flot", "float"), ("bol", "bool"), ("chra", "char")]:
            with self.subTest(word=word):
                diagnostic = self.diagnostic(f"int main(){{{word} x;}}")
                self.assertIn(f"keyword '{expected}'", diagnostic.message)
                self.assertEqual(diagnostic.span.start, SourceLocation(1, 12))

    def test_global_and_parameter_type_typos_use_type_context(self):
        for source in ["it main(){}", "int f(it x){return x;}int main(){}"]:
            diagnostic = self.diagnostic(source)
            self.assertIn("type name", diagnostic.message)
            self.assertIn("did you mean 'int'?", diagnostic.message)

    def test_control_flow_typos_and_case_errors(self):
        for word, expected in [("iff", "if"), ("If", "if"), ("whlie", "while"), ("fro", "for")]:
            with self.subTest(word=word):
                diagnostic = self.diagnostic(f"int main(){{{word}(1){{}}}}")
                self.assertIn(f"keyword '{expected}'", diagnostic.message)
                self.assertEqual(diagnostic.span.start, SourceLocation(1, 12))
        diagnostic = self.diagnostic("int main(){fro(int i=0;i<3;i++){print(i);}}")
        self.assertIn("keyword 'for'", diagnostic.message)
        self.assertEqual(diagnostic.span.start, SourceLocation(1, 12))

    def test_else_typo_is_reported_at_the_typo(self):
        diagnostic = self.diagnostic("int main(){if(true);esle {print(1);}}")
        self.assertIn("keyword 'else'", diagnostic.message)
        self.assertEqual(diagnostic.span.start, SourceLocation(1, 21))

    def test_builtin_typos_are_semantic_hints_after_valid_parsing(self):
        for word, expected in [("pritn", "print"), ("inpt", "input")]:
            diagnostic = self.diagnostic(f"int main(){{{word}();}}", Phase.SEMANTIC)
            self.assertIn(f"Undeclared identifier '{word}'", diagnostic.message)
            self.assertIn(f"did you mean '{expected}'?", diagnostic.message)

    def test_boolean_and_return_typos_in_valid_expression_syntax(self):
        for word, expected in [("ture", "true"), ("flase", "false"), ("retrun", "return")]:
            diagnostic = self.diagnostic(f"int main(){{{word};}}", Phase.SEMANTIC)
            self.assertIn(f"did you mean '{expected}'?", diagnostic.message)

    def test_builtin_used_as_value_requests_parentheses(self):
        for source in ["int main(){int n=input;}", "int main(){print;}", "int main(){print(input);}"]:
            diagnostic = self.diagnostic(source, Phase.SEMANTIC)
            self.assertIn("must be called with parentheses", diagnostic.message)

    def test_genuine_missing_semicolon_still_reports_semicolon(self):
        diagnostic = self.diagnostic("int main(){\n  return 1\n}")
        self.assertEqual(str(diagnostic), "[Syntax Error at Line 3, Col 1]: Expected ';' but found '}'")

    def test_missing_for_separator_is_not_an_unmatched_parenthesis(self):
        diagnostic = self.diagnostic("int main(){for(int i=0;i<3) {}}")
        self.assertEqual(diagnostic.message, "Expected ';' but found ')'")
        self.assertIsNone(diagnostic.code)

    def test_correctly_recognized_controls_already_report_missing_opening(self):
        for source in ["int main(){if true) {}}", "int main(){while true) {}}", "int main(){for int i=0;i<3;i++){}}"]:
            self.assertIn("Expected '(' but found", self.diagnostic(source).message)

    def test_declared_keyword_lookalikes_remain_valid(self):
        source = "int iff(int x){return x;}int main(){int intt=1;int retrun=2;bool ture=true;print(iff(intt)+retrun);print(ture);}"
        result = compile_mips(source)
        self.assertTrue(result.succeeded, result.diagnostics)

    def test_declared_builtin_lookalike_functions_remain_valid(self):
        source = "int pritn(int x){return x;}int main(){print(pritn(3));}"
        result = compile_mips(source)
        self.assertTrue(result.succeeded, result.diagnostics)

    def test_ambiguous_and_unrelated_spellings_have_no_suggestion(self):
        self.assertIsNone(spelling_hint("bat", {"cat", "bad"}))
        self.assertIsNone(spelling_hint("i", KEYWORDS))
        self.assertIsNone(spelling_hint("missing", KEYWORDS))
        diagnostic = self.diagnostic("int main(){missing();}", Phase.SEMANTIC)
        self.assertEqual(diagnostic.message, "Undeclared identifier 'missing'")

    def test_one_edit_kinds_and_ambiguous_candidates(self):
        for word in ["retun", "returrn", "returx", "retrun", "RETURN"]:
            self.assertEqual(spelling_hint(word, KEYWORDS), "return")
        self.assertIsNone(spelling_hint("return", KEYWORDS))
