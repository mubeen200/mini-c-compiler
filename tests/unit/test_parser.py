"""Grammar/precedence regressions independent of semantic validity."""

from itertools import product
import json
import random
import unittest

from mini_c.ast_nodes import (
    Assignment, Binary, Block, Call, ExpressionStatement, For,
    FunctionDeclaration, Identifier, If, Index, Literal, Return, Unary,
    VariableDeclaration, While, child_nodes, format_tree,
)
from mini_c.compiler_types import CompilerError, DataType, Phase, SourceLocation
from mini_c.lexer import tokenize
from mini_c.parser import parse, parse_tokens


def expression(source):
    return parse(f"int main(){{{source};}}").declarations[0].body.statements[0].expression


def shape(node):
    """Compact assertions distinguish tree structure from textual snapshots."""
    if isinstance(node, Identifier):
        return node.name
    if isinstance(node, Literal):
        return node.value
    if isinstance(node, Binary):
        return (node.operator, shape(node.left), shape(node.right))
    if isinstance(node, Assignment):
        return (node.operator, shape(node.target), shape(node.value))
    if isinstance(node, Unary):
        return ("post" if node.postfix else "pre", node.operator, shape(node.operand))
    if isinstance(node, Call):
        return ("call", shape(node.callee), tuple(shape(arg) for arg in node.arguments))
    if isinstance(node, Index):
        return ("index", shape(node.array), shape(node.index))
    raise AssertionError(f"Unexpected expression node {type(node)}")


class ExpressionTests(unittest.TestCase):
    def test_arithmetic_precedence_and_left_associativity(self):
        for source, expected in [
            ("a+b*c", ("+", "a", ("*", "b", "c"))),
            ("(a+b)*c", ("*", ("+", "a", "b"), "c")),
            ("a-b-c", ("-", ("-", "a", "b"), "c")),
            ("a/b*c%d", ("%", ("*", ("/", "a", "b"), "c"), "d")),
        ]:
            with self.subTest(source=source):
                self.assertEqual(shape(expression(source)), expected)

    def test_all_precedence_levels(self):
        self.assertEqual(shape(expression("a||b&&c==d<e+f*g")),
                         ("||", "a", ("&&", "b", ("==", "c", ("<", "d", ("+", "e", ("*", "f", "g")))))))

    def test_relational_and_equality_operators_are_left_associative(self):
        for operator in ["<", "<=", ">", ">=", "==", "!=", "&&", "||", "+", "-", "*", "/", "%"]:
            with self.subTest(operator=operator):
                self.assertEqual(shape(expression(f"a {operator} b {operator} c")),
                                 (operator, (operator, "a", "b"), "c"))

    def test_assignment_and_all_compound_operators_are_right_associative(self):
        for operator in ["=", "+=", "-=", "*=", "/=", "%="]:
            with self.subTest(operator=operator):
                self.assertEqual(shape(expression(f"a {operator} b {operator} c")),
                                 (operator, "a", (operator, "b", "c")))
        self.assertEqual(shape(expression("a=b+=c*2")), ("=", "a", ("+=", "b", ("*", "c", 2))))

    def test_assignment_binds_below_logical_or(self):
        self.assertEqual(shape(expression("a=b||c&&d")), ("=", "a", ("||", "b", ("&&", "c", "d"))))

    def test_prefix_and_postfix_increment_decrement(self):
        for operator in ["++", "--"]:
            with self.subTest(operator=operator):
                self.assertEqual(shape(expression(operator + "i")), ("pre", operator, "i"))
                self.assertEqual(shape(expression("i" + operator)), ("post", operator, "i"))
        self.assertEqual(shape(expression("-i++")), ("pre", "-", ("post", "++", "i")))
        self.assertEqual(shape(expression("++a[i]")), ("pre", "++", ("index", "a", "i")))

    def test_unary_operators_group_right(self):
        self.assertEqual(shape(expression("!-+x")), ("pre", "!", ("pre", "-", ("pre", "+", "x"))))

    def test_calls_indexing_and_arguments(self):
        self.assertEqual(shape(expression("f(a=2,g(),x[i++])")), (
            "call", "f", (("=", "a", 2), ("call", "g", ()),
                          ("index", "x", ("post", "++", "i"))),
        ))
        self.assertEqual(shape(expression("a[i++] += f()")),
                         ("+=", ("index", "a", ("post", "++", "i")), ("call", "f", ())))

    def test_repeated_postfix_syntax_defers_invalid_types_to_semantics(self):
        self.assertEqual(shape(expression("f()(2)[i]++")),
                         ("post", "++", ("index", ("call", ("call", "f", ()), (2,)), "i")))

    def test_parentheses_and_negative_minimum_keep_unary_structure(self):
        self.assertEqual(shape(expression("((a))")), "a")
        self.assertEqual(shape(expression("-2147483648")), ("pre", "-", 2147483648))

    def test_all_literal_types(self):
        for spelling, kind, value in [("42", DataType.INT, 42), (".5", DataType.FLOAT, .5),
                                      ("'A'", DataType.CHAR, 65), ("true", DataType.BOOL, True),
                                      ("false", DataType.BOOL, False)]:
            with self.subTest(spelling=spelling):
                literal = expression(spelling)
                self.assertEqual((literal.data_type, literal.value), (kind, value))
                self.assertIsNone(literal.inferred_type)

    def test_non_lvalues_remain_semantic_errors(self):
        for source in ["5++", "a+b=2", "++(i++)", "f()=1"]:
            with self.subTest(source=source):
                self.assertIsNotNone(expression(source))


