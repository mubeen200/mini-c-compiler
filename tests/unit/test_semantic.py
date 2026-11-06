"""Semantic rules, annotations, constant evaluation, and scope regressions."""

import json
import math
import unittest

from mini_c.ast_nodes import (
    Assignment, Call, Expression, Identifier, Index, Unary, child_nodes, format_tree,
)
from mini_c.compiler_types import CompilerError, DataType, Phase, SourceLocation
from mini_c.constant_eval import evaluate_constant
from mini_c.parser import parse
from mini_c.semantic import analyze, format_symbol_table


def checked(source):
    return analyze(parse(source))


def body(source):
    return checked(f"int main(){{{source}}}")


class SemanticScopeTests(unittest.TestCase):
    def test_globals_visible_in_functions_before_their_declaration(self):
        result = checked("int main(){return value;} int value=3;")
        reference = result.program.declarations[0].body.statements[0].value
        self.assertEqual(reference.symbol_id, result.program.declarations[1].symbol_id)

    def test_nested_shadowing_and_initializer_resolve_outer_name(self):
        result = body("int x=1; {float x=x; print(x);} return x;")
        block = result.program.declarations[0].body
        outer = block.statements[0]
        inner = block.statements[1].statements[0]
        self.assertNotEqual(outer.symbol_id, inner.symbol_id)
        self.assertEqual(inner.initializer.symbol_id, outer.symbol_id)
        self.assertEqual(block.statements[1].statements[1].expression.arguments[0].symbol_id,
                         inner.symbol_id)
        self.assertEqual(block.statements[-1].value.symbol_id, outer.symbol_id)
        self.assertEqual(result.symbol_table.current_scope_id, 0)

    def test_parameter_and_outer_body_share_one_scope(self):
        result = checked("int f(int p){return p;} int main(){return f(2);}")
        function = result.program.declarations[0]
        parameter = function.parameters[0]
        self.assertEqual(function.body.statements[0].value.symbol_id, parameter.symbol_id)
        row = next(s for s in result.symbol_table.dump() if s["symbol_id"] == parameter.symbol_id)
        self.assertEqual(row["scope_id"], function.body.scope_id)
        self.assertTrue(row["is_parameter"])

    def test_for_scope_is_shared_by_all_clauses_and_ends_after_body(self):
        result = body("int i=9; for(int i=0;i<3;i++){print(i);} return i;")
        block = result.program.declarations[0].body
        loop = block.statements[1]
        local_id = loop.initializer.symbol_id
        self.assertEqual(loop.condition.left.symbol_id, local_id)
        self.assertEqual(loop.update.operand.symbol_id, local_id)
        self.assertEqual(loop.body.statements[0].expression.arguments[0].symbol_id, local_id)
        self.assertEqual(block.statements[-1].value.symbol_id, block.statements[0].symbol_id)

    def test_symbol_ids_are_deterministic_across_compilations(self):
        source = "int g; int f(int p){int x;{int x;}return p;} int main(){return f(g);}"
        self.assertEqual(checked(source).to_dict(), checked(source).to_dict())

    def test_reanalyzing_same_ast_is_deterministic(self):
        program = parse("int main(){int x=1; return x;}")
        first = analyze(program).to_dict()
        self.assertEqual(analyze(program).to_dict(), first)

    def test_symbol_dump_has_required_metadata_for_closed_scopes(self):
        result = body("char a[3]; {bool x;} return 0;")
        rows = result.symbol_table.dump()
        array, variable = rows[1:]
        self.assertEqual((array["category"], array["memory_offset"], array["size"]), ("Array", 0, 12))
        self.assertEqual((variable["scope_level"], variable["memory_offset"], variable["size"]), (2, 12, 4))
        self.assertEqual(variable["line_declared"], 1)
        table = format_symbol_table(result.symbol_table)
        for heading in ["Identifier Name", "Data Type", "Category", "Scope Level", "Memory Offset", "Size", "Line Declared"]:
            self.assertIn(heading, table.splitlines()[0])


