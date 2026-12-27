from common import *
import validate,plots22,report22,release22
while not (out/'baseline_display.csv').exists():time.sleep(4)
time.sleep(1)
validate.original()
validate.validate()
validate.inventory()
plots22.charts()
report22.make()
release22.pack()

