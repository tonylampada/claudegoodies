# tabulate came from pypi.org, through this page's fetch().
from tabulate import tabulate

rows = [
    ("npm", "registry.npmjs.org", "kleur"),
    ("pip", "pypi.org", "tabulate"),
]
print(tabulate(rows, headers=["tool", "registry", "package"], tablefmt="github"))