class SemanticValidTypeTests(unittest.TestCase):
    def test_complete_scalar_assignment_argument_and_return_matrices(self):
        allowed = {("int", "int"), ("float", "float"), ("char", "char"), ("bool", "bool"),
                   ("int", "char"), ("float", "int"), ("float", "char")}
        for target in ["int", "float", "char", "bool"]:
            for source in ["int", "float", "char", "bool"]:
                examples = [
                    f"int main(){{{target} t;{source} s;t=s;}}",
                    f"void f({target} p){{}}int main(){{{source} s;f(s);}}",
                    f"{target} f(){{{source} s;return s;}}int main(){{}}",
                ]
                for index, example in enumerate(examples):
                    with self.subTest(target=target, source=source, context=index):
                        if (target, source) in allowed:
                            self.assertIsNotNone(checked(example))
                        else:
                            with self.assertRaises(CompilerError) as caught:
                                checked(example)
                            self.assertEqual(caught.exception.diagnostic.phase, Phase.SEMANTIC)

    def test_complete_scalar_binary_operator_matrix(self):
        for left in ["int", "float", "char", "bool"]:
            for right in ["int", "float", "char", "bool"]:
                for operator in ["+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">=", "&&", "||"]:
                    numeric = left != "bool" and right != "bool"
                    comparison = operator in {"==", "!=", "<", "<=", ">", ">="}
                    valid = numeric
                    if operator == "%":
                        valid = numeric and "float" not in (left, right)
                    elif operator in {"&&", "||"}:
                        valid = True
                    elif operator in {"==", "!="} and left == right == "bool":
                        valid = True
                    source = f"int main(){{{left} l;{right} r;print(l {operator} r);}}"
                    with self.subTest(left=left, right=right, operator=operator):
                        if valid:
                            result = checked(source)
                            node = result.program.declarations[0].body.statements[-1].expression.arguments[0]
                            expected = "bool" if comparison or operator in {"&&", "||"} else "float" if "float" in (left, right) else "int"
                            self.assertEqual(node.inferred_type.value, expected)
                        else:
                            with self.assertRaises(CompilerError) as caught:
                                checked(source)
                            self.assertEqual(caught.exception.diagnostic.phase, Phase.SEMANTIC)

    def test_exact_types_and_all_widening_conversions(self):
        result = body("char c='A'; int i=c; float f=i; float g=c; bool b=true; c='B'; return i;")
        declarations = result.program.declarations[0].body.statements[:5]
        self.assertEqual([d.initializer.inferred_type for d in declarations],
                         [DataType.CHAR, DataType.CHAR, DataType.INT, DataType.CHAR, DataType.BOOL])

    def test_numeric_promotions_comparisons_and_logical_types(self):
        result = body("int i; float f; char c; print(c+c);print(i+f);print(c<f);print(true==false);print(!c);print(i&&f);print(true||c);")
        calls = result.program.declarations[0].body.statements[3:]
        self.assertEqual([s.expression.arguments[0].inferred_type for s in calls],
                         [DataType.INT, DataType.FLOAT, DataType.BOOL, DataType.BOOL,
                          DataType.BOOL, DataType.BOOL, DataType.BOOL])

    def test_assignment_and_increment_have_destination_type(self):
        result = body("int i;float f;int a[2];print(i+=2);print(++i);print(i--);print(f++);print(a[0]+=i);")
        expressions = [s.expression.arguments[0] for s in result.program.declarations[0].body.statements[3:]]
        self.assertEqual([e.inferred_type for e in expressions],
                         [DataType.INT, DataType.INT, DataType.INT, DataType.FLOAT, DataType.INT])

    def test_every_compound_assignment_on_valid_int_and_float_destinations(self):
        for operator in ["+=", "-=", "*=", "/=", "%="]:
            with self.subTest(operator=operator):
                self.assertIsNotNone(body(f"int i=2;i{operator}1;"))
                if operator != "%=":
                    self.assertIsNotNone(body(f"float f=2.0;f{operator}1;"))

    def test_every_arithmetic_comparison_and_logical_operator(self):
        for operator in ["+", "-", "*", "/", "%", "==", "!=", "<", "<=", ">", ">=", "&&", "||"]:
            with self.subTest(operator=operator):
                self.assertIsNotNone(body(f"print(7 {operator} 2);"))

    def test_minimum_integer_and_wrapping_expression_types(self):
        result = body("int min=-2147483648; int wrapped=2147483647+1; return -min;")
        self.assertEqual(result.program.declarations[0].body.statements[0].initializer.inferred_type, DataType.INT)

    def test_array_elements_accept_int_and_char_indices(self):
        result = body("float a[128];char c='A';a[c]=1;print(a[0]);return 0;")
        assignment = result.program.declarations[0].body.statements[2].expression
        self.assertEqual(assignment.target.inferred_type, DataType.FLOAT)
        self.assertEqual(assignment.target.array.symbol_id, result.program.declarations[0].body.statements[0].symbol_id)

    def test_numeric_and_boolean_conditions_all_supported(self):
        for condition in ["1", "1.5", "'A'", "true"]:
            with self.subTest(condition=condition):
                self.assertIsNotNone(body(f"if({condition});while({condition});for(;{condition};);"))

    def test_dynamic_array_indices_and_local_traps_are_not_executed(self):
        self.assertIsNotNone(body("int a[2];int i=input();a[i]=1;int x=1/0;print(a[1/0]);"))

    def test_unused_function_and_input_return_values_are_allowed(self):
        self.assertIsNotNone(checked("int f(){return 1;} int main(){f();input();print(true);}"))


class FunctionAndAnnotationTests(unittest.TestCase):
    def test_forward_calls_mutual_recursion_and_widening_parameters(self):
        result = checked("int main(){return even(4);} int even(int n){if(n==0)return 1;return odd(n-1);} int odd(int n){if(n==0)return 0;return even(n-1);}")
        self.assertEqual(len([s for s in result.symbol_table.dump() if s["category"] == "Func"]), 3)
        self.assertIsNotNone(checked("float f(float n){return n;} int main(){print(f('A'));}"))

    def test_all_return_types_and_widening_returns(self):
        source = "char c(){return 'A';} bool b(){return true;} int i(){return 'B';} float f(){return 2;} void v(){return;} int main(){v();print(c());print(b());print(i());print(f());}"
        self.assertIsNotNone(checked(source))

    def test_conservative_return_coverage_and_main_fallthrough(self):
        for function in ["int f(int x){if(x)return 1;else return 2;}",
                         "int f(int x){if(x)return 1;return 2;}", "int f(){{return 1;}}"]:
            with self.subTest(function=function):
                self.assertIsNotNone(checked(function + "int main(){}"))

    def test_every_expression_is_typed_and_every_reference_is_resolved(self):
        result = checked("int g[3];float f(int p){return p+1.0;} int main(){for(int i=0;i<3;i++){g[i]+=input();print(f(++i));}return g[0];}")
        pending = [result.program]
        ids = {s["symbol_id"] for s in result.symbol_table.dump()} | {"builtin:print", "builtin:input"}
        while pending:
            node = pending.pop()
            if isinstance(node, Expression):
                self.assertIsNotNone(node.inferred_type, type(node).__name__)
            if isinstance(node, (Identifier, Call)):
                self.assertIn(node.symbol_id, ids)
            pending.extend(child_nodes(node))

    def test_builtin_metadata_and_annotated_artifact_export(self):
        result = body("print(input());")
        data = json.loads(json.dumps(result.to_dict(), allow_nan=False))
        outer = data["ast"]["declarations"][0]["body"]["statements"][0]["expression"]
        self.assertEqual(outer["symbol_id"], "builtin:print")
        self.assertEqual(outer["arguments"][0]["inferred_type"], "int")
        self.assertEqual(data["builtins"]["input"]["parameters"], [])
        tree = format_tree(result.program)
        self.assertIn("inferred_type=int", tree)
        self.assertIn("symbol_id=builtin:print", tree)
        self.assertIn("scope_id=1", tree)


class GlobalConstantTests(unittest.TestCase):
    def values(self, declarations):
        result = checked(declarations + "int main(){}")
        return {s["identifier_name"]: result.global_values[s["symbol_id"]].value
                for s in result.symbol_table.dump() if s["symbol_id"] in result.global_values}

    def test_zero_defaults_and_constant_initialization(self):
        values = self.values("int a;float f;char c;bool b;int x=2+3*4;float y='A';")
        self.assertEqual(values, {"a": 0, "f": 0.0, "c": 0, "b": False, "x": 14, "y": 65.0})
        self.assertIs(type(values["f"]), float)
        self.assertIs(type(values["b"]), bool)

    def test_constant_signed_division_remainder_and_integer_wrapping(self):
        values = self.values("int a=-7/3;int b=-7%3;int c=2147483647+1;int d=-2147483648/-1;int e=-2147483648%-1;")
        self.assertEqual(values, {"a": -2, "b": -1, "c": -2147483648, "d": -2147483648, "e": 0})

    def test_constant_binary32_promotion_and_rounding(self):
        values = self.values("float a=16777217;float b=16777216.0+1;bool c=16777217==16777216.0;")
        self.assertEqual(values, {"a": 16777216.0, "b": 16777216.0, "c": True})

    def test_constant_unary_comparison_and_boolean_operations(self):
        values = self.values("int a=+'A';int b=-'A';bool c=!0;bool d=1<2;bool e=2>=2;bool f=true!=false;bool g=1&&2;bool h=0||3;")
        self.assertEqual(values, {"a": 65, "b": -65, "c": True, "d": True,
                                  "e": True, "f": True, "g": True, "h": True})

    def test_short_circuit_constant_evaluation_does_not_execute_skipped_traps(self):
        self.assertEqual(self.values("bool a=false&&(1/0);bool b=true||(1/0);"), {"a": False, "b": True})

    def test_float_special_values_are_json_safe(self):
        result = checked("float a=3.0e38*2.0;float b=(3.0e38*2.0)*0.0;float c=-0.0;int main(){}")
        values = list(result.global_values.values())
        self.assertTrue(math.isinf(values[0].value))
        self.assertTrue(math.isnan(values[1].value))
        self.assertEqual(math.copysign(1.0, values[2].value), -1.0)
        data = json.loads(json.dumps(result.to_dict(), allow_nan=False))
        self.assertEqual(data["global_values"]["s0"]["value"], {"float_special": "inf"})

    def test_only_pure_syntax_is_evaluated(self):
        expression = parse("int main(){return false&&input();}").declarations[0].body.statements[0].value
        self.assertIsNone(evaluate_constant(expression))


class SemanticFailureTests(unittest.TestCase):
    def assert_semantic_error(self, source, fragment):
        with self.assertRaises(CompilerError) as caught:
            checked(source)
        diagnostic = caught.exception.diagnostic
        self.assertEqual(diagnostic.phase, Phase.SEMANTIC)
        self.assertIn(fragment, diagnostic.message)
        return diagnostic

    def test_main_requirements(self):
        for source in ["", "int f(){return 1;}", "int main;", "void main(){}", "int main(int x){}"]:
            with self.subTest(source=source):
                self.assert_semantic_error(source, "main()")

    def test_duplicate_variables_functions_parameters_and_namespace_collisions(self):
        for source in ["int main(){int x;int x;}", "int main(){} int main(){}",
                       "int x;int x;int main(){}", "int x;int x(){}int main(){}",
                       "int f(int p,int p){return p;}int main(){}",
                       "int f(int p){int p;return p;}int main(){}"]:
            with self.subTest(source=source):
                self.assert_semantic_error(source, "Redeclaration")

    def test_undeclared_names_and_scope_expiration(self):
        for source in ["x=1;", "int x=x;", "{int x;}print(x);", "for(int i=0;i<2;i++);print(i);",
                       "print(x);int x;", "for(;;x++) {int x;}"]:
            with self.subTest(source=source):
                self.assert_semantic_error("int main(){" + source + "}", "Undeclared identifier")

    def test_builtin_redeclarations_are_rejected_in_every_scope(self):
        for source in ["int print;int main(){}", "int input(){return 1;}int main(){}",
                       "int main(){int input;}", "int f(int print){return print;}int main(){}"]:
            with self.subTest(source=source):
                self.assert_semantic_error(source, "reserved")

    def test_void_variables_arrays_and_parameters(self):
        for source in ["void x;int main(){}", "int main(){void x;}", "int main(){void a[2];}",
                       "int f(void x){}int main(){}"]:
            with self.subTest(source=source):
                self.assert_semantic_error(source, "void")

    def test_narrowing_and_boolean_assignment_conversions(self):
        for source in ["int x=1.5;", "char c=65;", "bool b=1;", "int x=true;", "float f=false;",
                       "int x;x=2.0;", "int x;x+=1.5;", "char c='A';c+='B';"]:
            with self.subTest(source=source):
                self.assert_semantic_error("int main(){" + source + "}", "Cannot assign")

    def test_invalid_arithmetic_comparison_remainder_and_conditions(self):
        for source, fragment in [
            ("print(true+1);", "requires"), ("print(true<false);", "requires"),
            ("print(true==1);", "requires"), ("print(1.5%2);", "Remainder"),
            ("float f;f%=2;", "Remainder"), ("print(+true);", "requires"),
            ("if(print(1));", "scalar"), ("while(print(1));", "scalar"),
            ("for(;print(1););", "scalar"), ("print(!print(1));", "scalar"),
            ("print(print(1)&&true);", "scalar"),
        ]:
            with self.subTest(source=source):
                self.assert_semantic_error("int main(){" + source + "}", fragment)

    def test_invalid_assignment_and_increment_targets(self):
        for source in ["5++;", "++(i++);", "(i+1)=2;", "input()+=1;", "a=1;", "a++;", "main=1;"]:
            with self.subTest(source=source):
                self.assert_semantic_error("int main(){int i;int a[2];" + source + "}", "modifiable")
        for source in ["char c='A';c++;", "bool b=true;--b;"]:
            with self.subTest(source=source):
                self.assert_semantic_error("int main(){" + source + "}", "int or float l-value")

    def test_function_and_array_names_are_not_scalar_values(self):
        for source in ["int main(){print(main);}", "int main(){int a[2];print(a);}"]:
            with self.subTest(source=source):
                self.assert_semantic_error(source, "not a scalar")

    def test_arrays_enforce_size_index_and_scalar_use_rules(self):
        for source, fragment in [
            ("int a[0];", "between 1 and 1024"), ("int a[1025];", "between 1 and 1024"),
            ("int a[2];print(a[2]);", "outside array"), ("int a[2];print(a[-1]);", "outside array"),
            ("int a[2];print(a[1+1]);", "outside array"), ("int a[2];print(a[true]);", "index must"),
            ("int a[2];print(a[1.0]);", "index must"), ("int x;print(x[0]);", "not an array"),
            ("int a[2];print(a[0][0]);", "named one-dimensional array"),
        ]:
            with self.subTest(source=source):
                self.assert_semantic_error("int main(){" + source + "}", fragment)

    def test_local_storage_limit_is_enforced_through_nested_blocks(self):
        declarations = "".join(f"{{int a{i}[1024];}}" for i in range(17))
        self.assert_semantic_error("int main(){" + declarations + "}", "64 KiB")

    def test_wrong_call_arity_types_and_shadowed_function(self):
        for source, fragment in [
            ("int main(){print();}", "expects 1"), ("int main(){print(1,2);}", "expects 1"),
            ("int main(){input(1);}", "expects 0"), ("int f(int p){return p;}int main(){f();}", "expects 1"),
            ("int f(int p){return p;}int main(){f(1.0);}", "Cannot assign"),
            ("int f(){return 1;}int main(){int f;f();}", "not a function"),
            ("int main(){input()();}", "named function"),
            ("int f(int p){return p;}int main(){int a[2];f(a);}", "not a scalar"),
        ]:
            with self.subTest(source=source):
                self.assert_semantic_error(source, fragment)

    def test_return_values_and_conservative_path_rules(self):
        for function, fragment in [
            ("int f(){return;}", "must return a value"), ("void f(){return 1;}", "cannot return"),
            ("float f(){return true;}", "Cannot assign"), ("char f(){return 1;}", "Cannot assign"),
            ("int f(int x){if(x)return 1;}", "every path"),
            ("int f(){while(true)return 1;}", "every path"),
            ("int f(){for(;;)return 1;}", "every path"),
        ]:
            with self.subTest(function=function):
                self.assert_semantic_error(function + "int main(){}", fragment)
        self.assert_semantic_error("int main(){return;}", "must return a value")

    def test_void_results_cannot_be_used_as_values(self):
        for statement in ["int x=print(1);", "print(print(1));", "return print(1);"]:
            with self.subTest(statement=statement):
                self.assert_semantic_error("int main(){" + statement + "}", "void")

    def test_global_initializer_restrictions_and_traps(self):
        for declaration, fragment in [
            ("int a=1;int b=a;", "only literals"), ("int a=input();", "only literals"),
            ("bool a=false&&input();", "only literals"), ("int a=1/0;", "by zero"),
            ("int a=1%0;", "by zero"), ("float a=1.0/0.0;", "by zero"),
            ("bool a=true+false;", "requires"), ("float a=true+1;", "requires"),
        ]:
            with self.subTest(declaration=declaration):
                self.assert_semantic_error(declaration + "int main(){}", fragment)

    def test_integer_boundary_is_valid_only_under_direct_unary_minus(self):
        for expression in ["2147483648", "+2147483648", "0-2147483648"]:
            with self.subTest(expression=expression):
                self.assert_semantic_error("int main(){print(" + expression + ");}", "directly under unary minus")

    def test_unreachable_statements_are_still_checked(self):
        self.assert_semantic_error("int main(){return 0;missing=1;}", "Undeclared")

    def test_exact_diagnostic_location_and_phase(self):
        diagnostic = self.assert_semantic_error("int main(){\n  missing=1;\n}", "Undeclared")
        self.assertEqual(diagnostic.span.start, SourceLocation(2, 3))
        self.assertEqual(str(diagnostic), "[Semantic Error at Line 2, Col 3]: Undeclared identifier 'missing'")


if __name__ == "__main__":
    unittest.main()
