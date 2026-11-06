"""Assembly runtime shared by generated programs (no external library required)."""


def runtime_support(input_limit, report, reserve_lines):
    reserve_char = "\n".join(reserve_lines(8))
    reserve_int = "\n".join(reserve_lines(32))
    code = f"""
# Buffered byte input, with CRLF and CR normalized to LF.
__mc_get_byte:
lw $t0, __mc_in_push
li $t1, -2
beq $t0, $t1, __mc_byte_buffer
nop
sw $t1, __mc_in_push
move $v0, $t0
jr $ra
nop
__mc_byte_buffer:
lw $t0, __mc_in_pos
lw $t1, __mc_in_len
slt $t2, $t0, $t1
bne $t2, $zero, __mc_byte_ready
nop
li $a0, 0
la $a1, __mc_in_buffer
li $a2, 4096
li $v0, 14
syscall
blez $v0, __mc_byte_eof
nop
sw $v0, __mc_in_len
li $t0, 0
__mc_byte_ready:
la $t2, __mc_in_buffer
addu $t2, $t2, $t0
lbu $v0, 0($t2)
addiu $t0, $t0, 1
sw $t0, __mc_in_pos
jr $ra
nop
__mc_byte_eof:
li $v0, -1
jr $ra
nop
__mc_get_char:
{reserve_char}
sw $ra, 4($sp)
jal __mc_get_byte
nop
li $t0, 13
bne $v0, $t0, __mc_char_done
nop
jal __mc_get_byte
nop
li $t0, 10
beq $v0, $t0, __mc_char_newline
nop
sw $v0, __mc_in_push
__mc_char_newline:
li $v0, 10
__mc_char_done:
lw $ra, 4($sp)
addiu $sp, $sp, 8
jr $ra
nop
# Parse a whole signed decimal input line. Accumulate negatively so INT_MIN
# remains representable; consume the whole line before reporting invalid input.
__mc_read_int:
{reserve_int}
sw $ra, 28($sp)
sw $s0, 0($sp)
sw $s1, 4($sp)
sw $s2, 8($sp)
sw $s3, 12($sp)
sw $s4, 16($sp)
sw $s5, 20($sp)
move $s0, $zero
move $s1, $zero
move $s2, $zero
move $s3, $zero
move $s4, $zero
move $s5, $zero
jal __mc_get_char
nop
li $t0, -1
beq $v0, $t0, __mc_error_5
nop
lw $t0, __mc_input_count
addiu $t0, $t0, 1
sw $t0, __mc_input_count
__mc_int_loop:
move $t4, $v0
li $t0, -1
beq $t4, $t0, __mc_int_end
nop
li $t0, 10
beq $t4, $t0, __mc_int_end
nop
addiu $s4, $s4, 1
li $t0, {input_limit}
slt $t0, $t0, $s4
bne $t0, $zero, __mc_error_6
nop
andi $t0, $s5, 1
bne $t0, $zero, __mc_int_next
nop
# t1 is an ASCII whitespace predicate (newline handled above).
li $t1, 32
xor $t1, $t4, $t1
sltiu $t1, $t1, 1
addiu $t2, $t4, -9
sltiu $t2, $t2, 5
or $t1, $t1, $t2
beq $s2, $zero, __mc_int_leading
nop
li $t0, 3
beq $s2, $t0, __mc_int_trailing
nop
li $t0, 1
beq $s2, $t0, __mc_int_digit
nop
bne $t1, $zero, __mc_int_to_trailing
nop
j __mc_int_digit
nop
__mc_int_leading:
bne $t1, $zero, __mc_int_next
nop
li $t0, 43
beq $t4, $t0, __mc_int_sign
nop
li $t0, 45
bne $t4, $t0, __mc_int_digit
nop
li $s1, 1
__mc_int_sign:
li $s2, 1
j __mc_int_next
nop
__mc_int_to_trailing:
li $s2, 3
j __mc_int_next
nop
__mc_int_trailing:
bne $t1, $zero, __mc_int_next
nop
j __mc_int_invalid
nop
__mc_int_digit:
addiu $t4, $t4, -48
sltiu $t0, $t4, 10
beq $t0, $zero, __mc_int_invalid
nop
li $s3, 1
li $s2, 2
andi $t0, $s5, 2
bne $t0, $zero, __mc_int_next
nop
li $t0, -214748364
slt $t1, $s0, $t0
bne $t1, $zero, __mc_int_overflow
nop
bne $s0, $t0, __mc_int_accumulate
nop
addiu $t0, $s1, 7
slt $t1, $t0, $t4
bne $t1, $zero, __mc_int_overflow
nop
__mc_int_accumulate:
sll $t0, $s0, 3
sll $t1, $s0, 1
addu $s0, $t0, $t1
subu $s0, $s0, $t4
j __mc_int_next
nop
__mc_int_invalid:
ori $s5, $s5, 1
j __mc_int_next
nop
__mc_int_overflow:
ori $s5, $s5, 2
__mc_int_next:
jal __mc_get_char
nop
j __mc_int_loop
nop
__mc_int_end:
beq $s3, $zero, __mc_error_3
nop
andi $t0, $s5, 1
bne $t0, $zero, __mc_error_3
nop
andi $t0, $s5, 2
bne $t0, $zero, __mc_error_4
nop
move $v0, $s0
bne $s1, $zero, __mc_int_restore
nop
subu $v0, $zero, $s0
__mc_int_restore:
lw $s0, 0($sp)
lw $s1, 4($sp)
lw $s2, 8($sp)
lw $s3, 12($sp)
lw $s4, 16($sp)
lw $s5, 20($sp)
lw $ra, 28($sp)
addiu $sp, $sp, 32
jr $ra
nop
__mc_error_prefix:
la $a0, __mc_text_prefix
li $v0, 4
syscall
lw $a0, __mc_src_line
li $v0, 1
syscall
la $a0, __mc_text_column
li $v0, 4
syscall
lw $a0, __mc_src_col
li $v0, 1
syscall
la $a0, __mc_text_suffix
li $v0, 4
syscall
jr $ra
nop
"""
    for number in (1, 2, 3, 4, 5, 6, 8):
        code += f"""
__mc_error_{number}:
li $t0, {number}
sw $t0, __mc_status
jal __mc_error_prefix
nop
la $a0, __mc_text_error_{number}
li $v0, 4
syscall
li $a0, 10
li $v0, 11
syscall
j __mc_finish
nop
"""
    code += """
__mc_error_7:
move $t4, $a0
move $t5, $a1
move $t6, $a2
li $t0, 7
sw $t0, __mc_status
jal __mc_error_prefix
nop
la $a0, __mc_text_bounds_a
li $v0, 4
syscall
move $a0, $t4
li $v0, 1
syscall
la $a0, __mc_text_bounds_b
li $v0, 4
syscall
move $a0, $t6
li $v0, 4
syscall
la $a0, __mc_text_bounds_c
li $v0, 4
syscall
move $a0, $t5
li $v0, 1
syscall
la $a0, __mc_text_bounds_d
li $v0, 4
syscall
li $a0, 10
li $v0, 11
syscall
__mc_finish:
"""
    if report:
        code += "li $a0, 30\nli $v0, 11\nsyscall\nla $a0, __mc_text_report\nli $v0, 4\nsyscall\n"
        for index, name in enumerate(("result", "status", "input_count", "fault_index")):
            if index:
                code += "li $a0, 32\nli $v0, 11\nsyscall\n"
            code += f"lw $a0, __mc_{name}\nli $v0, 1\nsyscall\n"
        code += "li $a0, 10\nli $v0, 11\nsyscall\n"
    return code + "li $v0, 10\nsyscall\n"
