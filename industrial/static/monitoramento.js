(() => {
  const el = id => document.getElementById(id);
  const escapar = valor => String(valor ?? '—').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
  const numero = v => typeof v === 'number' ? v.toLocaleString('pt-BR', {maximumFractionDigits: 3}) : v ?? '—';
  function tabela(id, linhas, colunas) {
    el(id).innerHTML = linhas.length ? linhas.map(l => '<tr>'+colunas.map(c => '<td>'+escapar(numero(l[c]))+'</td>').join('')+'</tr>').join('') : '<tr><td colspan="'+colunas.length+'">Aguardando dados processados.</td></tr>';
  }
  function opcoes(id, valores) {
    const atual = el(id).value;
    el(id).innerHTML = '<option value="">Todos</option>'+[...new Set(valores)].sort().map(v => '<option>'+escapar(v)+'</option>').join('');
    el(id).value = atual;
  }
  let preenchido = false;
  async function atualizar() {
    if (el('area-monitoramento').hidden) return;
    try {
      const q = new URLSearchParams({fabrica:el('mon-fabrica').value, maquina:el('mon-maquina').value, sensor:el('mon-sensor').value});
      const resposta = await fetch('/api/monitoramento?'+q);
      if (!resposta.ok) throw Error('Streaming indisponível. Execute make subir-id3.');
      const d = await resposta.json(), c = d.qualidade;
      el('mon-status').textContent = `${d.estado.situacao} · atualizado ${new Date().toLocaleTimeString('pt-BR')}`;
      el('mon-qualidade').textContent = `Eventos recebidos: ${c.recebidos} · aceitos: ${c.aceitos} · rejeitados: ${c.rejeitados} · duplicados: ${c.duplicados} · atrasados: ${c.atrasados} · reconciliação: ${c.reconciliado ? 'OK' : 'pendente'}. Escopo global.`;
      tabela('mon-leituras',d.leituras,['unidade_fabril_id','maquina_id','sensor_id','valor','timestamp_evento']);
      tabela('mon-janelas',d.janelas,['maquina_id','sensor_id','janela_inicio','quantidade','media','maximo']);
      tabela('mon-alertas',d.alertas,['evento_id','maquina_id','sensor_id','valor','limite_maximo','latencia_ms','emitido_em']);
      const fx = d.cambio;
      el('mon-cambio').textContent = `${fx.situacao} · USD/BRL venda: ${numero(fx.brl_usd)} · referência: ${fx.data_referencia || '—'} · publicação: ${fx.publicada_em || '—'} · consulta: ${fx.consultada_em || '—'}`;
      el('mon-fonte').textContent = fx.fonte || 'Banco Central do Brasil · PTAX';
      const custo = fx.enriquecimento?.custos?.find(c=>c.maquina_id==='M-01');
      el('mon-efeito').textContent = custo ? `M-01 · material anterior: R$ ${numero(custo.material_anterior_brl_un)}/un · com PTAX: R$ ${numero(custo.material_ptax_brl_un)}/un · diferença: R$ ${numero(custo.diferenca_material_brl_un)}/un. Saída complementar persistida.` : 'Custos complementares ainda não publicados.';
      if (!preenchido && d.leituras.length) {
        opcoes('mon-fabrica', d.leituras.map(l=>l.unidade_fabril_id));
        opcoes('mon-maquina', d.leituras.map(l=>l.maquina_id));
        opcoes('mon-sensor', d.leituras.map(l=>l.sensor_id));
        preenchido = true;
      }
    } catch (e) { el('mon-status').textContent = e.message; }
  }
  ['mon-fabrica','mon-maquina','mon-sensor'].forEach(id=>el(id).addEventListener('change',atualizar));
  document.querySelector('[data-area="monitoramento"]').addEventListener('click',atualizar);
  el('mon-atualizar').addEventListener('click',atualizar);
  setInterval(atualizar,5000);
  atualizar();
})();
