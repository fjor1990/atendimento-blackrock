/*
 * Planilha Black Rock - recebe os pedidos do app e organiza na planilha.
 * Cole este código em: planilha do Google > Extensões > Apps Script.
 * Troque a SENHA abaixo por uma senha sua (a mesma que você digita no app).
 */
const SENHA = 'TROQUE-POR-UMA-SENHA-SUA';

const COLS_PED = ['Data','Hora','Tipo','Nº','Cliente','Status','Situação','Pagamento','Total','Pago','A pagar','Itens','Observação','Atualizado em','ID'];
const COLS_TUR = ['Data','Início','Encerramento','Pedidos','Comandas','Total vendido','Recebido','A receber','Situação','Atualizado em','Chave'];

function doPost(e) {
  let d;
  try { d = JSON.parse(e.postData.contents); } catch (err) { return resp_({ ok: false, erro: 'json' }); }
  return trata_(d);
}

function doGet(e) {
  if (!e || !e.parameter || !e.parameter.p) return resp_({ ok: true, msg: 'Planilha Black Rock ativa' });
  let d;
  try { d = JSON.parse(e.parameter.p); } catch (err) { return resp_({ ok: false, erro: 'json' }); }
  return trata_(d);
}

function trata_(d) {
  if (d.token !== SENHA) return resp_({ ok: false, erro: 'senha' });
  const lock = LockService.getScriptLock();
  lock.waitLock(30000);
  try {
    const ss = SpreadsheetApp.getActiveSpreadsheet();
    if (d.acao === 'ping') {
      aba_(ss, 'Conexão', ['Teste de conexão']).appendRow(['OK em ' + new Date().toLocaleString('pt-BR')]);
      return resp_({ ok: true });
    }
    if (d.pedidos && d.pedidos.length) upsertPedidos_(ss, d.pedidos);
    if (d.excluidos && d.excluidos.length) marcarExcluidos_(ss, d.excluidos);
    if (d.turno) upsertTurno_(ss, d.turno);
    return resp_({ ok: true });
  } finally {
    lock.releaseLock();
  }
}

function resp_(o) {
  return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON);
}

function aba_(ss, nome, cols) {
  let sh = ss.getSheetByName(nome);
  if (!sh) {
    sh = ss.insertSheet(nome);
    sh.appendRow(cols);
    sh.getRange(1, 1, 1, cols.length).setFontWeight('bold').setBackground('#e06a1f').setFontColor('#111111');
    sh.setFrozenRows(1);
  }
  return sh;
}

// mapa: valor da coluna "col" -> número da linha
function indice_(sh, col) {
  const n = sh.getLastRow() - 1;
  const m = {};
  if (n < 1) return m;
  sh.getRange(2, col, n, 1).getValues().forEach(function (v, i) { m[String(v[0])] = i + 2; });
  return m;
}

function upsertPedidos_(ss, lista) {
  const sh = aba_(ss, 'Pedidos', COLS_PED);
  const idx = indice_(sh, COLS_PED.length);
  lista.forEach(function (p) {
    const linha = [p.dia, p.hora, p.tipo, p.num, p.ref, p.status, p.sit, p.pag, p.total, p.pago, p.falta, p.itens, p.obs, p.upd, p.id];
    if (idx[p.id]) {
      sh.getRange(idx[p.id], 1, 1, linha.length).setValues([linha]);   // atualiza o MESMO pedido
    } else {
      sh.appendRow(linha);                                              // pedido novo vai para o fim
      idx[p.id] = sh.getLastRow();
    }
  });
  const ult = sh.getLastRow();
  if (ult > 1) sh.getRange(2, 9, ult - 1, 3).setNumberFormat('"R$" #,##0.00');
}

function marcarExcluidos_(ss, ids) {
  const sh = ss.getSheetByName('Pedidos');
  if (!sh) return;
  const idx = indice_(sh, COLS_PED.length);
  ids.forEach(function (id) {
    if (idx[id]) {
      sh.getRange(idx[id], 6).setValue('EXCLUÍDO');
      sh.getRange(idx[id], 7).setValue('Excluído');
    }
  });
}

function upsertTurno_(ss, t) {
  const sh = aba_(ss, 'Resumo por dia', COLS_TUR);
  const idx = indice_(sh, COLS_TUR.length);
  const linha = [t.dia, t.ini, t.fim, t.pedidos, t.comandas, t.total, t.recebido, t.areceber, t.sit, t.upd, t.chave];
  if (idx[t.chave]) sh.getRange(idx[t.chave], 1, 1, linha.length).setValues([linha]);
  else sh.appendRow(linha);
  const ult = sh.getLastRow();
  if (ult > 1) sh.getRange(2, 6, ult - 1, 3).setNumberFormat('"R$" #,##0.00');
}
