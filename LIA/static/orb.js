(() => {
  const canvas = document.getElementById('orb');
  const ctx = canvas.getContext('2d');
  if (!ctx) return;
  const motion = matchMedia('(prefers-reduced-motion: reduce)');
  const tau = 2 * Math.PI;
  const vertices = Array.from({length: 21}, (_, row) => {
    const latitude = Math.PI * (row / 20 - 0.5);
    return Array.from({length: 48}, (_, col) => {
      const angle = tau * (col + 0.35 * Math.sin(latitude * 4)) / 48;
      return [Math.cos(latitude)*Math.cos(angle), Math.sin(latitude), Math.cos(latitude)*Math.sin(angle)];
    });
  });
  let phase = 0, last = 0, frame = 0;
  function draw(time) {
    frame = 0;
    if (document.hidden || document.getElementById('app').hidden) return;
    if (!motion.matches) frame = requestAnimationFrame(draw);
    if (last && time - last < 38 && !motion.matches) return;
    const state = document.getElementById('state').textContent;
    const speed = {PRONTA: 0.00017, OUVINDO: 0.00038, PENSANDO: 0.00055, RESPONDENDO: 0.00042};
    if (!motion.matches) phase += Math.min(time-last, 80) * (speed[state] || speed.PRONTA);
    last = time;
    const light = document.body.classList.contains('light');
    const ink = light ? '92,42,164' : '200,159,255';
    const glow = ctx.createRadialGradient(220,215,0,220,220,201);
    glow.addColorStop(0, light ? '#a871e88a' : '#9b58e880');
    glow.addColorStop(0.68, light ? '#bc95ed40' : '#7d42ca32');
    glow.addColorStop(1,'#9555eb00');
    ctx.clearRect(0,0,440,440);
    ctx.fillStyle = glow;
    ctx.fillRect(0,0,440,440);
    const points = vertices.map(row => row.map(([x,y,z]) => {
      const X = x*Math.cos(phase)-z*Math.sin(phase);
      const Z = x*Math.sin(phase)+z*Math.cos(phase);
      const scale = 124/(1-Z*0.15);
      return [220+scale*(X*0.96-y*0.28),220+scale*(X*0.28+y*0.96),Z];
    }));
    for (let r=1; r<points.length; r++) {
      for (let c=0; c<48; c++) {
        const [x,y,z] = points[r][c];
        ctx.strokeStyle = 'rgba('+ink+','+(0.12+0.56*Math.max(0,z))+')';
        ctx.lineWidth = z>0 ? 1.25 : 0.6;
        ctx.beginPath();
        ctx.moveTo(...points[r-1][c].slice(0,2));
        ctx.lineTo(x,y);
        ctx.lineTo(...points[r][(c+1)%48].slice(0,2));
        ctx.stroke();
      }
    }
    for (const [i, tilt] of [-0.48,0.68].entries()) {
      ctx.save(); ctx.translate(220,220); ctx.rotate(tilt);
      ctx.strokeStyle='rgba('+ink+',0.52)';
      ctx.beginPath(); ctx.ellipse(0,0,180,58,0,0,tau); ctx.stroke();
      const angle = phase*(i ? -2 : 2)+i*2;
      ctx.fillStyle = light ? '#602bb2' : '#eddfff';
      ctx.beginPath(); ctx.arc(180*Math.cos(angle),58*Math.sin(angle),4,0,tau); ctx.fill();
      ctx.restore();
    }
  }
  function refresh() {
    cancelAnimationFrame(frame); last = 0; frame = requestAnimationFrame(draw);
  }
  for (const [node, attribute] of [[document.body,'class'],[document.getElementById('app'),'hidden']]) {
    new MutationObserver(refresh).observe(node,{attributes:true,attributeFilter:[attribute]});
  }
  document.addEventListener('visibilitychange',refresh);
  motion.addEventListener('change',refresh);
  refresh();
})();
