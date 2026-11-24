const assert = require('node:assert/strict');
const { test } = require('node:test');
const { readFileSync } = require('node:fs');
const { join } = require('node:path');
const vm = require('node:vm');

const html = readFileSync(join(__dirname, '../index.html'), 'utf8');
const script = html.match(/<script>([\s\S]*?)<\/script>/)[1];

function element() {
  return {
    textContent: '',
    children: [],
    append(...children) { this.children.push(...children); },
    replaceChildren(...children) { this.children = children; },
  };
}

function openRecipe(fetch) {
  const ids = ['servSlider', 'recipeStatus', 'updateRecipe', 'recipeTitle', 'ingList', 'mKcal', 'mProt', 'mCarb', 'mFat'];
  const elements = Object.fromEntries(ids.map(id => [id, element()]));
  elements.servSlider.value = '6';
  const window = {};
  vm.runInNewContext(script, { window, fetch, document: { getElementById: id => elements[id], createElement: element } });
  return { elements, update: window.onload };
}

test('la mise à jour envoie le nombre de personnes et affiche les quantités reçues', async () => {
  const recipe = {
    title: 'Pâtes',
    servings: 6,
    ingredients: [{ name: 'Tomates & ail', amount: 240, unit: 'g' }],
    macros_per_serving: { kcal: 260, protein_g: 10, carbs_g: 31, fat_g: 7 },
  };
  const { elements, update } = openRecipe(async (url, request) => {
    assert.equal(url, '/api/scale_recipe');
    assert.deepEqual(JSON.parse(request.body), { servings: 6 });
    return { ok: true, json: async () => recipe };
  });
  await update();
  assert.equal(elements.recipeTitle.textContent, 'Pâtes (6 pers.)');
  assert.equal(elements.ingList.children[0].children[0].textContent, 'Tomates & ail');
  assert.equal(elements.ingList.children[0].children[1].textContent, '240 g');
  assert.equal(elements.mKcal.textContent, '260 kcal');
});

test('un échec conserve les résultats affichés et autorise une autre tentative', async () => {
  const { elements, update } = openRecipe(async () => ({ ok: false }));
  elements.recipeTitle.textContent = 'Recette précédente';
  await update();
  assert.equal(elements.recipeTitle.textContent, 'Recette précédente');
  assert.match(elements.recipeStatus.textContent, /Impossible/);
  assert.equal(elements.updateRecipe.disabled, false);
});
