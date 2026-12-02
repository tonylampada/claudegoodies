// kleur came from registry.npmjs.org, through this page's fetch().
const kleur = require("kleur");

const langs = ["shell", "python", "node"];
for (const lang of langs) {
  console.log(kleur.green("✔"), "this box speaks", kleur.bold(lang));
}
