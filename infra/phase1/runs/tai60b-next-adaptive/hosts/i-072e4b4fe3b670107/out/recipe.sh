# run tai60b-next-adaptive: the recipe launch.sh sent (runs/tai60b-next-adaptive/recipe.sh on the laptop), 100 slots
declare -- INSTANCE="qaplib/tai60b.dat"
declare -- PARAMS="../infra/phase1/recipes/tai60b_adaptive.par"
declare -- OPT="608215054"
declare -- UB="608215055"
declare -- GUIDE=""
declare -- EXTRA=""
declare -- ENV=""
declare -- COORD="--budget 600 --target-unit-cpu 600 --steal-after 60 --checkpoint-every 120 --ckpt-upload 300 --trace"
