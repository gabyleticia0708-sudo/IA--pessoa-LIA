const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const path = require('node:path');
const load = name => fs.readFileSync(path.join(__dirname, '../static', name), 'utf8');
const {modelCommand, hasModel} = vm.runInNewContext(load('model-commands.js')+'\n;({modelCommand, hasModel})');
const models = {llama:'llama3.2:1b', qwen:'qwen3:1.7b', deepseek:'deepseek-r1:1.5b',phi:'phi4-mini'};
const modes = {estudos:'qwen','rápido':'llama'};
for(const [phrase, key] of [
  ['LIA, modo IA Qwen.', 'qwen'], ['Lia, troque para o modelo lhama!', 'llama'],
  ['Mude para Deep Seek', 'deepseek'], ['Selecionar phi quatro mini', 'phi'],
  ['Usar qwen3:1.7b','qwen']
]) assert.equal(modelCommand(phrase, models, modes).model, key);
assert.equal(modelCommand('LIA, ativar modo rápido', models, modes).mode, 'rápido');
assert.equal(modelCommand('Explique o modelo Qwen', models, modes), null);
assert.ok(modelCommand('Lia, modelo inexistente', models, modes).error);
assert.ok(hasModel('phi4-mini', ['phi4-mini:latest']));
assert.equal(hasModel('qwen3:1.7b', ['qwen3:8b']), false);
