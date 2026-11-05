"""Scanner contract tests: spelling, values, boundaries, positions, failures."""

import json
import random
import unittest

from mini_c.compiler_types import CompilerError, Phase, SourceLocation, TokenKind
from mini_c.lexer import format_token_table, token_rows, tokenize


class LexerTokenTests(unittest.TestCase):
    def test_every_keyword_and_boolean_value(self):
        tokens = tokenize("int float char bool void true false if else while for return")
        self.assertEqual([token.kind for token in tokens], [
            TokenKind.INT, TokenKind.FLOAT, TokenKind.CHAR, TokenKind.BOOL,
            TokenKind.VOID, TokenKind.TRUE, TokenKind.FALSE, TokenKind.IF,
            TokenKind.ELSE, TokenKind.WHILE, TokenKind.FOR, TokenKind.RETURN, TokenKind.EOF,
        ])
        self.assertIs(tokens[5].literal, True)
        self.assertIs(tokens[6].literal, False)

    def test_identifiers_builtins_and_case_sensitivity(self):
        names = ["_", "_count2", "x123", "if_else", "integer", "True", "Int", "print", "input"]
        tokens = tokenize(" ".join(names))[:-1]
        self.assertEqual([token.lexeme for token in tokens], names)
        self.assertTrue(all(token.kind is TokenKind.IDENTIFIER for token in tokens))

    def test_every_single_character_operator_and_delimiter(self):
        spellings = "+ - * / % = < > ! ( ) { } [ ] ; ,"
        expected = [
            TokenKind.PLUS, TokenKind.MINUS, TokenKind.STAR, TokenKind.SLASH,
            TokenKind.PERCENT, TokenKind.EQUAL, TokenKind.LESS, TokenKind.GREATER,
            TokenKind.BANG, TokenKind.LEFT_PAREN, TokenKind.RIGHT_PAREN,
            TokenKind.LEFT_BRACE, TokenKind.RIGHT_BRACE, TokenKind.LEFT_BRACKET,
            TokenKind.RIGHT_BRACKET, TokenKind.SEMICOLON, TokenKind.COMMA,
        ]
        self.assertEqual([token.kind for token in tokenize(spellings)[:-1]], expected)

    def test_every_multi_character_operator(self):
        tokens = tokenize("++ -- += -= *= /= %= == != <= >= && ||")[:-1]
        self.assertEqual([token.kind for token in tokens], [
            TokenKind.PLUS_PLUS, TokenKind.MINUS_MINUS, TokenKind.PLUS_EQUAL,
            TokenKind.MINUS_EQUAL, TokenKind.STAR_EQUAL, TokenKind.SLASH_EQUAL,
            TokenKind.PERCENT_EQUAL, TokenKind.EQUAL_EQUAL, TokenKind.BANG_EQUAL,
            TokenKind.LESS_EQUAL, TokenKind.GREATER_EQUAL, TokenKind.AND_AND, TokenKind.OR_OR,
        ])

    def test_adjacent_longest_match(self):
        for source, expected in [
            ("i+++j", ["i", "++", "+", "j"]),
            ("i---j", ["i", "--", "-", "j"]),
            ("a+=1", ["a", "+=", "1"]),
            ("x<=y&&y!=0||!x", ["x", "<=", "y", "&&", "y", "!=", "0", "||", "!", "x"]),
            ("a/=2/*comment*/++b", ["a", "/=", "2", "++", "b"]),
        ]:
            with self.subTest(source=source):
                self.assertEqual([token.lexeme for token in tokenize(source)[:-1]], expected)

    def test_decimal_integers_and_deferred_negative_boundary(self):
        tokens = tokenize("0 00042 2147483647 -2147483648")[:-1]
        self.assertEqual([token.literal for token in tokens], [0, 42, 2147483647, None, 2147483648])
        self.assertEqual(tokens[1].lexeme, "00042")
        self.assertEqual(tokens[3].kind, TokenKind.MINUS)

    def test_float_forms_and_binary32_rounding(self):
        source = "1.5 .5 5. 1.5e-2 2.E+2 .25e2 16777217.0"
        tokens = tokenize(source)[:-1]
        self.assertTrue(all(token.kind is TokenKind.FLOAT_LITERAL for token in tokens))
        self.assertEqual([token.literal for token in tokens], [
            1.5, 0.5, 5.0, 0.014999999664723873, 200.0, 25.0, 16777216.0,
        ])

    def test_number_stops_before_real_arithmetic_operators(self):
        tokens = tokenize("1.0e-2+3-4/2")[:-1]
        self.assertEqual([token.lexeme for token in tokens], ["1.0e-2", "+", "3", "-", "4", "/", "2"])

    def test_float_underflow_is_finite_zero(self):
        self.assertEqual(tokenize("1.0e-9999")[0].literal, 0.0)

    def test_all_character_escapes_and_ascii_values(self):
        cases = [("'A'", 65), ("'/'", 47), ("'*'", 42), ("'\"'", 34),
                 (r"'\n'", 10), (r"'\t'", 9), (r"'\r'", 13), (r"'\0'", 0),
                 (r"'\\'", 92), (r"'\''", 39), (r"'\"'", 34)]
        for spelling, value in cases:
            with self.subTest(spelling=spelling):
                token = tokenize(spelling)[0]
                self.assertEqual((token.kind, token.lexeme, token.literal),
                                 (TokenKind.CHAR_LITERAL, spelling, value))

    def test_scans_are_independent_after_success_or_failure(self):
        self.assertEqual(tokenize("x"), tokenize("x"))
        with self.assertRaises(CompilerError):
            tokenize("@")
        self.assertEqual(tokenize("x")[0].span.start, SourceLocation(1, 1))

    def test_representative_for_loop(self):
        tokens = tokenize("for(int i=0;i<10;i++){print(i);}")[:-1]
        self.assertEqual([token.lexeme for token in tokens], [
            "for", "(", "int", "i", "=", "0", ";", "i", "<", "10", ";",
            "i", "++", ")", "{", "print", "(", "i", ")", ";", "}",
        ])


