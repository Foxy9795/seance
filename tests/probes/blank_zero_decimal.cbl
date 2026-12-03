       >>SOURCE FORMAT FREE
identification division.
program-id. blank-zero-decimal.
environment division.
input-output section.
file-control.
    select output-file assign to "OUTPUT"
        organization is line sequential.
data division.
file section.
fd output-file.
01 output-line pic X(7).
working-storage section.
01 row-data.
    02 amount-field pic 9(3)V99 blank when zero value 2.345.
    02 after-amount pic X value "#".
01 fractional-field pic V99 blank when zero.
01 whole-field pic 99V blank when zero.
01 parsed-number pic S9(5)V9(5).
01 text-copy pic X(12).
procedure division.
    open output output-file
    display "width " length of amount-field "/" length of row-data
    perform emit-row
    move 0 to amount-field
    perform emit-row
    if amount-field is numeric
        display "blank is numeric"
    else
        display "blank is not numeric"
    end-if
    move -12.345 to amount-field
    perform emit-row
    if amount-field is numeric display "digits are numeric" end-if
    move amount-field to text-copy
    display "text=[" text-copy "]"
    move "012.36" to amount-field
    perform emit-row
    move "543210" to row-data(1:6)
    perform emit-row
    compute amount-field rounded = 1.235
    perform emit-row
    compute amount-field = 1000
        on size error display "overflow"
    end-compute
    perform emit-row
    initialize amount-field
    perform emit-row
    move 0.07 to fractional-field
    move fractional-field to parsed-number
    display "fraction-only " fractional-field "|" parsed-number
    move 12.34 to whole-field
    display "whole-only " whole-field "|" length of whole-field
    close output-file
    stop run.
emit-row.
    move amount-field to parsed-number
    display "[" amount-field "] [" row-data "] [" parsed-number "]"
    write output-line from row-data.
