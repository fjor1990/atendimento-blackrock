// Testa firestore.rules (fase 1) e firestore.fase2.rules no emulador local.
// Uso: npm install && npm test   (precisa de Java 11+)
import { readFileSync } from 'node:fs';
import { initializeTestEnvironment, assertSucceeds, assertFails } from '@firebase/rules-unit-testing';
import { doc, getDoc, setDoc, deleteDoc, collection, getDocs, writeBatch } from 'firebase/firestore';

const [fase1, fase2] = process.argv.slice(2);
let ok = 0, falhou = 0;
async function t(nome, fn) { try { await fn(); ok++; console.log('OK', nome); } catch (e) { falhou++; console.log('FALHOU', nome, '-', e.message); } }
const U = (j = '{}', t = 'cli', k = 'c1') => ({ t, k, j, u: Date.now() });

async function prepara(env) {
  await env.clearFirestore();
  await env.withSecurityRulesDisabled(async (c) => {
    const db = c.firestore();
    await setDoc(doc(db, 'lojas/LOJA1/membros/dono1'), { papel: 'dono', email: 'dono@x.com' });
    await setDoc(doc(db, 'lojas/LOJA1/membros/func1'), { papel: 'membro', email: 'func@x.com', em: 1 });
    await setDoc(doc(db, 'lojas/LOJA1/cli/c1'), U('{"id":"c1","nome":"Maria"}'));
    await setDoc(doc(db, 'lojas/LOJA1/d/orders~1'), U('{"id":"1"}', 'orders', '1'));
    await setDoc(doc(db, 'lojas/LOJA2/membros/dono2'), { papel: 'dono', email: 'dono2@x.com' });
    await setDoc(doc(db, 'lojas/LOJA2/cli/c9'), U('{"id":"c9"}'));
    await setDoc(doc(db, 'lojas/LOJA1/acesso/novo1'), { email: 'novo@x.com', nome: 'x', em: 1 });
  });
}
function atores(env) {
  return {
    anon: env.unauthenticatedContext().firestore(),
    dono: env.authenticatedContext('dono1', { email: 'dono@x.com' }).firestore(),
    func: env.authenticatedContext('func1', { email: 'func@x.com' }).firestore(),
    novo: env.authenticatedContext('novo1', { email: 'novo@x.com' }).firestore(),
    estranho: env.authenticatedContext('estr', { email: 'estr@x.com' }).firestore(),
    dono2: env.authenticatedContext('dono2', { email: 'dono2@x.com' }).firestore(),
  };
}