class DeclarationAndStatementTests(unittest.TestCase):
    def test_empty_unit_is_a_program_with_no_declarations(self):
        program = parse("// no main yet\n")
        self.assertEqual(program.declarations, [])
        self.assertEqual(program.span.start, SourceLocation(1, 1))
        self.assertEqual(program.span.end, SourceLocation(2, 1))

    def test_global_declarations_and_initializers(self):
        program = parse("int n=2; float f=.5; char c='A'; bool b=true; int a[10];")
        declarations = program.declarations
        self.assertEqual([d.name for d in declarations], ["n", "f", "c", "b", "a"])
        self.assertEqual([d.initializer.value for d in declarations[:-1]], [2, .5, 65, True])
        self.assertEqual(declarations[-1].array_size, 10)
        self.assertIsNone(declarations[-1].initializer)

    def test_function_signatures_parameters_and_return(self):
        program = parse("float f(int x, float y, char z, bool b){return x+y;} void g(){return;}")
        function, void_function = program.declarations
        self.assertIsInstance(function, FunctionDeclaration)
        self.assertEqual(function.return_type, DataType.FLOAT)
        self.assertEqual([p.data_type for p in function.parameters],
                         [DataType.INT, DataType.FLOAT, DataType.CHAR, DataType.BOOL])
        self.assertEqual([p.name for p in function.parameters], ["x", "y", "z", "b"])
        self.assertIsInstance(function.body.statements[0], Return)
        self.assertEqual(void_function.parameters, [])
        self.assertIsNone(void_function.body.statements[0].value)

    def test_forward_calls_and_recursion_parse_without_name_resolution(self):
        source = "int main(){return fact(5);} int fact(int n){if(n<=1)return 1;return n*fact(n-1);}"
        program = parse(source)
        self.assertEqual([d.name for d in program.declarations], ["main", "fact"])
        self.assertIsInstance(program.declarations[1].body.statements[-1].value, Binary)

    def test_all_return_types_parse(self):
        for name in ["int", "float", "char", "bool", "void"]:
            with self.subTest(name=name):
                self.assertEqual(parse(f"{name} f(){{}}").declarations[0].return_type.value, name)

    def test_nested_blocks_declarations_empty_and_expression_statements(self):
        block = parse("int main(){int x; {int x=1; x++;} ;}").declarations[0].body
        self.assertIsInstance(block.statements[0], VariableDeclaration)
        self.assertIsInstance(block.statements[1], Block)
        self.assertIsInstance(block.statements[1].statements[1], ExpressionStatement)
        self.assertIsNone(block.statements[2].expression)
        self.assertIsNone(block.scope_id)

    def test_if_else_if_chain_and_nearest_else(self):
        branch = parse("int main(){if(a) if(b) x=1; else x=2;}").declarations[0].body.statements[0]
        self.assertIsNone(branch.else_branch)
        self.assertIsInstance(branch.then_branch.else_branch, ExpressionStatement)
        chain = parse("int main(){if(a);else if(b);else;}").declarations[0].body.statements[0]
        self.assertIsInstance(chain.else_branch, If)
        self.assertIsNotNone(chain.else_branch.else_branch)

    def test_nearest_else_through_while_and_for(self):
        for loop in ["while(c)", "for(;;)"]:
            with self.subTest(loop=loop):
                outer = parse(f"int main(){{if(a) {loop} if(b);else;}}").declarations[0].body.statements[0]
                self.assertIsNone(outer.else_branch)
                self.assertIsNotNone(outer.then_branch.body.else_branch)

    def test_braces_allow_else_to_bind_outer_if(self):
        outer = parse("int main(){if(a){if(b);}else;}").declarations[0].body.statements[0]
        self.assertIsNotNone(outer.else_branch)
        self.assertIsNone(outer.then_branch.statements[0].else_branch)

    def test_for_initializer_and_optional_clause_combinations(self):
        for initializer, condition, update in product(["", "i=0", "int i=0"], ["", "i<5"], ["", "i++", "i+=1"]):
            with self.subTest(initializer=initializer, condition=condition, update=update):
                node = parse(f"int main(){{for({initializer};{condition};{update});}}").declarations[0].body.statements[0]
                self.assertIsInstance(node, For)
                self.assertEqual(node.initializer is None, initializer == "")
                self.assertEqual(node.condition is None, condition == "")
                self.assertEqual(node.update is None, update == "")
                if initializer.startswith("int"):
                    self.assertIsInstance(node.initializer, VariableDeclaration)

    def test_while_and_nested_loop_bodies(self):
        outer = parse("int main(){while(a){for(;;) while(b) x--;}}").declarations[0].body.statements[0]
        self.assertIsInstance(outer, While)
        self.assertIsInstance(outer.body.statements[0].body, While)

    def test_semantic_constraints_are_not_enforced_during_parsing(self):
        for source in ["void x;", "int a[0];", "int a[1025];", "int f(void x){}",
                       "int x; int x;", "float main(int x){}", "int f(){return;}"]:
            with self.subTest(source=source):
                self.assertIsNotNone(parse(source))


