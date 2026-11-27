const modelAliases = {
  llama: ['lama', 'lhama'], qwen: ['quen', 'kuen'],
  coder: ['qwen coder', 'programação'], deepseek: ['deep seek'],
  gemma: ['gema'], phi: ['fi', 'phi quatro mini'], mistral: []
};

function spokenName(text) {
  return text.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '')
    .replace(/[^a-z0-9]+/g, ' ').trim();
}

function modelCommand(text, models, modes) {
  const words = spokenName(text).replace(/^lia /, '');
  const verb = /^(?:ativar|ative|ativa|trocar|troque|mudar|mude|selecionar|selecione|usar|use)\s+(?:(?:para|pro|pra)\s+)?(?:[oa]\s+)?/;
  const request = words.replace(verb, '');
  const prefix = /^(modo|modelo|ia)\s+/;
  if (request === words && !prefix.test(request)) return null;
  const type = request.match(prefix)?.[1];
  const target = request.replace(prefix, '').replace(/^ia /, '');
  for (const [key, tag] of Object.entries(models)) {
    const names = [key, tag, ...(modelAliases[key] || [])];
    if (names.some(name => spokenName(name) === target)) return {model: key};
  }
  if (type !== 'modelo') {
    const mode = Object.keys(modes).find(name => spokenName(name) === target);
    if (mode) return {mode};
  }
  return type ? {error: 'Nome desconhecido. Consulte as opções de modo e modelo.'} : null;
}

function hasModel(tag, installed) {
  return installed.includes(tag) || (!tag.includes(':') && installed.includes(tag + ':latest'));
}