async function comuns(env, a, fase) {
  // clientes
  await t(`[${fase}] sem login NÃO lê clientes`, () => assertFails(getDocs(collection(a.anon, 'lojas/LOJA1/cli'))));
  await t(`[${fase}] login sem aprovação NÃO lê clientes`, () => assertFails(getDocs(collection(a.estranho, 'lojas/LOJA1/cli'))));
  await t(`[${fase}] membro lê clientes`, () => assertSucceeds(getDocs(collection(a.func, 'lojas/LOJA1/cli'))));
  await t(`[${fase}] membro grava cliente`, () => assertSucceeds(setDoc(doc(a.func, 'lojas/LOJA1/cli/c2'), U('{"id":"c2"}', 'cli', 'c2'))));
  await t(`[${fase}] membro grava campos do cadastro`, () => assertSucceeds(setDoc(doc(a.func, 'lojas/LOJA1/cli/_campos'), U('null', 'cfg', 'cliCampos'))));
  await t(`[${fase}] cliente com campo extra é recusado`, () => assertFails(setDoc(doc(a.func, 'lojas/LOJA1/cli/c3'), { ...U(), x: 1 })));
  await t(`[${fase}] cliente com tipo errado é recusado`, () => assertFails(setDoc(doc(a.func, 'lojas/LOJA1/cli/c3'), U('{}', 'orders'))));
  await t(`[${fase}] membro apaga cliente`, () => assertSucceeds(deleteDoc(doc(a.func, 'lojas/LOJA1/cli/c2'))));
  await t(`[${fase}] sem login NÃO apaga cliente`, () => assertFails(deleteDoc(doc(a.anon, 'lojas/LOJA1/cli/c1'))));
  await t(`[${fase}] dono de OUTRA loja NÃO lê clientes desta`, () => assertFails(getDocs(collection(a.dono2, 'lojas/LOJA1/cli'))));
  await t(`[${fase}] membro desta loja NÃO lê clientes de outra`, () => assertFails(getDocs(collection(a.func, 'lojas/LOJA2/cli'))));
  // membros
  await t(`[${fase}] cada login lê o próprio registro de membro`, () => assertSucceeds(getDoc(doc(a.func, 'lojas/LOJA1/membros/func1'))));
  await t(`[${fase}] login não aprovado vê que não é membro`, () => assertSucceeds(getDoc(doc(a.estranho, 'lojas/LOJA1/membros/estr'))));
  await t(`[${fase}] login não aprovado NÃO lista membros`, () => assertFails(getDocs(collection(a.estranho, 'lojas/LOJA1/membros'))));
  await t(`[${fase}] ninguém se autoaprova`, () => assertFails(setDoc(doc(a.estranho, 'lojas/LOJA1/membros/estr'), { papel: 'membro', email: 'estr@x.com', em: 1 })));
  await t(`[${fase}] membro NÃO aprova outros`, () => assertFails(setDoc(doc(a.func, 'lojas/LOJA1/membros/estr'), { papel: 'membro', email: 'estr@x.com', em: 1 })));
  await t(`[${fase}] dono NÃO cria outro dono pelo app`, () => assertFails(setDoc(doc(a.dono, 'lojas/LOJA1/membros/estr'), { papel: 'dono', email: 'estr@x.com', em: 1 })));
  await t(`[${fase}] dono NÃO remove o registro de dono`, () => assertFails(deleteDoc(doc(a.dono, 'lojas/LOJA1/membros/dono1'))));
  await t(`[${fase}] membro NÃO se promove a dono`, () => assertFails(setDoc(doc(a.func, 'lojas/LOJA1/membros/func1'), { papel: 'dono', email: 'func@x.com', em: 1 })));
  // pedidos de acesso
  await t(`[${fase}] login pede acesso com o próprio e-mail`, () => assertSucceeds(setDoc(doc(a.estranho, 'lojas/LOJA1/acesso/estr'), { email: 'estr@x.com', nome: 'Loja', em: 1 })));
  await t(`[${fase}] pedido com e-mail de outra pessoa é recusado`, () => assertFails(setDoc(doc(a.estranho, 'lojas/LOJA1/acesso/estr'), { email: 'dono@x.com', nome: 'x', em: 1 })));
  await t(`[${fase}] pedido em nome de outro login é recusado`, () => assertFails(setDoc(doc(a.estranho, 'lojas/LOJA1/acesso/novo1'), { email: 'estr@x.com', nome: 'x', em: 1 })));
  await t(`[${fase}] sem login NÃO pede acesso`, () => assertFails(setDoc(doc(a.anon, 'lojas/LOJA1/acesso/x'), { email: 'a@a', nome: 'x', em: 1 })));
  await t(`[${fase}] membro comum NÃO lista pedidos`, () => assertFails(getDocs(collection(a.func, 'lojas/LOJA1/acesso'))));
  await t(`[${fase}] dono lista pedidos`, () => assertSucceeds(getDocs(collection(a.dono, 'lojas/LOJA1/acesso'))));
  await t(`[${fase}] dono aprova (cria membro e apaga pedido juntos)`, async () => {
    const b = writeBatch(a.dono);
    b.set(doc(a.dono, 'lojas/LOJA1/membros/novo1'), { papel: 'membro', email: 'novo@x.com', em: 2 });
    b.delete(doc(a.dono, 'lojas/LOJA1/acesso/novo1'));
    await assertSucceeds(b.commit());
  });
  await t(`[${fase}] aprovado passa a ler clientes`, () => assertSucceeds(getDocs(collection(a.novo, 'lojas/LOJA1/cli'))));
  await t(`[${fase}] dono remove membro`, () => assertSucceeds(deleteDoc(doc(a.dono, 'lojas/LOJA1/membros/novo1'))));
  await t(`[${fase}] removido perde o acesso`, () => assertFails(getDocs(collection(a.novo, 'lojas/LOJA1/cli'))));
}

for (const [fase, arq] of [['fase 1', fase1], ['fase 2', fase2]]) {
  const env = await initializeTestEnvironment({ projectId: 'demo-blackrock', firestore: { rules: readFileSync(arq, 'utf8'), host: '127.0.0.1', port: 8080 } });
  await prepara(env); const a = atores(env);
  await comuns(env, a, fase);
  await prepara(env);
  if (fase === 'fase 1') {
    await t('[fase 1] aparelho atual (sem login) continua lendo /d', () => assertSucceeds(getDocs(collection(a.anon, 'lojas/LOJA1/d'))));
    await t('[fase 1] aparelho atual continua gravando /d no formato antigo', () => assertSucceeds(setDoc(doc(a.anon, 'lojas/LOJA1/d/orders~2'), U('{}', 'orders', '2'))));
    await t('[fase 1] aparelho atual continua apagando em /d', () => assertSucceeds(deleteDoc(doc(a.anon, 'lojas/LOJA1/d/orders~2'))));
    await t('[fase 1] formato inválido em /d continua recusado', () => assertFails(setDoc(doc(a.anon, 'lojas/LOJA1/d/x'), { t: 'x', k: 'x', j: 1, u: 1 })));
  } else {
    await t('[fase 2] sem login NÃO lê /d', () => assertFails(getDocs(collection(a.anon, 'lojas/LOJA1/d'))));
    await t('[fase 2] sem login NÃO apaga /d', () => assertFails(deleteDoc(doc(a.anon, 'lojas/LOJA1/d/orders~1'))));
    await t('[fase 2] login não aprovado NÃO lê /d', () => assertFails(getDocs(collection(a.estranho, 'lojas/LOJA1/d'))));
    await t('[fase 2] membro lê e grava /d', async () => { await assertSucceeds(getDocs(collection(a.func, 'lojas/LOJA1/d'))); await assertSucceeds(setDoc(doc(a.func, 'lojas/LOJA1/d/orders~2'), U('{}', 'orders', '2'))); });
    await t('[fase 2] membro de outra loja NÃO lê /d', () => assertFails(getDocs(collection(a.dono2, 'lojas/LOJA1/d'))));
  }
  await env.cleanup();
}
console.log(`\n${ok} OK, ${falhou} falharam`);
process.exit(falhou ? 1 : 0);
