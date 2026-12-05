#!/bin/bash
# ./build.sh            the whole paper (solver.pdf)
# ./build.sh sec2_bnb   one section alone, with the preamble (to check that it compiles)
cd "$(dirname "$0")"
if [ $# -eq 0 ]; then pdflatex -interaction=batchmode main.tex >/dev/null; pdflatex -interaction=batchmode main.tex >/dev/null
  grep -c '^!' main.log; grep -i 'undefined' main.log | sort -u | head; exit 0; fi
T=$(mktemp -d); sed -n '1,/^\\begin{document}/p' main.tex > $T/one.tex
printf '\\input{%s}\n\\end{document}\n' "$1" >> $T/one.tex
TEXINPUTS=.: pdflatex -interaction=batchmode -output-directory $T $T/one.tex >/dev/null
grep -A3 '^!' $T/one.log | head -30; grep -c 'Output written' $T/one.log
