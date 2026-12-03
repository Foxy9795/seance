       >>SOURCE FORMAT FREE
identification division.
program-id. blank-zero-decimal-comma.
environment division.
configuration section.
special-names.
    decimal-point is comma.
data division.
working-storage section.
01 row-data.
    02 amount-field pic 99V99 blank when zero.
    02 after-amount pic X value "#".
01 parsed-number pic S9(5)V99.
01 already-edited pic ZZ,99 blank when zero.
procedure division.
    move 12,349 to amount-field already-edited
    move amount-field to parsed-number
    display "[" row-data "] [" parsed-number "] [" already-edited "]"
    compute amount-field rounded = 1,235
    move amount-field to parsed-number
    display "[" row-data "] [" parsed-number "]"
    move 0 to amount-field already-edited
    display "[" row-data "] [" already-edited "]"
    stop run.