class ParserLocationAndExportTests(unittest.TestCase):
    def test_exact_spans_include_delimiters_and_statement_semicolon(self):
        program = parse("int main(){\r\n  return (1+2);\r\n}\r\n")
        function = program.declarations[0]
        returned = function.body.statements[0]
        self.assertEqual(function.span.start, SourceLocation(1, 1))
        self.assertEqual(function.span.end, SourceLocation(3, 2))
        self.assertEqual(returned.span.start, SourceLocation(2, 3))
        self.assertEqual(returned.span.end, SourceLocation(2, 16))
        self.assertEqual(returned.value.span.start, SourceLocation(2, 10))
        self.assertEqual(returned.value.span.end, SourceLocation(2, 15))
        self.assertEqual(program.span.end, SourceLocation(4, 1))

    def test_child_spans_are_contained_by_parent(self):
        program = parse("int a[3]; int f(int n){for(int i=0;i<n;i++){a[i]+=f(i);}return (a[0]);}")
        pending = [program]
        while pending:
            node = pending.pop()
            for child in child_nodes(node):
                self.assertLessEqual(node.span.start, child.span.start)
                self.assertLessEqual(child.span.end, node.span.end)
                pending.append(child)

    def test_json_and_tree_export_preserve_all_nodes_and_increment_position(self):
        program = parse("int main(){int i=1;print(++i+i++);return i;}")
        data = json.loads(json.dumps(program.to_dict(), allow_nan=False))
        call = data["declarations"][0]["body"]["statements"][1]["expression"]
        self.assertFalse(call["arguments"][0]["left"]["postfix"])
        self.assertTrue(call["arguments"][0]["right"]["postfix"])
        tree = format_tree(program)
        self.assertIn("Unary operator='++' postfix=False", tree)
        self.assertIn("Unary operator='++' postfix=True", tree)
        self.assertIn("Call", tree)

    def test_token_stream_is_not_mutated(self):
        tokens = tokenize("int main(){return 0;}")
        before = list(tokens)
        self.assertEqual(parse_tokens(tokens).to_dict(), parse_tokens(tokens).to_dict())
        self.assertEqual(tokens, before)

    def test_export_near_supported_ast_depth(self):
        for source in ["+".join(["1"] * 120), "=".join(["x"] * 120), "!" * 120 + "x"]:
            with self.subTest(source=source[:20]):
                node = parse(f"int main(){{return {source};}}")
                json.dumps(node.to_dict(), allow_nan=False)
                self.assertTrue(format_tree(node).startswith("Program"))


