const assert = require('node:assert/strict');
const vm = require('node:vm');
const path = require('node:path');
const fs = require('node:fs');
const source = fs.readFileSync(path.join(__dirname, '../static/voice.js'), 'utf8');
const {clapDetector, voiceCommand} = vm.runInNewContext(source + '\n;({clapDetector,voiceCommand})');
function countPairs(onsets, duration=32) {
  const detect = clapDetector();
  let pairs = 0;
  for (let t=0; t<2400; t+=16) {
    const loud = onsets.some(onset => t>=onset && t<onset+duration);
    if (detect(loud ? .62 : .02, loud ? .13 : .005,t)) pairs++;
  }
  return pairs;
}
assert.equal(countPairs([128,512]),1);
assert.equal(countPairs([128]),0);
assert.equal(countPairs([128,1104]),0);
assert.equal(countPairs([128,240]),0);
assert.equal(countPairs([128,640],256),0);
assert.equal(voiceCommand('  Lia, modo IA Qwen.',false).text,'modo IA Qwen.');
assert.equal(voiceCommand('Lia!',false).awake,true);
assert.equal(voiceCommand('Que horas são?',false).text,'');
assert.equal(voiceCommand('Que horas são?',true).text,'Que horas são?');
console.log('Detecção sintética e comandos de voz OK');