class LexerPositionAndCommentTests(unittest.TestCase):
    def test_empty_input_and_whitespace_have_one_zero_width_eof(self):
        for source, point in [("", (1, 1)), (" \t", (1, 3)), ("\n\n", (3, 1))]:
            with self.subTest(source=source):
                tokens = tokenize(source)
                self.assertEqual(len(tokens), 1)
                eof = tokens[0]
                self.assertEqual((eof.kind, eof.lexeme), (TokenKind.EOF, ""))
                self.assertEqual(eof.span.start, SourceLocation(*point))
                self.assertEqual(eof.span.start, eof.span.end)

    def test_tabs_and_lf_crlf_cr_positions(self):
        for newline in ("\n", "\r\n", "\r"):
            with self.subTest(newline=repr(newline)):
                tokens = tokenize(f"\tint x;{newline}  x+=1;")
                positions = [(t.span.start.line, t.span.start.column) for t in tokens]
                self.assertEqual(positions, [
                    (1, 2), (1, 6), (1, 7), (2, 3), (2, 4), (2, 6), (2, 7), (2, 8),
                ])
                self.assertEqual(tokens[4].span.end, SourceLocation(2, 6))

    def test_comment_spans_and_token_separation(self):
        tokens = tokenize("a/* x\r\ny */b// tail\r\n c")
        self.assertEqual([t.lexeme for t in tokens], ["a", "b", "c", ""])
        self.assertEqual([t.span.start for t in tokens], [
            SourceLocation(1, 1), SourceLocation(2, 5),
            SourceLocation(3, 2), SourceLocation(3, 3),
        ])

    def test_comments_do_not_merge_adjacent_operators(self):
        tokens = tokenize("+/**/+ -//x\n-")
        self.assertEqual([token.lexeme for token in tokens], ["+", "+", "-", "-", ""])
        with self.assertRaises(CompilerError):
            tokenize("&/**/&")

    def test_comments_do_not_nest(self):
        self.assertEqual([t.lexeme for t in tokenize("/* outer /* inner */ x")], ["x", ""])

    def test_single_line_comments_at_eof(self):
        self.assertEqual([t.kind for t in tokenize("//anything @ $ /*")], [TokenKind.EOF])

    def test_directive_lines_are_ignored_without_expansion(self):
        source = " \t#include <x>\r\n#define VALUE 7\nVALUE\n#if 0\nx\n#endif"
        tokens = tokenize(source)
        self.assertEqual([t.lexeme for t in tokens], ["VALUE", "x", ""])
        self.assertEqual(tokens[0].span.start, SourceLocation(3, 1))
        self.assertEqual(tokens[1].span.start, SourceLocation(5, 1))

    def test_directives_do_not_continue_to_next_physical_line(self):
        source = "#define X \\\nvalue"
        self.assertEqual(tokenize(source)[0].lexeme, "value")
        self.assertEqual(tokenize(source)[0].span.start, SourceLocation(2, 1))

    def test_comment_and_directive_markers_inside_literals(self):
        tokens = tokenize("'/' '*' '#'")[:-1]
        self.assertEqual([t.literal for t in tokens], [47, 42, 35])

    def test_seeded_whitespace_comment_insertion_preserves_tokens(self):
        rng = random.Random(512)
        spellings = ["int", "main", "(", ")", "{", "int", "x", "=", "2", ";",
                     "x", "+=", "1", ";", "return", "x", ";", "}"]
        expected = [t.kind for t in tokenize(" ".join(spellings))]
        for _ in range(50):
            source = "".join(spelling + rng.choice([" ", "\t", "\n", "/**/", "//x\r\n"])
                             for spelling in spellings)
            self.assertEqual([t.kind for t in tokenize(source)], expected)