class ParserFailureTests(unittest.TestCase):
    def assert_syntax_error(self, source, expected=None):
        with self.assertRaises(CompilerError) as caught:
            parse(source)
        diagnostic = caught.exception.diagnostic
        self.assertEqual(diagnostic.phase, Phase.SYNTAX)
        self.assertIn("Expected ", diagnostic.message)
        self.assertIn(" but found ", diagnostic.message)
        if expected is not None:
            self.assertEqual(str(caught.exception), expected)
        return diagnostic

    def test_exact_expected_found_position(self):
        self.assert_syntax_error("int main(){\n  return 1\n}",
                                 "[Syntax Error at Line 3, Col 1]: Expected ';' but found '}'")

    def test_eof_in_major_constructs(self):
        for source in ["int", "int x", "int f(", "int f(int", "int f(int x,", "int f(){",
                       "int f(){if(", "int f(){while(x)", "int f(){for(;;", "int f(){return",
                       "int f(){a[", "int f(){f(", "int f(){(1+"]:
            with self.subTest(source=source):
                diagnostic = self.assert_syntax_error(source)
                self.assertTrue(diagnostic.message.endswith("found EOF"))

    def test_missing_delimiters_operands_and_invalid_declarations(self):
        for source in ["int main( {}", "int x=;", "int f(){return 1+;}", "int a[];",
                       "int f(){a[1;}", "int f(){f(1,);}", "int f(){else;}",
                       "int f(){if(x) int y;}", "int f(){for(int i=0 i<2;i++);}",
                       "int f(int x int y){}", "int f(){if(x);else else;}"]:
            with self.subTest(source=source):
                self.assert_syntax_error(source)

    def test_excluded_syntax_is_rejected_at_its_designated_phase(self):
        syntax_sources = ["int *p;", "int a[2][3];", "struct S{};", "unsigned int x;",
                          "int a,b;", "int a[2]={1,2};", "int f();", "int f(void){}",
                          "int f(int a[]){}", "int f(){switch(x){}}", "int f(){break;}",
                          "int f(){continue;}", "int f(){goto label;}", "int f(){do{}while(x);}",
                          "int f(){x<<2;}", "int f(){x>>2;}", "int f(){*p=2;}"]
        for source in syntax_sources:
            with self.subTest(source=source):
                self.assert_syntax_error(source)
        for source in ["int f(){x&y;}", "int f(){&x;}", "int f(){a?b:c;}"]:
            with self.subTest(source=source), self.assertRaises(CompilerError) as caught:
                parse(source)
            self.assertEqual(caught.exception.diagnostic.phase, Phase.LEXICAL)

    def test_excluded_keywords_cannot_be_used_as_identifiers(self):
        for keyword in ["break", "continue", "switch", "static", "typedef", "sizeof"]:
            with self.subTest(keyword=keyword):
                self.assert_syntax_error(f"int {keyword};")

    def test_trailing_tokens_cannot_be_silently_ignored(self):
        for source in ["int main(){} }", "int main(){} 42", "int main(){} print(1);"]:
            with self.subTest(source=source):
                self.assert_syntax_error(source)

    def test_lexical_error_phase_is_preserved(self):
        with self.assertRaises(CompilerError) as caught:
            parse("int main(){@}")
        self.assertEqual(caught.exception.diagnostic.phase, Phase.LEXICAL)

    def test_deep_source_has_controlled_nesting_diagnostic(self):
        sources = ["int main(){return " + "(" * 200 + "1" + ")" * 200 + ";}",
                   "int main(){" + "{" * 200 + ";" + "}" * 200 + "}",
                   "int main(){" + "if(x)" * 200 + ";}",
                   "int main(){return " + "+".join(["1"] * 1000) + ";}",
                   "int main(){return " + "!" * 1000 + "x;}",
                   "int main(){" + "=".join(["x"] * 1000) + ";}"]
        for source in sources:
            with self.subTest(source=source[:40]):
                self.assertEqual(self.assert_syntax_error(source).code, "SYNTAX_NESTING_LIMIT")

    def test_token_contract_misuse_is_a_programming_error(self):
        for tokens in [[], tokenize("x")[:-1], tokenize("") + tokenize("")]:
            with self.subTest(tokens=tokens), self.assertRaises(ValueError):
                parse_tokens(tokens)

    def test_seeded_token_sequences_finish_without_host_exceptions(self):
        rng = random.Random(824)
        spellings = ["int", "x", "(", ")", "{", "}", "[", "]", ";", ",", "=", "1",
                     "+", "++", "return", "if", "else", "for", "while"]
        for _ in range(300):
            source = " ".join(rng.choices(spellings, k=rng.randrange(1, 70)))
            try:
                program = parse(source)
            except CompilerError as error:
                self.assertEqual(error.diagnostic.phase, Phase.SYNTAX)
            else:
                self.assertIsNotNone(program.to_dict())


if __name__ == "__main__":
    unittest.main()
