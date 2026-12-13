// Teste de sincronização entre aparelhos usando o emulador do Firebase (não toca na produção).
// Simula: dono e funcionário em 2 aparelhos, um 3º login pedindo acesso, um aparelho com a VERSÃO ANTIGA do app,
// e um aparelho sem internet que volta a conectar.
// Uso: npm install && npx playwright install chromium && npm run test:sync
import http from 'node:http';
import { readFileSync, existsSync } from 'node:fs';
import { execSync } from 'node:child_process';
import path from 'node:path';
import { chromium } from 'playwright';

const RAIZ = path.resolve(process.argv[2] || '../..');
const PROJ = 'demo-blackrock', FS = ['127.0.0.1', 8080], AUTH = 'http://127.0.0.1:9099', LOJA = 'lojaTesteSync01';
let ok = 0, falhou = 0;
const t = (c, m) => { if (c) { ok++; console.log('OK', m); } else { falhou++; console.log('FALHOU', m); } };
const espera = ms => new Promise(r => setTimeout(r, ms));
async function ate(fn, ms = 15000) { const f = Date.now() + ms; while (Date.now() < f) { try { if (await fn()) return true; } catch (e) {} await espera(300); } return false; }

// app atual e versão antiga (main) servidos localmente; fb-config aponta para o emulador
let antigo = null;
try { antigo = execSync('git show main:index.html', { cwd: RAIZ, maxBuffer: 50e6 }).toString(); } catch (e) {}
const CFG = `window.FB_CONFIG={apiKey:"demo",authDomain:"x",projectId:"${PROJ}",appId:"demo"};window.FB_EMU={fs:["${FS[0]}",${FS[1]}],auth:"${AUTH}"};`;
const tipos = { '.html': 'text/html', '.js': 'text/javascript', '.css': 'text/css', '.png': 'image/png', '.svg': 'image/svg+xml' };
const srv = http.createServer((q, r) => {
  let u = decodeURIComponent(q.url.split('?')[0]);
  if (u.endsWith('/fb-config.js')) { r.writeHead(200, { 'content-type': 'text/javascript' }); return r.end(CFG); }
  if (u === '/antigo/index.html' && antigo) {
    // versão antiga não conhece FB_EMU: injeta o emulador antes do primeiro uso
    const h = antigo.replace('syDb=firebase.firestore();', 'syDb=firebase.firestore();try{syDb.useEmulator("' + FS[0] + '",' + FS[1] + ')}catch(e){}');
    r.writeHead(200, { 'content-type': 'text/html' }); return r.end(h);
  }
  u = u.replace(/^\/antigo\//, '/');
  const f = path.join(RAIZ, u === '/' ? 'index.html' : u);
  if (!f.startsWith(RAIZ) || !existsSync(f)) { r.writeHead(404); return r.end(); }
  r.writeHead(200, { 'content-type': tipos[path.extname(f)] || 'application/octet-stream' }); r.end(readFileSync(f));
}).listen(8131);
const URL0 = 'http://127.0.0.1:8131/index.html';

// contas e dono (direto no emulador, como se feito pelo Console)
async function conta(email) {
  const r = await fetch(`${AUTH}/identitytoolkit.googleapis.com/v1/accounts:signUp?key=demo`, { method: 'POST', headers: { 'content-type': 'application/json' }, body: JSON.stringify({ email, password: 'senha123', returnSecureToken: true }) });
  return (await r.json()).localId;
}
async function fsAdmin(metodo, caminho, corpo) {
  const r = await fetch(`http://${FS[0]}:${FS[1]}/v1/projects/${PROJ}/databases/(default)/documents/${caminho}`, { method: metodo, headers: { Authorization: 'Bearer owner', 'content-type': 'application/json' }, body: corpo ? JSON.stringify(corpo) : undefined });
  return r.json();
}
await fetch(`${AUTH}/emulator/v1/projects/${PROJ}/accounts`, { method: 'DELETE' });
await fetch(`http://${FS[0]}:${FS[1]}/emulator/v1/projects/${PROJ}/databases/(default)/documents`, { method: 'DELETE' });
const uDono = await conta('dono@loja.com'), uFunc = await conta('func@loja.com'), uNovo = await conta('novo@loja.com');
await fsAdmin('PATCH', `lojas/${LOJA}/membros/${uDono}`, { fields: { papel: { stringValue: 'dono' }, email: { stringValue: 'dono@loja.com' } } });
await fsAdmin('PATCH', `lojas/${LOJA}/membros/${uFunc}`, { fields: { papel: { stringValue: 'membro' }, email: { stringValue: 'func@loja.com' }, em: { integerValue: '1' } } });

const nav = await chromium.launch();
const erros = [];
async function aparelho(nome, url = URL0) {
  const ctx = await nav.newContext({ viewport: { width: 390, height: 844 } });
  const pg = await ctx.newPage();
  pg.on('pageerror', e => erros.push(nome + ': ' + e.message));
  await pg.route('**/cdnjs.cloudflare.com/**', r => r.abort());
  await pg.goto(url);
  await pg.evaluate(c => { localStorage.setItem('br_sync_v1', JSON.stringify({ code: c })); }, LOJA);
  await pg.reload(); await espera(1500);
  return { ctx, pg, nome };
}
const cls = pg => pg.evaluate(() => (JSON.parse(localStorage.getItem('lanchonete_v1') || '{}').clientes || []).map(c => c.nome).sort());
async function login(a, email) {
  const pg = a.pg;
  await pg.click('#btnCfg'); await pg.fill('#pinIn', '1234'); await pg.click('#pinOk'); await pg.click('#cGrid [data-sec=sincronizar]');
  await ate(() => pg.isVisible('#auEmail'));
  await pg.fill('#auEmail', email); await pg.fill('#auSenha', 'senha123'); await pg.click('#auEntrar');
  await ate(async () => (await pg.innerText('#auQuem')).includes(email));
}
async function novoCliente(a, nome, tel) {
  const pg = a.pg;
  await pg.evaluate(() => { document.querySelectorAll('.modal:not(.hide)').forEach(m => m.classList.add('hide')); document.querySelector('nav button[data-v=clientes]').click(); });
  await pg.click('#cliNovo'); await pg.fill('#cliNome', nome); await pg.fill('#cliTel', tel); await pg.click('#cliSalvar'); await espera(300);
  await pg.evaluate(() => document.querySelectorAll('.modal:not(.hide)').forEach(m => m.classList.add('hide')));
}
try {
  const A = await aparelho('A-dono'), B = await aparelho('B-func');
  // antes do login, cliente fica só no aparelho
  await novoCliente(A, 'Cliente Local A', '41911110001');
  await espera(1500);
  t((await fsAdmin('GET', `lojas/${LOJA}/cli`)).documents === undefined, 'sem login, nenhum cliente vai para a nuvem');
  await login(A, 'dono@loja.com');
  t((await A.pg.innerText('#auQuem')).includes('Dono'), 'A entra como dono');
  t(await ate(async () => ((await fsAdmin('GET', `lojas/${LOJA}/cli`)).documents || []).length >= 1), 'depois do login, o cliente local de A sobe para a nuvem');
  await login(B, 'func@loja.com');
  t(await ate(async () => (await cls(B.pg)).includes('Cliente Local A')), 'B (membro) recebe o cliente de A');
  await novoCliente(B, 'Cliente de B', '41922220002');
  t(await ate(async () => (await cls(A.pg)).includes('Cliente de B')), 'A recebe em tempo real o cliente criado em B');
  // edição
  await B.pg.evaluate(() => { const S = JSON.parse(localStorage.getItem('lanchonete_v1')); }); // nada
  await A.pg.evaluate(() => document.querySelector('nav button[data-v=clientes]').click());
  await A.pg.click('#cliLista [data-cli] >> text=Cliente de B'); await A.pg.click('#cfEd'); await A.pg.fill('#cliNome', 'Cliente de B Editado'); await A.pg.click('#cliSalvar'); await espera(300);
  await A.pg.evaluate(() => document.querySelectorAll('.modal:not(.hide)').forEach(m => m.classList.add('hide')));
  t(await ate(async () => (await cls(B.pg)).includes('Cliente de B Editado') && !(await cls(B.pg)).includes('Cliente de B')), 'edição em A chega em B sem duplicar');
  // offline e reconexão
  await B.ctx.setOffline(true);
  await novoCliente(B, 'Feito Offline', '41933330003');
  await espera(1500);
  t(!(await cls(A.pg)).includes('Feito Offline'), 'sem internet, B guarda o cliente no aparelho');
  await B.ctx.setOffline(false);
  t(await ate(async () => (await cls(A.pg)).includes('Feito Offline'), 25000), 'ao reconectar, o cliente de B chega em A');
  const nA = await cls(A.pg), nB = await cls(B.pg);
  t(JSON.stringify(nA) === JSON.stringify(nB) && new Set(nA).size === nA.length, 'A e B iguais e sem duplicados: ' + nA.join(', '));
  // exclusão
  await A.pg.evaluate(() => document.querySelector('nav button[data-v=clientes]').click());
  await A.pg.click('#cliLista [data-cli] >> text=Feito Offline'); await A.pg.click('#cfDel'); await A.pg.click('#dlgOk'); await espera(300);
  t(await ate(async () => !(await cls(B.pg)).includes('Feito Offline')), 'exclusão em A remove em B');
  // novo login sem aprovação
  const C = await aparelho('C-novo');
  await login(C, 'novo@loja.com');
  t((await C.pg.innerText('#auQuem')).includes('não foi aprovado'), 'C (sem aprovação) vê que precisa de aprovação');
  await espera(1500);
  t((await cls(C.pg)).length === 0, 'C não recebe clientes');
  await C.pg.click('#auPede'); await C.pg.click('#dlgOk');
  await A.pg.evaluate(() => { document.querySelectorAll('.modal:not(.hide)').forEach(m => m.classList.add('hide')); document.querySelector('nav button[data-v=home]').click(); });
  await A.pg.click('#btnCfg'); await A.pg.fill('#pinIn', '1234'); await A.pg.click('#pinOk'); await A.pg.click('#cGrid [data-sec=sincronizar]');
  t(await ate(() => A.pg.isVisible('#auPend [data-auok]')), 'dono vê o pedido de acesso de C');
  await A.pg.click('#auPend [data-auok]');
  await C.pg.evaluate(() => document.querySelector('#cfgX').click()); await C.pg.reload();
  t(await ate(async () => (await cls(C.pg)).length >= 2, 20000), 'depois de aprovado, C recebe os clientes');
  // aparelho com a versão antiga do app (main) usando o mesmo código
  if (antigo) {
    const V = await aparelho('V-antigo', 'http://127.0.0.1:8131/antigo/index.html');
    await V.pg.evaluate(() => { document.querySelectorAll('.modal:not(.hide)').forEach(m => m.classList.add('hide')); });
    await espera(4000);
    const n1 = ((await fsAdmin('GET', `lojas/${LOJA}/cli`)).documents || []).length;
    t(n1 >= 3, 'aparelho com a versão antiga NÃO apaga os clientes da nuvem (' + n1 + ' documentos)');
  } else console.log('(pulado: não encontrei a versão antiga no git)');
  // sair do login para de sincronizar
  t(erros.length === 0, 'sem erros de JavaScript ' + (erros.join(' | ') || ''));
} finally {
  await nav.close(); srv.close();
}
console.log(`\n${ok} OK, ${falhou} falharam`);
process.exit(falhou ? 1 : 0);