class LexerErrorTests(unittest.TestCase):
    def assert_lexical_error(self, source, message, line=1, column=1):
        with self.assertRaises(CompilerError) as caught:
            tokenize(source)
        diagnostic = caught.exception.diagnostic
        self.assertEqual(diagnostic.phase, Phase.LEXICAL)
        self.assertEqual(diagnostic.span.start, SourceLocation(line, column))
        self.assertIn(message, diagnostic.message)
        self.assertTrue(str(caught.exception).startswith(
            f"[Lexical Error at Line {line}, Col {column}]: "))

    def test_invalid_characters_and_non_ascii_identifiers(self):
        for spelling in ["@", "$", "&", "|", "^", "~", "?", ":", ".", "é", "١", "\x00"]:
            with self.subTest(spelling=spelling):
                self.assert_lexical_error(spelling, "Invalid character")

    def test_malformed_numbers_and_identifiers(self):
        for spelling in ["123abc", "123_abc", "12.34.56", "1..2", "1e3", "1.0e",
                         "1.0e+", "1.0e--2", "1.0f", "0xFF", "2.0abc"]:
            with self.subTest(spelling=spelling):
                self.assert_lexical_error(spelling, "Malformed number")

    def test_numeric_range_and_huge_literals_never_raise_raw_value_errors(self):
        for spelling in ["2147483649", "9" * 10000]:
            with self.subTest(spelling=spelling[:20]):
                self.assert_lexical_error(spelling, "Integer literal outside")
        self.assertEqual(tokenize("0" * 10000 + "42")[0].literal, 42)
        for spelling in ["3.5e38", "1.0e99999", "9" * 10000 + ".0"]:
            with self.subTest(spelling=spelling[:20]):
                self.assert_lexical_error(spelling, "Float literal outside")

    def test_unterminated_comments_point_to_opening_delimiter(self):
        self.assert_lexical_error("\n  /* comment\nunfinished", "Unterminated multi-line", 2, 3)

    def test_character_literal_failures(self):
        for source, message in [
            ("''", "exactly one"), ("'ab'", "exactly one"),
            (r"'\q'", "Invalid character escape"), ("'é'", "ASCII"),
            ("'a", "Unterminated character"), ("'", "Unterminated character"),
            ("'a\n'", "Unterminated character"), ("'\\", "Unterminated character"),
        ]:
            with self.subTest(source=source):
                self.assert_lexical_error(source, message)

    def test_terminated_and_unterminated_strings_have_distinct_errors(self):
        for source in ['"hello"', r'"escaped \" quote"', '"// /* @"']:
            with self.subTest(source=source):
                self.assert_lexical_error(source, "String literals are not supported")
        for source in ['"hello', '"hello\n"', '"hello\\', '"hello\\\n"']:
            with self.subTest(source=source):
                self.assert_lexical_error(source, "Unterminated string")

    def test_midline_hash_is_not_a_directive(self):
        self.assert_lexical_error("x #ignored", "Invalid character", 1, 3)
        self.assert_lexical_error("/**/ #ignored", "Invalid character", 1, 6)

    def test_errors_after_comments_and_crlf_keep_original_positions(self):
        self.assert_lexical_error("// skipped\r\n\t@", "Invalid character", 2, 2)
        self.assert_lexical_error("#ignored\n  123abc", "Malformed number", 2, 3)

    def test_seeded_arbitrary_input_always_finishes_with_tokens_or_diagnostic(self):
        rng = random.Random(932)
        alphabet = "abc0123.='\"/\\*# +-&|\r\n\t@"
        for _ in range(300):
            source = "".join(rng.choices(alphabet, k=rng.randrange(0, 90)))
            try:
                tokens = tokenize(source)
            except CompilerError as error:
                self.assertEqual(error.diagnostic.phase, Phase.LEXICAL)
            else:
                self.assertEqual(tokens[-1].kind, TokenKind.EOF)
                self.assertEqual(sum(t.kind is TokenKind.EOF for t in tokens), 1)
                self.assertTrue(all(t.span.start < t.span.end for t in tokens[:-1]))


class TokenExportTests(unittest.TestCase):
    def test_table_and_json_share_values_and_positions(self):
        tokens = tokenize("int x=42;\n")
        rows = token_rows(tokens)
        self.assertEqual(json.loads(json.dumps(rows, allow_nan=False)), rows)
        self.assertEqual(rows[3], {"token_type": "INT_LITERAL", "lexeme": "42",
                                   "literal_value": 42, "line": 1, "column": 7})
        table = format_token_table(tokens)
        for heading in ["Token Type", "Lexeme", "Literal Value", "Line", "Column"]:
            self.assertIn(heading, table.splitlines()[0])
        self.assertEqual(len(table.splitlines()), len(tokens) + 2)

    def test_empty_table_still_has_headers(self):
        self.assertEqual(len(format_token_table([]).splitlines()), 2)

    def test_control_characters_cannot_break_table_rows(self):
        tokens = tokenize("'\t' '\\n'")
        table = format_token_table(tokens)
        self.assertEqual(len(table.splitlines()), len(tokens) + 2)
        self.assertIn("\\t", table)


if __name__ == "__main__":
    unittest.main()
